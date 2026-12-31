# REST API Contract — `/api/v1`

> **Base URL:** `/api/v1`  
> **Content-Type:** `application/json; charset=utf-8` (except `/analyses/upload`: `multipart/form-data`)  
> **Auth Header:** `Authorization: Bearer <access_token>` (15-min JWT)  
> **Refresh Cookie/Body:** Rotating `HttpOnly`, `Secure`, `SameSite=Lax` refresh cookie (or body fallback for API clients)

---

## 1. Standard Error Envelope (SRS §9.4)

Every non-2xx response returns a consistent structure without leaking stack traces or internal details:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Headline must be between 10 and 300 characters.",
    "request_id": "req_01J9X7K2M4P6Q8R0",
    "details": []
  }
}
```

| HTTP | Error Code | Meaning |
| :--- | :--- | :--- |
| `400` | `BAD_REQUEST` | Malformed request |
| `401` | `UNAUTHORIZED` | Authentication required or token expired |
| `403` | `FORBIDDEN` | Not permitted (RBAC or ownership check failed) |
| `404` | `NOT_FOUND` | Record not found (or revoked share link) |
| `413` | `PAYLOAD_TOO_LARGE` | File > 5 MB or content exceeds max length |
| `422` | `VALIDATION_ERROR` / `UNSUPPORTED_LANGUAGE` / `SSRF_BLOCKED` | Validation failed, language not `en`/`ta`, or blocked URL |
| `429` | `RATE_LIMITED` | Rate limit exceeded (`Retry-After` header included) |
| `500` | `INTERNAL_ERROR` | Unexpected server error |
| `503` | `DEPENDENCY_UNAVAILABLE` | PostgreSQL / Redis unavailable |

---

## 2. Authentication & Profile

| Method | Path | Access | Summary |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/register` | Public | Register with `{ name, email, password }`. Sends email verification link. |
| `POST` | `/auth/verify-email` | Public | Verify email with `{ token }`. |
| `POST` | `/auth/login` | Public | Authenticate `{ email, password }` → `{ access_token, token_type, expires_in, user }` + sets refresh cookie. Lockout after 5 failed attempts / 15 min. |
| `POST` | `/auth/refresh` | Refresh token | Rotate refresh token and issue new access token. Reuse of revoked token revokes all user sessions. |
| `POST` | `/auth/logout` | User | Revoke current refresh token and clear cookie. |
| `POST` | `/auth/forgot-password` | Public | Always returns `200` (prevents email enumeration). Emails single-use 30-min reset token if account exists. |
| `POST` | `/auth/reset-password` | Reset token | `{ token, new_password }` → updates password and revokes all existing sessions. |
| `GET` | `/me` | User | Get current user profile. |
| `PATCH` | `/me` | User | Update `{ name, preferred_language }`. |
| `DELETE` | `/me` | User | Permanently delete account and user-owned analyses. |

---

## 3. News Submission & Analysis

| Method | Path | Access | Summary |
| :--- | :--- | :--- | :--- |
| `POST` | `/analyses` | Guest / User | Submit `headline` (10–300 chars), `text` (50–20,000 chars), or `url` (public HTTP/HTTPS). Optional `force_reanalyze: boolean`. |
| `POST` | `/analyses/upload` | Guest / User | Multipart upload (`file`: `.txt`, `.pdf`, `.docx`, max 5 MB). |
| `GET` | `/analyses/{id}` | Owner or `X-Guest-Token` | Read pipeline status (`queued`, `processing`, `completed`, `partial`, `failed`), progress stages, or full report. |
| `POST` | `/analyses/{id}/cancel` | Owner or `X-Guest-Token` | Cancel a queued/processing analysis. |
| `POST` | `/analyses/{id}/retry` | Owner or `X-Guest-Token` | Retry a `failed` analysis. |
| `GET` | `/analyses` | User | Search & filter history. Query: `q`, `verdict`, `language`, `from`, `to`, `page`, `page_size`. |
| `DELETE` | `/analyses/{id}` | Owner | Delete analysis & associated submission/claims/evidence. |
| `GET` | `/analyses/{id}/pdf` | Owner or `X-Guest-Token` | Download PDF report with Noto Sans Tamil rendering & mandatory disclaimer. |
| `POST` | `/analyses/{id}/share` | Owner | Create revocable anonymous share link (`expires_in_days` optional, default 30). Returns `{ token, url, expires_at }`. |
| `DELETE` | `/share/{token}` | Owner | Revoke share link immediately. |
| `GET` | `/share/{token}` | Public | Read anonymous shared report (no `user_id`, email, or name exposed). |
| `POST` | `/analyses/{id}/feedback` | User | Submit inaccuracy report `{ issue_type, reason, reference_url? }` into admin review queue. |

