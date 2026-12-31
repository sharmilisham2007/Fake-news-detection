# Folder Structure — AI-Powered Fake News Detection System

This monorepo cleanly separates the **Next.js frontend**, **FastAPI backend**, **ML training/evaluation scripts**, and **documentation/infrastructure**.

```text
fake-news-detector/
├── .env.example                        # Environment variable template (no real secrets)
├── docker-compose.yml                  # Local PostgreSQL 16 + Redis 7 services
├── README.md                           # Phase-by-phase setup & run instructions
│
├── docs/
│   ├── architecture.md                 # Layered architecture, honest-verdict rules, security, ML budget
│   ├── folder-structure.md             # This file
│   └── api-contract.md                 # Complete REST API contract (/api/v1)
│
├── backend/                            # Python 3.11+ · FastAPI · SQLAlchemy 2.0 · Alembic
│   ├── requirements.txt                # API & worker dependencies (Phase 2+)
│   ├── requirements-ml.txt             # Optional heavy Transformer/PyTorch deps (Phase 3+)
│   ├── alembic.ini                     # Migration config (Phase 2)
│   ├── db/
│   │   ├── schema.sql                  # Phase 1: Complete runnable PostgreSQL 16 schema
│   │   └── seed.sql                    # Optional dev seed (trusted sources, demo tags)
│   ├── alembic/
│   │   └── versions/                   # Alembic migration revisions (Phase 2+)
│   ├── app/
│   │   ├── main.py                     # FastAPI app factory, middleware, routers
│   │   ├── core/
│   │   │   ├── config.py               # Pydantic Settings from env
│   │   │   ├── security.py             # Argon2id, JWT access/refresh, CSRF, token hashing
│   │   │   ├── rate_limit.py           # Redis sliding-window rate limiter
│   │   │   ├── logging.py              # Structured JSON logging (redacts secrets)
│   │   │   └── exceptions.py           # Standard error envelope + request ID
│   │   ├── db/
│   │   │   ├── session.py              # Async SQLAlchemy engine & session dependency
│   │   │   └── models.py               # ORM models mirroring db/schema.sql
│   │   ├── schemas/                    # Pydantic v2 request/response schemas
│   │   │   ├── auth.py
│   │   │   ├── analysis.py
│   │   │   ├── report.py
│   │   │   ├── dashboard.py
│   │   │   └── admin.py
│   │   ├── api/v1/
│   │   │   ├── router.py               # Mounts all /api/v1 routes
│   │   │   ├── auth.py                 # /auth/* and /me
│   │   │   ├── analyses.py             # /analyses/*, /share/*, feedback, PDF
│   │   │   ├── dashboard.py            # /dashboard
│   │   │   └── admin.py                # /admin/* (RBAC: admin)
│   │   ├── services/
│   │   │   ├── auth_service.py         # Register, login, lockout, rotation, reset
│   │   │   ├── ssrf_guard.py           # URL validation, DNS pinning, redirect checking
│   │   │   ├── content_extractor.py    # HTML boilerplate stripping + TXT/PDF/DOCX safe parse
│   │   │   ├── pdf_service.py          # WeasyPrint + Noto Sans Tamil PDF generator
│   │   │   ├── audit_service.py        # Append-only audit log writer
│   │   │   └── email_service.py        # SMTP / console dev adapter
│   │   ├── pipeline/                   # Phase 3: Modular 7-stage analysis engine
│   │   │   ├── orchestrator.py         # Runs stages & updates job progress in DB
│   │   │   ├── language.py             # Unicode script + langdetect (en, ta, unsupported)
│   │   │   ├── deduplicator.py         # SHA-256 exact + cosine near-duplicate check
│   │   │   ├── claim_extractor.py      # Check-worthiness scoring + entity hints
│   │   │   ├── evidence/
│   │   │   │   ├── base.py             # EvidenceProvider interface
│   │   │   │   ├── google_factcheck.py # Google Fact Check Tools API adapter
│   │   │   │   ├── search_api.py       # News/Search API adapter (graceful degradation)
│   │   │   │   └── trusted_sources.py  # Admin-managed DB sources matcher
│   │   │   ├── stance.py               # Similarity + stance (supports/contradicts/unrelated)
│   │   │   ├── verdict_engine.py       # Honest evidence-first rules + calibrated confidence
│   │   │   └── explainer.py            # Constrained template explanation (EN / TA)
│   │   └── workers/
│   │       └── celery_app.py           # Redis/Celery worker (with sync dev fallback)
│   └── tests/                          # Phase 6: Unit, integration, SSRF, RBAC tests
│       ├── test_auth.py
│       ├── test_ssrf.py
│       ├── test_pipeline.py
│       └── test_admin.py
│
├── ml/                                 # Phase 3: Reproducible ML scripts
│   ├── README.md                       # Dataset licences, annotation guidelines, limitations
│   ├── data/                           # Local dataset directory (gitignored)
│   ├── scripts/
│   │   ├── prepare_data.py             # Deduplication + publisher/time-separated splits
│   │   ├── train_baseline.py           # TF-IDF + LogisticRegression (EN & TA)
│   │   ├── train_transformer.py        # Fine-tune MuRIL / XLM-RoBERTa (EN & TA)
│   │   ├── calibrate.py                # Temperature scaling / isotonic regression
│   │   └── evaluate.py                 # Precision, Recall, F1, Confusion Matrix, ECE per lang
│   └── artifacts/                      # Saved models & calibration metadata (gitignored)
│
├── frontend/                           # Phase 4-5: Next.js · React · Tailwind · Recharts
│   ├── package.json
│   ├── tailwind.config.ts              # FactLens Civic tokens (#14213D, #2EAD67, #F4B942, #C62835)
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx              # Inter + Noto Sans Tamil + JetBrains Mono + ThemeProvider
│   │   │   ├── page.tsx                # Home (Headline / Article / URL / Upload + How it works)
│   │   │   ├── analysis/[id]/
│   │   │   │   ├── progress/page.tsx   # 5-stage live pipeline progress
│   │   │   │   └── page.tsx            # Results Report (verdict, claims, evidence, actions)
│   │   │   ├── share/[token]/page.tsx  # Public anonymous shared report
│   │   │   ├── dashboard/page.tsx      # Personal KPIs + Recharts charts + recent list
│   │   │   ├── history/page.tsx        # Search + filters (verdict, lang, date)
│   │   │   ├── login/page.tsx
│   │   │   ├── register/page.tsx
│   │   │   ├── forgot-password/page.tsx
│   │   │   ├── reset-password/page.tsx
│   │   │   ├── profile/page.tsx
│   │   │   └── admin/
│   │   │       ├── users/page.tsx
│   │   │       ├── submissions/page.tsx
│   │   │       ├── sources/page.tsx
│   │   │       ├── flags/page.tsx
│   │   │       ├── models/page.tsx
│   │   │       ├── analytics/page.tsx
│   │   │       └── audit-logs/page.tsx
│   │   ├── components/
│   │   │   ├── layout/                 # Navbar, Footer, LanguageToggle, ThemeToggle
│   │   │   ├── submission/             # InputTabs, FileDropzone, SamplePills
│   │   │   ├── report/                 # VerdictBanner, ConfidenceMeter, ClaimCard, Disclaimer
│   │   │   ├── charts/                 # VerdictPieChart, ActivityLineChart (Recharts)
│   │   │   └── ui/                     # Accessible buttons, badges, inputs, modals
│   │   ├── lib/
│   │   │   ├── api.ts                  # Typed REST client with auto token refresh
│   │   │   ├── i18n.ts                 # EN / தமிழ் UI strings
│   │   │   └── auth-context.tsx
│   │   └── types/
│   │       └── api.ts                  # TypeScript types matching api-contract.md
│   └── public/
│       └── fonts/                      # Self-hosted Noto Sans Tamil (optional fallback)
│
└── infra/
    ├── Dockerfile.backend
    ├── Dockerfile.worker
    └── render.yaml                     # Render deployment blueprint (Phase 6)
```
