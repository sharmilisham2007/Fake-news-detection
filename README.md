# AI-Powered Fake News Detection System

Evidence-based, bilingual (**English & Tamil / தமிழ்**) news verification platform built in strict alignment with the attached **SRS v1.0** and **FactLens Civic** design system.

> **Disclaimer:** AI-generated assessments are not definitive proof of truth or falsehood. Verify important information using multiple reliable and independent sources.

## Delivery Phases

- [x] **Phase 1:** Architecture, folder structure, PostgreSQL schema, API contract
- [x] **Phase 2:** Authentication and core backend
- [x] **Phase 3:** Analysis pipeline and ML (baseline + multilingual transformer hooks + training/eval scripts)
- [x] **Phase 4:** Frontend integration (Next.js, Tailwind CSS, EN/தமிழ், light/dark)
- [x] **Phase 5:** History, dashboard (Recharts), admin panel, reports (PDF w/ Tamil + share links)
- [x] **Phase 6:** Tests, OpenAPI documentation, deployment instructions

## Testing & Deployment

```powershell
# Run backend unit & validation tests
cd backend
pip install pytest
pytest -v
```

See [Deployment Guide](docs/deployment.md) for Vercel + Render/AWS setup and [ML Guide](ml/README.md) for datasets, licences, and training scripts.

## Phase 1 Artifacts

- [System Architecture](docs/architecture.md)
- [Folder Structure](docs/folder-structure.md)
- [API Contract (`/api/v1`)](docs/api-contract.md)
- [PostgreSQL 16 Schema](backend/db/schema.sql)
- [Docker Compose (PostgreSQL + Redis)](docker-compose.yml)
- [Environment Template](.env.example)

## Run Instructions (Phase 1)

```powershell
# 1. Navigate to the project directory
cd c:\Users\user\Downloads\fake-news-detector

# 2. Copy environment template
Copy-Item .env.example .env

# 3. Start PostgreSQL 16 (auto-loads backend/db/schema.sql) and Redis 7
docker compose up -d

# 4. Verify tables and immutable audit_logs trigger
docker exec -it fakenews_postgres psql -U fakenews_user -d fakenews_db -c "\dt"
```

*Without Docker:* You can apply `backend/db/schema.sql` directly to any local or managed PostgreSQL 16 instance:
```powershell
psql "$env:DATABASE_URL" -f backend/db/schema.sql
```