### `POST /api/v1/analyses` — Request & Response
```json
// Request
{
  "input_type": "headline",
  "content": "Central Bank announces 50% subsidy on all domestic electricity bills starting next week",
  "force_reanalyze": false
}

// Response: 202 Accepted
{
  "id": "b6d9f1a0-2c3d-4e5f-8a9b-0c1d2e3f4a5b",
  "status": "queued",
  "duplicate_of": null,
  "guest_token": "gt_only_returned_for_unauthenticated_guests",
  "poll_url": "/api/v1/analyses/b6d9f1a0-2c3d-4e5f-8a9b-0c1d2e3f4a5b"
}
```

### `GET /api/v1/analyses/{id}` — Completed Report Response
```json
{
  "id": "b6d9f1a0-2c3d-4e5f-8a9b-0c1d2e3f4a5b",
  "status": "completed",
  "progress": {
    "current_stage": 5,
    "total_stages": 5,
    "stages": [
      { "number": 1, "key": "extract", "status": "done", "duration_ms": 400, "summary": "Normalized text and confirmed English (en)" },
      { "number": 2, "key": "claims", "status": "done", "duration_ms": 1200, "summary": "Extracted 2 check-worthy factual claims" },
      { "number": 3, "key": "retrieve", "status": "done", "duration_ms": 3400, "summary": "Queried Google Fact Check Tools, Search API, and Trusted Sources" },
      { "number": 4, "key": "compare", "status": "done", "duration_ms": 1100, "summary": "Evaluated stance and source independence" },
      { "number": 5, "key": "explain", "status": "done", "duration_ms": 200, "summary": "Generated grounded explanation with citations" }
    ]
  },
  "submission": {
    "input_type": "headline",
    "title": "Central Bank announces 50% subsidy on all domestic electricity bills starting next week",
    "url": null,
    "publisher": null,
    "published_at": null,
    "language": "en",
    "is_recirculated": false
  },
  "verdict": "unverified",
  "verdict_label": "Unverified / Insufficient Evidence",
  "model_confidence": 41.0,
  "confidence_note": "Reflects evidence agreement and model calibration — not the probability that the news is true.",
  "tags": [],
  "explanation": "No reliable evidence from independent sources or published fact-checks was found for the extracted claims.",
  "missing_evidence": [
    "No matching fact-check returned by Google Fact Check Tools API",
    "No corroborating articles found in configured search/trusted sources"
  ],
  "claims": [
    {
      "id": "c1...",
      "claim_text": "Central Bank announced a 50% subsidy on all domestic electricity bills.",
      "check_worthiness": 0.91,
      "status": "unverified",
      "evidence": []
    }
  ],
  "sources_unavailable": [],
  "model_versions": [
    { "task": "classifier", "name": "tfidf-logreg-en", "version": "1.0.0" }
  ],
  "disclaimer": "AI-generated assessments are not definitive proof of truth or falsehood. Verify important information using multiple reliable and independent sources.",
  "analyzed_at": "2026-12-31T10:15:00+05:30"
}
```

---

## 4. Personal Dashboard

| Method | Path | Access | Summary |
| :--- | :--- | :--- | :--- |
| `GET` | `/dashboard` | User | Scoped strictly to `current_user.id`: total count, counts by verdict, counts by language, 30-day activity series, recent 10 analyses. |

---

## 5. Administration (RBAC: `role == 'admin'`)

| Method | Path | Access | Summary |
| :--- | :--- | :--- | :--- |
| `GET` | `/admin/users` | Admin | List/search users (`q`, `role`, `status`, `page`, `page_size`). |
| `PATCH` | `/admin/users/{id}` | Admin | Suspend or restore user (`{ status: "active" \| "suspended" }`). Creates audit entry. |
| `GET` | `/admin/submissions` | Admin | Monitor submitted articles with filters (`language`, `verdict`, `status`). |
| `GET` | `/admin/sources` | Admin | List all trusted/satire sources. |
| `POST` | `/admin/sources` | Admin | Add source `{ name, domain, category, language, justification }`. Creates audit entry. |
| `PATCH` | `/admin/sources/{id}` | Admin | Edit or enable/disable source. Creates audit entry. |
| `GET` | `/admin/flags` | Admin | List feedback/flagged items (`status`: `pending`, `accepted`, `dismissed`). |
| `PATCH` | `/admin/flags/{id}` | Admin | Record review decision `{ status, review_note }`. Preserves original report. Creates audit entry. |
| `GET` | `/admin/models` | Admin | List model versions, per-language metrics (Precision, Recall, F1, ECE), and feedback trends. |
| `GET` | `/admin/analytics` | Admin | System-wide usage, verdict distribution, p50/p95 latency, error/partial rates. |
| `GET` | `/admin/audit-logs` | Admin | Read-only paginated immutable audit trail (`actor_id`, `action`, `target`, `from`, `to`). |

---

## 6. Health & Metadata

| Method | Path | Access | Summary |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | Liveness probe (`200 OK`). |
| `GET` | `/health/ready` | Public | Readiness probe checking PostgreSQL & Redis connectivity + configured providers (`mock` vs `live`). |
