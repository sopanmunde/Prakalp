# Prakalp — RBAC Academic Project Management Platform

Role-governed academic project management platform built with **Next.js 16 (App Router)**, **NextAuth v5 (Auth.js)**, **FastAPI**, **PostgreSQL**, **SQLAlchemy + Alembic**, **shadcn/ui**, and **Genkit (Gemini)**.

## Architecture & RBAC Roles

| Role | Code | Permissions |
|---|---|---|
| **Admin** | `ADMIN` | Full platform governance, user provisioning, approve/reject Principal & Faculty requests, mentor assignment, user list, audit logs |
| **Principal** | `PRINCIPAL` | Final institution-wide figures only: analytics, reports and result publication. No user list or audit logs |
| **Faculty / Mentor** | `FACULTY` | View assigned student groups, inspect AI originality reports, approve or request revisions on proposals |
| **Student (In Groups)** | `STUDENT` | Open self-registration, create/join 1–4 member groups via join code, manage team & proposals, run AI abstract checks, submit for review |

## Project Structure

```
projecthub/
+-- backend/    # FastAPI + SQLAlchemy + Alembic (uv / Python)
+-- frontend/   # Next.js App Router + shadcn/ui + Genkit (bun)
+-- start.ps1   # one-command launcher (PostgreSQL + API + web)
+-- docker-compose.yml
```

Next.js runs from `frontend/` and reads `frontend/.env`; the backend reads the root `.env`.

## Local Setup

### One-Command Launch (PostgreSQL + FastAPI + Next.js)
```powershell
.\start.ps1
```
*(Or `bun run dev:all` / `start.bat`.)* This ensures `.env` exists, starts Docker PostgreSQL, runs Alembic migrations + FastAPI on port `8000` (falling back automatically to the `backend` Docker container if Windows Smart App Control blocks local `.pyd` wheels), and launches Next.js on `http://localhost:3000`.

### Manual Step-by-Step Setup

### 1. Environment Variables
Copy `.env.example` to `.env` (already generated for local dev if missing) and optionally set `GOOGLE_GENAI_API_KEY` for the Genkit AI abstract checker. The backend reads the root `.env`; Next.js reads `frontend/.env`, so copy it there too:

```powershell
Copy-Item .env frontend\.env
```
(`start.ps1` does this automatically if `frontend/.env` is missing.)

### 2. Start PostgreSQL
```bash
docker compose up -d postgres
```

### 3. Run FastAPI Backend (`uv`)
```bash
uv sync --directory backend
uv run --directory backend alembic upgrade head
uv run --directory backend uvicorn app.main:app --reload --port 8000
```
> **Note for Windows Smart App Control:** If Windows Application Control (`os error 4551`) blocks `.venv` executables or `.pyd` extensions on your host, run PostgreSQL + FastAPI via Docker or adjust Windows App Control policy for your workspace `.venv`.

### Dev DB reset (RBAC rebuild)
The RBAC rebuild migration (`backend/alembic/versions/0001_initial_schema.py`) is **destructive for existing dev DBs**. Before applying on a DB with data:
```bash
docker exec prakalp-postgres pg_dump -U prakalp -d prakalp > backup_before_reset.sql
```
Then drop/recreate schema and upgrade (or run the backend container entrypoint which runs Alembic). Do **not** run this against production without a reviewed migration.

### 4. Run Next.js Frontend (`bun`)
```bash
cd frontend
bun install
bun run dev
```
Open `http://localhost:3000`.

## Hosting PostgreSQL on Supabase

Supabase provides a standard PostgreSQL database; no Supabase client or RLS setup is required because the backend connects directly with SQLAlchemy/psycopg.

1. Create a Supabase project and copy its **Session Pooler** URI from *Project Settings → Database → Connection string* (IPv4-compatible, works on networks without IPv6).
2. Set `DATABASE_URL` in the root `.env` to that URI with `?sslmode=require` appended (replace `<YOUR_DB_PASSWORD>` in the pre-filled Supabase URL; percent-encode special characters in the password). The `postgresql://` scheme is auto-normalized to `postgresql+psycopg://`.
3. Apply the schema from a machine that can reach Supabase:
   ```bash
   uv run --directory backend alembic upgrade head
   ```
   Use Session Pooler (port `5432`) for migrations, not the Transaction Pooler (port `6543`).
4. For production set `APP_ENV=production`, a strong `JWT_SECRET` (>=32 chars), `AUTO_INIT_DB=false`, `AUTO_SEED_DEMO=false`, and update `CORS_ORIGINS`, `AUTH_URL`, `FASTAPI_URL`, and `NEXT_PUBLIC_API_URL` to your deployed origins. Copy `.env` to `frontend/.env`.
5. Optionally seed roles/settings (without demo data) via `backend/app/seed.py`. Note that uploaded proposal files are stored on local disk (`backend/uploads/proposals`), so hosted deployments need persistent storage or object storage.

## Seeded Demo Accounts (Local Dev)
All seeded accounts share the dev password `Password123!`, **for local development only** — never use it in a hosted or production environment.
- **Admin:** `admin@prakalp.edu` (`/dashboard/admin`)
- **Principal:** `principal@prakalp.edu` (`/dashboard/principal`)
- **Faculty / Mentor:** `faculty@prakalp.edu` (`/dashboard/mentor`)
- **Student (Alpha Neural Builders):** `student@prakalp.edu` (`/dashboard/student`)

Additional seeded accounts: `hod.cse@prakalp.edu`, `hod.ece@prakalp.edu`, `coordinator.cse@prakalp.edu`, `faculty2@prakalp.edu`, `faculty3@prakalp.edu`, `student2@prakalp.edu`, `student3@prakalp.edu`, `student4@prakalp.edu`.
