# AI-Powered Fake News Detection System — System Architecture

> **Version:** 1.0 (Phase 1 Deliverable)  
> **Aligned with:** SRS v1.0 (28 December 2026) & FactLens Civic Design System (EN / தமிழ்)

---

## 1. Layered Architecture Overview

The system follows a strict **layered architecture** where each layer communicates only with adjacent layers:

```mermaid
flowchart TB
    subgraph Client["Presentation Layer (Next.js / React / Tailwind / Recharts)"]
        UI["Web UI (360px - 1440px+)\nEnglish & Tamil (Inter + Noto Sans Tamil)\nLight & Dark themes"]
    end

    subgraph API["API Layer (FastAPI · REST · /api/v1)"]
        GW["Validation · Auth (JWT/RBAC) · Rate Limiting\nRequest ID · CORS · Error Envelope"]
    end

    subgraph Services["Application Services Layer (Python)"]
        AUTH["AuthService\n(Argon2, rotating refresh, lockout)"]
        SUB["SubmissionService\n(text, URL SSRF-guard, file parse)"]
        ANA["AnalysisService\n(dedup, job dispatch, reports, PDF)"]
        ADM["AdminService\n(users, sources, flags, immutable audit)"]
    end

    subgraph Workers["Analysis Worker Layer (Python · Celery/RQ + Redis)"]
        W1["1. Extract & Language Detect (en/ta)"]
        W2["2. Duplicate Check (SHA-256 + cosine)"]
        W3["3. Claim Extraction & Ranking"]
        W4["4. Evidence Retrieval (FactCheck, Search, Trusted)"]
        W5["5. Semantic Similarity + Stance Detection"]
        W6["6. Evidence-First Verdict + Calibrated Confidence"]
        W7["7. Grounded Explanation (No Hallucinated Sources)"]
        W1 --> W2 --> W3 --> W4 --> W5 --> W6 --> W7
    end

    subgraph Data["Data Layer"]
        PG[("PostgreSQL 16\nPersistent records, audit_logs")]
        RD[("Redis 7\nCache, rate limits, job queue")]
    end

    subgraph External["External Services (Graceful Degradation)"]
        GFC["Google Fact Check Tools API"]
        SRCH["Search / News API (e.g., GNews / Tavily / SerpAPI)"]
        WEB["Public Article URLs (SSRF-guarded HTTPX)"]
        SMTP["Email Service (Verification / Reset)"]
    end

    UI <-->|"HTTPS · JSON (UTF-8) · multipart"| GW
    GW --> AUTH & SUB & ANA & ADM
    AUTH & SUB & ANA & ADM --> PG
    AUTH & SUB & ANA & ADM --> RD
    SUB --> WEB
    ANA -->|"enqueue job"| RD
    RD -->|"pop job"| W1
    W4 --> GFC & SRCH & PG
    W7 --> PG
    AUTH --> SMTP
```

### Layer Responsibilities
| Layer | Technology | Responsibility |
| :--- | :--- | :--- |
| **Presentation** | Next.js 14+ (App Router), React, TypeScript, Tailwind CSS, Recharts | Responsive EN/TA UI, light/dark mode, progress polling, charts, report actions |
| **API** | Python 3.11+, FastAPI, Pydantic v2, SlowAPI/Redis rate limiter | Input validation, JWT/RBAC enforcement, request IDs, OpenAPI docs, `202 Accepted` dispatch |
| **Application Services** | Python domain modules + SQLAlchemy 2.0 (async) | Business rules, ownership checks, SSRF-safe URL fetching, document parsing, WeasyPrint Tamil PDF |
| **Analysis Workers** | Celery/Redis worker (or `BackgroundTasks` fallback in local dev) | Independent scaling from API; runs the 7-step NLP/evidence pipeline |
| **Data** | PostgreSQL 16 (managed), Redis 7 (managed) | Parameterized SQL, Alembic migrations, immutable audit log trigger, caching |
| **External** | Replaceable adapter interfaces | Google Fact Check Tools API, Search/News API, public HTTP/HTTPS pages, SMTP |

---

## 2. Asynchronous Analysis Flow & Status Machine

1. Client submits `POST /api/v1/analyses` (or `/analyses/upload`).
2. API validates input, checks rate limits, stores `submissions` + `analyses` (`status = 'queued'`), enqueues worker job, and returns `202 Accepted` with `{ "id": "<uuid>", "status": "queued", "guest_token": "<if guest>" }` within **< 2s** (NFR-PER-02).
3. Client opens `/analysis/[id]/progress` and polls `GET /api/v1/analyses/{id}` (includes current `stage`, `stage_number` 1–5, and `stage_events`).
4. Worker transitions status:

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> processing: Worker picks up job
    queued --> failed: Max retries exceeded
    processing --> completed: All sources responded
    processing --> partial: One or more external APIs unavailable
    processing --> failed: Unrecoverable error / unsupported lang
    failed --> queued: User or admin retry
    completed --> [*]
    partial --> [*]
