# Deployment Guide — Vercel (Frontend) + Render / AWS (Backend)

## 1. Pre-Deployment Checklist
- Generate a strong 64-char random `JWT_SECRET_KEY` (never reuse dev secrets).
- Set `COOKIE_SECURE=true` and `APP_ENV=production`.
- Set `ALLOW_MOCK_EVIDENCE=false` in production so only live evidence or `Unverified` is returned.
- Obtain API keys if live fact-checking/search is desired:
  - `GOOGLE_FACTCHECK_API_KEY` (Google Cloud Console → Fact Check Tools API)
  - `SEARCH_API_PROVIDER` (`gnews` or `tavily`) + `SEARCH_API_KEY`
- Note: Render `DATABASE_URL` starts with `postgres://`; if using SQLAlchemy asyncpg, convert it to `postgresql+asyncpg://`.

## 2. Backend on Render
1. Push this repository to GitHub.
2. In Render Dashboard → **New → Blueprint** → select `infra/render.yaml`.
3. Provide `FRONTEND_URL`, `CORS_ORIGINS`, and optional external API keys.
4. Migrations run automatically on startup via `alembic upgrade head`.
5. Seed trusted sources once using `psql "$DATABASE_URL" -f backend/db/seed.sql`.
6. Verify readiness at `https://<your-api>/api/v1/health/ready`.

## 3. Backend on AWS (Alternative)
- Build `infra/Dockerfile.backend` and push to **Amazon ECR**.
- Run on **ECS Fargate** (`>= 1 GB` for baseline; `4–8 GB` for MuRIL/XLM-RoBERTa CPU).
- Provision **RDS PostgreSQL 16** (automated daily backups, 30-day retention) and **ElastiCache Redis**.
- Place behind an **ALB** with ACM TLS 1.2+ certificate.

## 4. Frontend on Vercel
1. Import repository in Vercel with **Root Directory:** `frontend`.
2. Set environment variable:
   - `NEXT_PUBLIC_API_BASE_URL=https://<your-api>/api/v1`
3. Deploy and verify:
   - Home loads with English & Tamil toggle and Light/Dark themes.
   - Submitting a headline redirects to `/analysis/[id]/progress` then `/analysis/[id]`.
   - PDF export renders Tamil glyphs cleanly via WeasyPrint + Noto Sans Tamil.

## 5. API Documentation
Once running, FastAPI serves live interactive docs automatically:
- **Swagger UI:** `/docs`
- **ReDoc:** `/redoc`
- **OpenAPI JSON:** `/api/v1/openapi.json`

## 6. Ongoing Maintenance (SRS §14.2)
| Activity | Frequency |
| :--- | :--- |
| Review errors and failed jobs | Daily |
| Review flagged content queue | Weekly |
| Dependency & vulnerability scan (`pip-audit`, `npm audit`) | Monthly |
| Review trusted source list | Quarterly |
| Re-evaluate EN/TA models & calibration (ECE) | Quarterly |
| Test PostgreSQL backup restoration | Quarterly |