```

---

## 3. Rules for Honest Results (Anti-Hallucination & Evidence-First)

These rules are **hard architectural invariants** enforced in code:

1. **Classifier Never Decides Alone (FR-ANA-05, SRS §7.1):**
   - The style/credibility classifier (`TF-IDF + LogisticRegression` baseline or fine-tuned `MuRIL` / `XLM-RoBERTa`) contributes only a **bounded supporting signal** (e.g., max weight `0.15` in the fusion formula) and can **never** flip a claim to `likely_credible` or `likely_false` without retrieved evidence.
2. **Evidence Threshold → Unverified:**
   - When evidence is absent, unrelated, too weak, below the configurable confidence threshold, or evenly conflicting, the system **must** return `unverified` (`Unverified / Insufficient Evidence`).
3. **Verdict Decision Rules (SRS §7.4):**
   - **Likely Credible:** Main claims supported by `>= 2` **independent** reliable sources and no credible contradiction.
   - **Potentially Misleading:** Mixed support/contradiction, exaggerated claims, outdated/recirculated article, or missing context.
   - **Likely False:** Main claims contradicted by a relevant fact-check or multiple independent reliable sources.
   - **Unverified / Insufficient Evidence:** Absent, weak, unrelated, or evenly conflicting evidence.
   - **Independence Rule:** Syndicated/copied articles from the same original wire/source are deduplicated (via URL canonicalization + MinHash/cosine similarity) and counted as **one** source.
4. **Tags:**
   - `satire`: Applied when domain matches a known satire source in `sources` (`category = 'satire'`) or satire classifier exceeds threshold.
   - `misleading_context`: Applied when true facts or an older event (`published_at` > 180 days before submission with recirculating signals) are framed deceptively.
5. **Calibrated Model Confidence:**
   - Raw logits are calibrated on held-out validation sets via **Temperature Scaling** (or Isotonic Regression).
   - UI and API label it explicitly as `model_confidence` ("Reflects evidence agreement and model calibration—not the probability that the news is true").
6. **Zero Invented Sources / Quotes / Dates (FR-ANA-08, §7.6):**
   - Explanations are generated using **constrained templates** referencing only retrieved `evidence` rows by ID. No free-form LLM synthesis is permitted to invent URLs, publishers, quotes, or publication dates.
   - Every report lists **what could not be checked** (unverified claims or unavailable sources).
7. **Mandatory Disclaimer (SRS §12.4):**
   > *"AI-generated assessments are not definitive proof of truth or falsehood. Verify important information using multiple reliable and independent sources."*

---

## 4. Security Architecture

| Threat | Mitigation (SRS §11) |
| :--- | :--- |
| **SSRF (SEC-02, SEC-03)** | Allow only `http://` & `https://`. Resolve DNS before connecting; block RFC1918 private, loopback (`127.0.0.0/8`, `::1`), link-local (`169.254.0.0/16`), cloud metadata (`169.254.169.254`), multicast, and reserved IPs. Disable automatic redirects and **re-validate every redirect hop** (max 5 hops). Enforce strict response size limit (5 MB) and timeouts (connect 5s, read 10s). Pin resolved IP to prevent DNS rebinding. |
| **Malicious File Upload (SEC-04)** | Allow only `.txt`, `.pdf`, `.docx`; verify both extension **and** magic bytes/MIME; enforce **5 MB** max (`413 Payload Too Large`); parse in safe libraries (`pypdf`, `python-docx`), never execute. |
| **Credential Attacks (FR-AUTH-03..08)** | Argon2id password hashing; min 8 chars + common-password blocklist; short-lived JWT access tokens (15 min); rotating opaque refresh tokens stored as SHA-256 hashes (7 days, revoked on logout/reuse); login lockout after 5 failed attempts per 15 min; single-use password reset tokens expiring in 30 min. |
| **Prompt Injection / Untrusted Text (SEC-10)** | Fetched article HTML/text is stripped, escaped, and treated strictly as untrusted data. No fetched string is ever interpolated into system prompts or executable templates. |
| **XSS / SQLi (SEC-06, SEC-07)** | SQLAlchemy parameterized queries only; React auto-escaping; strict CSP headers; WeasyPrint HTML escaping for PDF export. |
| **RBAC & Ownership (FR-AUTH-10, FR-DSH-04)** | Server-side dependency checks for `user` vs `admin` role and `submission.user_id == current_user.id` (or valid `guest_token_hash` for guest reports). Shared reports strip `user_id` and submitter PII. |
| **Audit Integrity (FR-ADM-07)** | PostgreSQL trigger blocks `UPDATE` and `DELETE` on `audit_logs` at the database level. No passwords, tokens, or raw secrets are ever written to logs. |
| **Rate Limiting (SEC-05)** | Redis-backed sliding window limits per IP and per user ID (stricter on `/auth/login`, `/analyses`, and guest routes). |

---

## 5. ML Architecture, Datasets & Hosting Memory Budget

### Model Stack (Baseline vs Target)
| Task | Baseline (Phase 3 Runnable) | Target Multilingual Model (Optional / Full GPU or High-RAM) |
| :--- | :--- | :--- |
| Style & credibility signal | TF-IDF (word+char n-grams) + Logistic Regression | `google/muril-base-cased` or `xlm-roberta-base` fine-tuned |
| Claim extraction | Heuristic check-worthiness scorer (numbers, dates, verbs, entities) | Fine-tuned multilingual token/sentence classifier |
| Semantic similarity | TF-IDF cosine similarity | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| Stance detection | Lexical overlap + negation/refutation rules | `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli` or fine-tuned XLM-R NLI |
| Satire detection | Trusted-source `category='satire'` domain list | Domain list + lightweight text classifier |

### Candidate Datasets & Licences
> **Note:** Datasets are **not** bundled in this repository and must be downloaded by the user while respecting each licence.

| Dataset | Language | Typical Licence / Access | Caveats & Bias Notes |
| :--- | :--- | :--- | :--- |
| **LIAR** (Wang, 2017) | English | Research / Academic (PolitiFact claims; check repo terms) | Short political statements only; domain shift on full news articles |
| **ISOT Fake News Dataset** (UVic) | English | CC BY 4.0 / Research (verify Kaggle card) | Strong publisher style bias (Reuters vs fake blogs) — **must** split by publisher/time |
| **FakeNewsNet** (Shu et al., 2018) | English | Academic / Non-commercial (PolitiFact + GossipCop) | Many historical URLs/tweets are defunct |
| **Tamil Fake News / Fact-Check Corpus** | Tamil | Limited public datasets (e.g., DravidianLangTech shared tasks — verify task licence) | Sparse; recommend curating a bilingual review set from PIB Fact Check / Alt News / Boom Live / YouTurn Tamil with **>= 2 annotators** and documented guidelines |

### Hosting Memory Budget Check
| Hosting Tier | RAM | Fits Baseline (scikit-learn + rules)? | Fits Multilingual Transformers (CPU)? |
| :--- | :--- | :--- | :--- |
| Render Free / Starter | 512 MB | **Yes** (~150–250 MB RSS) | **No** (OOM risk loading PyTorch + XLM-R) |
| Render Standard | 2 GB | Yes | Tight for 1 quantized model (`~1.2–1.6 GB`), risky for 2 simultaneously |
| Render Pro / AWS EC2 `t3.large` / ECS | 4–8 GB | Yes | **Yes** (comfortably runs API + MuRIL/XLM-R + MiniLM-L12 on CPU) |
| AWS GPU (`g4dn.xlarge`) | 16 GB RAM + 16 GB VRAM | Yes | **Yes** (low-latency batch inference) |

**Architectural Decision:** Models sit behind a `ModelProvider` interface (`MODEL_MODE=baseline | transformer`). Small hosting plans (`512 MB–1 GB`) run cleanly on the calibrated `baseline` mode without crashing; `4 GB+` plans switch via env var to `transformer` mode with lazy loading or dedicated worker containers.

---

## 6. Design System Alignment (`FactLens Civic`)

- **Palette:** Navy `#14213D`, White `#FFFFFF`, Light Gray `#F5F7FA`; Dark mode slate-navy `#0D1321` / `#162033`
- **Verdict Tokens (always Color + Icon + Label):**
  - `Likely Credible`: `#2EAD67` fill, `#14213D` text
  - `Potentially Misleading`: `#F4B942` fill, `#14213D` text
  - `Likely False`: `#E63946` accent, `#C62835` solid fill with `#FFFFFF` text
  - `Unverified / Insufficient Evidence`: `#64748B` fill, `#FFFFFF` text
- **Typography:** `Inter` + `Noto Sans Tamil` + `JetBrains Mono` (for timestamps, job IDs, model versions)
- **PDF Export (Tamil):** WeasyPrint with bundled `NotoSansTamil-Regular.ttf` / `NotoSansTamil-Bold.ttf` (complex-script shaping via HarfBuzz/Pango) so Tamil ligatures and vowel signs render accurately.
