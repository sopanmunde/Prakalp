# Prakalp Platform — Software Test & Security Audit Report

**Date:** 2026-12-26 (audit) · 2026-12-28 (post-fix verification)  
**Auditor role:** Senior Software Tester / QA & Security Audit  
**Repository:** `Prakalp` (audit at `c4a5fa7e`; fixes on branch `audit-fixes` at `7fc59dcb`)  
**Verdict:** **CONDITIONAL PASS — functional core is stable, but 3 High-severity issues must be fixed before production deployment.**  
**Post-fix verdict:** **All 12 owner-approved findings are FIXED and VERIFIED on `audit-fixes` (51/51 backend tests pass in ~40 s). Remaining open items are operational/CI coverage gaps — see §8.**

---

## 1. Executive Summary

| Area | Result |
|---|---|
| Backend automated test suite (`pytest`) | **30 / 30 passed** (804.57 s, 2 deprecation warnings) |
| Backend API endpoint inventory | **130 route registrations** (129 `/api/v1` including 1 duplicate, plus `/health`) across 6 routers |
| Auth surface | **6 public routes**; **124 routes require authentication** |
| Frontend TypeScript (`tsc --noEmit`) | **PASS** (0 errors) |
| Cloudflare Worker TypeScript (`tsc --noEmit`) | **PASS** (0 errors) |
| Frontend ESLint | **PASS** — 0 errors, **26 warnings** |
| API endpoint reference coverage (static upper bound) | **84 / 129 (65.1%)** referenced by tests; **45 endpoints not referenced** |
| Frontend automated test coverage | **0%** — no unit/component/E2E test suite exists |
| Findings | **3 High, 6 Medium, 6 Low** (15 total) |

**Key risks:** (1) institutional PII (student/faculty emails and roll numbers) is readable by any authenticated user — including an outsider who self-registers as an active student; (2) one-time password-setup tokens are written to logs in cleartext when SMTP is not configured and stored unhashed in the database; (3) local dev/demo auto-seeding is pointed at a remote Supabase database.

**Positive controls confirmed:** JWT rejects `alg=none` and expired tokens; CORS rejects arbitrary origins; cross-group/private-project IDOR checks return 403/401; PDF upload validates extension, MIME, `%PDF-` signature and size, uses generated storage filenames, and download enforces visibility; authorization is re-derived from the database on every request (token role claims are not trusted).

---

## 2. Scope & Methodology

### Services tested
| # | Service | Location | Testing performed |
|---|---|---|---|
| 1 | FastAPI Auth service | `backend/app/routers/auth.py` (9 routes) | Pytest + dynamic probes (registration, login, role selection, rate limit, JWT, profile, password setup) |
| 2 | FastAPI Admin service | `backend/app/routers/admin.py` (33 routes) | Pytest + route guard audit + RBAC probes + code review (ERP import, retention, settings, audit logs) |
| 3 | FastAPI Groups service | `backend/app/routers/groups.py` (20 routes) | Pytest + PII/IDOR probes + duplicate-route detection |
| 4 | FastAPI Projects service | `backend/app/routers/projects.py` (17 routes) | Pytest + visibility/PDF security review |
| 5 | FastAPI Dashboard & Workspace services | `dashboard.py` (1), `workspace.py` (48) | Pytest + cross-role RBAC probes + code review |
| 6 | Next.js Auth (NextAuth v5) & middleware | `frontend/auth.ts`, `frontend/middleware.ts`, `frontend/lib/rbac.ts` | Static audit of JWT/session callbacks, redirect allow-list, route protection |
| 7 | Next.js backend proxy | `frontend/app/api/backend/[...path]/route.ts` | Static audit of auth forwarding, segment allow-list, URL construction |
| 8 | Genkit AI originality flow | `frontend/ai/flows/plagiarism-check-and-abstract-improver.ts` | Static audit of inputs, auth, output handling |
| 9 | Cloudflare Worker + container | `backend/src/index.ts`, `backend/wrangler.jsonc`, `backend/Dockerfile` | TypeScript check + config review |
| 10 | PostgreSQL / Alembic migrations | `backend/alembic/versions/0001…0007`, `backend/app/models.py` | SQLite test schema creation, constraints review |
| 11 | Email notification service | `backend/app/email_service.py` | Static audit + log-leakage trace |

### Execution method
- **Automated backend tests:** `& .\backend\.venv\Scripts\python.exe -m pytest -q --tb=short` from `backend/` on an isolated SQLite DB created per test by `tests/conftest.py`.
- **Type/lint checks:** `bunx tsc --noEmit` in `frontend/` and `backend/`, `bun run lint` in `frontend/`.
- **Dynamic security probes:** Custom `TestClient` scripts (isolated SQLite + `seed_demo_data`) exercising all 130 routes for auth guards, unauthenticated sweep, role-crossing matrix, IDOR, open registration chain, JWT forgery/expiry, security headers, CORS, and login rate limiting. Probe scripts are in `%TEMP%\opencode\prakalp_audit_probe*.py`.
- **Coverage estimation:** Regex-matched `/api/v1/...` literals in `backend/tests/test_*.py` against route templates. This is an **upper bound** (a referenced endpoint is not necessarily fully asserted).

### Environment limitations
- The configured remote Supabase Session Pooler `DATABASE_URL` in root `.env` did not respond to a read-only connectivity check within 120 s; live DB health/migration-state verification could not be completed. Native PostgreSQL 19 was listening on port 5435, Docker daemon was not running, and neither FastAPI (8000) nor Next.js (3000) was running. All dynamic API probes therefore used an isolated SQLite database with `Base.metadata.create_all()` + `seed_demo_data()` (this validates application logic and RBAC, not PostgreSQL-specific migration behavior).
- Frontend/Worker were verified by static analysis and compilation only; no live browser E2E run was performed.

---

## 3. Service-by-Service Test Matrix

| Service | Routes | Automated tests | Static/type check | Dynamic probe | Status |
|---|---:|---|---|---|---|
| Auth (`/api/v1/auth`) | 9 | Covered by `test_auth_rbac.py`, `test_registration_workflow.py`, `test_scope_and_permissions.py` | Pass | Registration, login, JWT, rate limit, profile, setup-link | **PASS with findings** (AUD-001, 004, 005, 012) |
| Admin (`/api/v1/admin`) | 33 | 21/33 referenced | Pass | Role matrix, retention, import review | **PASS with findings** (AUD-002, 006) |
| Groups (`/api/v1/groups`) | 20 | 17/20 referenced | Pass | PII exposure, IDOR, duplicate route | **FAIL — High** (AUD-001, 010) |
| Projects (`/api/v1/projects`) | 17 | 10/17 referenced | Pass | Visibility & PDF controls reviewed | **PASS** (minor coverage gap) |
| Dashboard (`/api/v1/dashboard`) | 1 | 1/1 referenced | Pass | Cross-role probe | **PASS** |
| Workspace (`/api/v1/workspace`) | 48 | 29/48 referenced | Pass | Cross-role probe, analytics scope review | **PASS with coverage gap** |
| System (`/health`) | 1 | Not referenced in tests | Pass | 200 `{"status":"ok","database":"connected"}` | **PASS** |
| NextAuth / Middleware | — | No automated tests | Pass (`tsc`) | Redirect allow-list & route matrix reviewed | **PASS (untested)** |
| Backend proxy | — | No automated tests | Pass | Path construction & auth forwarding reviewed | **PASS with finding** (AUD-009) |
| Genkit AI flow | — | No automated tests | Pass | Auth/input/output review | **FAIL — Medium** (AUD-008) |
| Cloudflare Worker | — | No automated tests | Pass (`tsc`) | Config & container env review | **PASS with config gap** (AUD-003) |
| Email service | — | No automated tests | Pass | Log-leakage trace | **FAIL — High** (AUD-002) |

### Unreferenced endpoints (45)
`GET /api/v1/health` (coverage-script artifact for the real `GET /health`), `GET /auth/profile`, `PATCH /auth/profile`, `POST /auth/change-password`, `GET /admin/audit-logs`, `GET /admin/divisions`, `POST /admin/divisions`, `PATCH /admin/departments/{dept_id}/group-size`, `GET /admin/export-logs`, `GET /admin/imports/batches`, `GET /admin/imports/batches/{batch_id}/errors-csv`, `POST /admin/imports/batches/{batch_id}/confirm`, `POST /admin/imports/duplicates/{candidate_id}/resolve`, `GET /admin/marks-visibility`, `POST /admin/users/{user_id}/resend-setup-link`, `POST /admin/retention/execute`, `GET /groups/unassigned-students`, `POST /groups/{group_id}/guide/{allocation_id}/approve`, `POST /groups/{group_id}/reject`, `GET /projects/duplicates`, `GET /projects/public`, `POST /projects/{project_id}/duplicate-override`, `POST /projects/{project_id}/request-public`, `POST /projects/{project_id}/connect-requests`, `GET /projects/connect-requests/my`, `POST /projects/connect-requests/{request_id}/consent`, `POST /workspace/tasks`, `PATCH /workspace/tasks/{task_id}`, `PATCH /workspace/milestones/{milestone_id}`, `POST /workspace/milestones/check-overdue`, `PATCH /workspace/notifications/{notification_id}/read`, `POST /workspace/notifications/read-all`, `POST /workspace/reviews/{review_id}/notify`, `PATCH /workspace/reviews/{review_id}`, `GET /workspace/reviews/{review_id}/attendance`, `POST /workspace/reviews/{review_id}/attendance`, `GET /workspace/feedback`, `POST /workspace/feedback`, `GET /workspace/hod/account-requests`, `GET /workspace/hod/pending-accounts`, `POST /workspace/hod/accounts/{user_id}/decision`, `POST /workspace/late-student`, `POST /workspace/exports/log`, `PATCH /workspace/rubrics/{rubric_id}`, `DELETE /workspace/rubrics/{rubric_id}`.

---

## 4. Detailed Findings

### HIGH

#### AUD-001 — Missing authorization on directory endpoints enables PII enumeration via open self-registration
- **Service:** Groups + Auth (`backend/app/routers/groups.py:228-286`, `306-357`, `backend/app/routers/auth.py:108-171`, `backend/app/schemas.py:43`)
- **Description:** `GET /api/v1/groups/eligible-students` and `GET /api/v1/groups/faculty-guides` depend only on `get_current_user`; neither checks role or department scope. Both return full names, emails, roll numbers and department info. Separately, `POST /api/v1/auth/register` defaults `verify_with_roster=False`, immediately creates an `ACTIVE` `STUDENT` account and issues a JWT.
- **Evidence (dynamic):**
  - Unauthenticated outsider registers → `201`, `status: "ACTIVE"`, valid JWT.
  - With that student token: `GET /groups/eligible-students` → `200` (all student emails/roll numbers); `GET /groups/faculty-guides` → `200` (all faculty emails).
  - Seeded `student@prakalp.edu` token → both `200`. `GET /groups/{foreign_group_id}` correctly returned `403`, showing the leak is specific to the directory endpoints.
- **Impact:** Any unauthenticated person can obtain institutional student/faculty contact data and roster identifiers, then target phishing or social-engineering against approval workflows.
- **Remediation:** Apply `require_roles("COORDINATOR", "HOD", "ADMIN")` (or a dedicated `guides.read` / `users.read` permission) plus `get_scoped_department_ids` filtering to both endpoints; make roster verification mandatory or set new self-registrations to `PENDING` until verified.

#### AUD-002 — One-time password setup tokens and PII leaked to logs; tokens stored unhashed
- **Service:** Email service + Admin + Auth (`backend/app/email_service.py:21-23`, `backend/app/routers/admin.py:275-291`, `backend/app/routers/auth.py:247-275`, `backend/app/models.py:732-740`)
- **Description:** `_issue_password_setup_link` generates a 32-char token (valid 2 days), stores it **in plaintext** in `PasswordSetupToken.token`, and sends it in the email body. When `SMTP_HOST` is unset (the default in `.env.example` and current `.env`), `send_email_notification` logs the entire body via `logger.info("[email-fallback] ... Body=%s", ...)` — exposing the one-time token and user PII in application logs. No rate limiting exists on `POST /api/v1/auth/set-password`.
- **Impact:** Anyone with log access can set passwords for newly provisioned accounts before the legitimate recipient does; database read access likewise yields usable setup tokens.
- **Remediation:** Store only a SHA-256/HMAC hash of the token; never log message bodies (log subject/recipient domain/result only); require SMTP in production; add rate limiting and constant-time token comparison; invalidate outstanding tokens on use/resend.

#### AUD-003 — Development auto-seeding and weak fallback secrets configured against shared remote database
- **Service:** Configuration / Deployment (`root .env`, `docker-compose.yml:32-37`, `backend/wrangler.jsonc:10`, `backend/app/config.py:56-68`)
- **Description:** Root `.env` points `DATABASE_URL` at a **Supabase Session Pooler** instance while setting `APP_ENV=development`, `AUTO_INIT_DB=true`, and `AUTO_SEED_DEMO=true` (credentials intentionally redacted here). `docker-compose.yml` hardcodes `AUTO_SEED_DEMO: "true"` and falls back to the weak default `JWT_SECRET` documented in `config.py`. `wrangler.jsonc` still has the placeholder `CORS_ORIGINS: "https://REPLACE_WITH_VERCEL_DOMAIN.vercel.app"`.
- **Impact:** Startup against the shared remote DB can create/drop tables and seed known-password demo accounts (`Password123!`) into real data; a missing `JWT_SECRET` in container deployments silently defaults to a publicly known value.
- **Remediation:** Set `APP_ENV=production`, `AUTO_INIT_DB=false`, `AUTO_SEED_DEMO=false` for any non-local DB; remove weak default `JWT_SECRET` (fail closed if unset); replace the `wrangler.jsonc` CORS placeholder; enforce these in CI/deployment checks.

---

### MEDIUM

#### AUD-004 — Login rate limiting bypassable via `X-Forwarded-For` spoofing and not shared across replicas
- **Service:** Auth (`backend/app/routers/auth.py:24-42`, `backend/wrangler.jsonc:22`)
- **Description:** `_client_ip` trusts the first `X-Forwarded-For` value unconditionally. Counter/lock state lives in process memory (`_login_attempts`, `_locked_until`). Cloudflare Worker permits `max_instances: 3` container instances.
- **Evidence:** 12 consecutive failed logins for the same email with rotated `X-Forwarded-For` values all returned `401` — never `429`.
- **Impact:** Distributed credential stuffing / brute force against accounts; in-memory state resets on restart and is not shared between instances.
- **Remediation:** Derive client IP from a trusted proxy hop count (or platform-provided IP header that cannot be client-spoofed); move rate-limit state to shared storage (Redis / Cloudflare KV / DO); add IP-independent email-based throttling.

#### AUD-005 — Self-service profile edit allows arbitrary department and roll-number changes
- **Service:** Auth (`backend/app/routers/auth.py:327-358`, `backend/app/models.py:206`)
- **Description:** `PATCH /api/v1/auth/profile` lets any authenticated user set `department_id` and `roll_number` directly without approval or roster validation; `StudentProfile` has a unique `(roll_number, department_id)` constraint.
- **Evidence:** Student token changing `department_id` and setting `roll_number="AUDIT-999"` returned `200` with the new values.
- **Impact:** Department-scope shifting without HOD/Admin approval; claiming another student's roll number (or triggering integrity errors on collision), undermining roster-based grouping and eligibility.
- **Remediation:** Make `department_id`/`roll_number` admin-managed or require an approval workflow; validate against the institutional roster before applying.

#### AUD-006 — Retention cleanup deletes audit records but leaves PDF files on disk; no two-phase confirmation
- **Service:** Admin (`backend/app/routers/admin.py:1388-1420`)
- **Description:** `POST /api/v1/admin/retention/execute` deletes `AuditLog` rows and nulls `Project.pdf_file_path`, but never unlinks files under `backend/uploads/proposals`. Single request performs irreversible deletion with no confirmation token or secondary approval.
- **Impact:** Unbounded disk growth (over 70 PDFs already present in `backend/uploads/proposals`), audit-trail loss, and accidental mass deletion.
- **Remediation:** Delete files safely after DB commit (or move to quarantine), require explicit confirmation/dry-run token, and keep an immutable retention-execution record.

#### AUD-007 — Missing HTTP security headers and production docs exposure
- **Service:** FastAPI + Next.js (`backend/app/main.py:34-39`, `frontend/next.config.ts:7-11`)
- **Description:** Responses lack `Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options`/CSP, `Referrer-Policy`. FastAPI default `/docs`, `/redoc`, and `/openapi.json` are exposed even in production. No `headers()` config in Next.js.
- **Evidence:** Probe of `/api/v1/auth/departments` returned only `content-length`, `content-type`, `access-control-allow-credentials`, `vary`.
- **Remediation:** Add security-header middleware on both apps; disable docs URLs when `APP_ENV=production`.

#### AUD-008 — AI originality server action has no authentication, input cap, or safe output handling
- **Service:** Genkit AI (`frontend/ai/flows/plagiarism-check-and-abstract-improver.ts:1,35-39,63-66`)
- **Description:** File is marked `'use server'` and exports `plagiarismCheckAndAbstractImprover` directly; there is no `auth()` check, no maximum abstract length/cost control, and `return output!` assumes the model always returns structured output. `GOOGLE_GENAI_API_KEY` is empty in current `.env`.
- **Impact:** Unauthenticated callers can consume Gemini quota/cost or trigger unhandled exceptions; missing API key yields runtime failure for legitimate users.
- **Remediation:** Require an authenticated session with a permitted role, cap input length, wrap model errors with a typed fallback, validate `output` explicitly, and configure/rotate the API key.

#### AUD-009 — Next.js backend proxy does not validate path segments or upstream timeouts
- **Service:** Frontend proxy (`frontend/app/api/backend/[...path]/route.ts:18-42`)
- **Description:** The allow-list checks only `path[0]`, then builds `new URL(`${FASTAPI_URL}/api/v1/${path.join("/")}`)` without rejecting `.`, `..`, or encoded traversal; all non-GET/HEAD methods and full request bodies are forwarded with no timeout or response-size cap.
- **Impact:** An authenticated user can escape the `/api/v1` prefix to reach `/health`, `/openapi.json`, or `/docs` through the proxy; upstream hangs can tie up Next.js request slots.
- **Remediation:** Reject segments containing `.`, `..`, `%2e`, or empty values; enforce a method/route allow-list; set `AbortSignal.timeout(...)` and response-size limits.

---

### LOW

#### AUD-010 — Duplicate route registration
`GET /api/v1/groups/unassigned-students` is defined twice, identically, in `backend/app/routers/groups.py:289` and `:360`. The second definition is dead code and a future drift hazard. Remove one copy.

#### AUD-011 — Documented mentor demo account does not exist
`README.md:90` and `start.ps1:102` advertise `mentor@prakalp.edu`, but `backend/app/seed.py:232` creates `faculty@prakalp.edu`. Dynamic login probe confirmed `mentor@` fails while `faculty@` succeeds. Align docs or seed alias.

#### AUD-012 — Account enumeration and unauthenticated privileged-role access requests
`POST /api/v1/auth/set-password` returns `404 User account not found.` for unknown emails vs `400` for invalid tokens (`auth.py:247-265`); failed logins write raw emails into `audit_logs.target_id` (`auth.py:211`); `POST /api/v1/auth/request-access` is unauthenticated and accepts `PRINCIPAL`/`HOD`/`COORDINATOR`/`FACULTY` (probe: `201`, `status: PENDING`) without any proof of identity, enabling approval spam/social engineering. Use uniform responses, avoid raw PII in audit fields, and gate elevated requests behind verified institutional email/domain proof.

#### AUD-013 — RBAC permission matrix vs. documentation mismatch
`README.md:9` states audit logs are Admin-only, but `backend/app/rbac.py:93-116` grants `PRINCIPAL` both `users.read` and `audit.read`. Probe confirmed principal receives `200` on `/admin/users` and `/admin/audit-logs`. Confirm intent and update either the matrix or README.

#### AUD-014 — Frontend hygiene & absent automated UI tests
ESLint reports 26 warnings (unused imports/variables across `coordinator/page.tsx`, `student/page.tsx`, `app-sidebar.tsx`, `dashboard-header.tsx`, `dashboard-sidebar.tsx`; missing `settings` dependency in `student-proposal-form.tsx:170`; unused eslint-disable in `data-table.tsx:141`). No frontend/E2E test suite exists; `.playwright-mcp/console-*.log` contains historical UI errors (`404 /api/backend/dashboard/admin/summary`, `405 /api/backend/admin/settings`, `500 /dashboard/admin`) from manual sessions. Add CI lint clean-up and automated smoke tests for sign-in and role dashboards.

#### AUD-015 — Test-suite performance & N+1 query risks
`pytest` took **804.57 s for 30 tests (~26.8 s/test)** due to repeated full schema creation/drop, demo seeding, and bcrypt `rounds=12` hashing. Several serializers/paths call `get_user_roles`/`serialize_user` per row (e.g., `deps.py:139-158`, workspace/admin list endpoints) creating N+1 queries; `serialize_users_bulk` mitigates this where used. Use session-scoped fixtures/transactional rollback for routine runs, keep bcrypt cost high only for production, and adopt eager loading/bulk serialization consistently.

---

## 5. Controls Verified as Effective (Passed)

| Control | Evidence |
|---|---|
| Authentication required on 124/130 routes | Full route dependency-tree introspection; unauthenticated sweep of the 6 public routes returned only expected 200/422 |
| JWT validation | Expired token → `401`; `alg=none` forged token → `401`; authorization re-reads DB roles/status instead of trusting JWT claims (`deps.py:353-371`) |
| CORS origin restriction | `Origin: https://evil.example` produced no `Access-Control-Allow-Origin` header |
| Cross-group IDOR protection | Student reading another group → `403`; unauthenticated → `401` |
| Private project visibility | `_assert_project_read_access` enforces group membership / guide assignment / department scope |
| PDF upload & download hardening | `.pdf` extension, allowed MIME, `%PDF-` magic bytes, configured size limit, generated `{project.id}.pdf` storage path, sanitized `Content-Disposition`, visibility check |
| Password hashing | bcrypt with 12 rounds (`security.py:14-23`) |
| Production secret validation | `config.py:56-68` rejects short/weak `JWT_SECRET` and `AUTO_SEED_DEMO=true` when `APP_ENV=production` |
| TypeScript compilation | Frontend and Cloudflare Worker `tsc --noEmit` both exit 0 |
| Backend pytest suite | 30/30 pass, no test failures or errors |

---

## 6. Prioritized Remediation Roadmap

| Priority | Action | Findings |
|---|---|---|
| **P0 (before production)** | Guard directory endpoints with roles + department scope; disable roster-verification bypass or default to `PENDING` | AUD-001 |
| **P0** | Redact email logs; hash setup tokens at rest; require SMTP + rate-limit `/set-password` | AUD-002 |
| **P0** | Set `APP_ENV=production`, `AUTO_INIT_DB=false`, `AUTO_SEED_DEMO=false` for hosted DBs; remove weak default JWT secret; replace Wrangler CORS placeholder | AUD-003 |
| **P1** | Trusted-proxy IP parsing + shared rate-limit store | AUD-004 |
| **P1** | Lock down `PATCH /auth/profile` department/roll-number edits | AUD-005 |
| **P1** | Authenticate & bound Genkit AI server action; handle missing API key/output gracefully | AUD-008 |
| **P1** | Add security headers and disable `/docs` in production | AUD-007 |
| **P1** | Physical file deletion + confirmation gate for retention cleanup | AUD-006 |
| **P2** | Harden proxy path validation and upstream timeout | AUD-009 |
| **P2** | Add tests for the 45 unreferenced endpoints (esp. retention, exports/logs, approvals, connect-requests, profile, change-password) and introduce frontend/E2E smoke tests | Coverage gap, AUD-014 |
| **P2** | Clean ESLint warnings, remove duplicate route, fix demo account docs, unify account enumeration responses, reconcile RBAC docs, optimize test fixtures & N+1 queries | AUD-010…AUD-015 |

---

## 7. Appendix — Commands Executed

```powershell
& .\backend\.venv\Scripts\python.exe -m pytest -q --tb=short    # from backend/  → 30 passed in 804.57s
bunx tsc --noEmit                                             # from frontend/ → exit 0
bunx tsc --noEmit                                             # from backend/  → exit 0
bun run lint                                                  # from frontend/ → 0 errors, 26 warnings
& .\backend\.venv\Scripts\python.exe %TEMP%\opencode\prakalp_audit_probe.py      # auth/PII/rate-limit/JWT/CORS probes
& .\backend\.venv\Scripts\python.exe %TEMP%\opencode\prakalp_audit_probe2.py     # role matrix/IDOR/demo accounts probes
& .\backend\.venv\Scripts\python.exe %TEMP%\opencode\prakalp_audit_probe3.py     # full 130-route guard inventory + unauth sweep
& .\backend\.venv\Scripts\python.exe %TEMP%\opencode\prakalp_coverage_map.py     # endpoint-to-test coverage estimation
& .\backend\.venv\Scripts\python.exe %TEMP%\opencode\prakalp_db_check.py          # cancelled: remote Supabase unreachable
```

*Note: `uv run --directory backend pytest` fails in this environment with `uv trampoline failed to canonicalize script path` (Windows Smart App Control, as noted in README); running the project venv's Python directly works.*

---

## 8. Post-Fix Verification — branch `audit-fixes`

Owner approved all 12 rows (no `Change`, no `Skip`) with these decisions: Principal restricted to final figures only; ERP roster verification required for every new account; full backend test suite permitted. One commit per finding (`c4600ce0`, `57d3864c`, `f36854f8`, `cb41f8c3`, `a4d870c4`, `d89bada5`, `b42ad27b`, `f921e490`, `ab4866ce`, `97c80e95`, `516308d6`, `7fc59dcb`). No real `.env` secrets were read or edited; no live Supabase connection was made.

### Before → After status (every finding)

| # | Audit ID(s) | Before (at `c4a5fa7e`) | After (at `7fc59dcb`) | Status | Tests / checks |
|---|---|---|---|---|---|
| 1 | AUD-001, part AUD-012 | `eligible-students` and `faculty-guides` needed only login; `verify_with_roster=False` default gave outsiders ACTIVE accounts and full PII | `require_roles("STUDENT","COORDINATOR","HOD","ADMIN")`, department scope + out-of-scope 403; roster verification defaults to `True` (`PENDING` until verified); explicit bypass still available for seeded test flows | **Fixed and verified** | `test_audit_01_*`, `test_auth_rbac.py`, `test_groups_projects.py`, `test_registration_workflow.py` |
| 2 | AUD-002, part AUD-012 | Plaintext `PasswordSetupToken.token` in DB; full email body/token logged at INFO; `set-password` returned 404 vs 400 | SHA-256 token hash at rest (migration `0008`), email fallback logs subject only, uniform `400` on unknown email/invalid token | **Fixed and verified** | `test_audit_02_*`, `test_cpms_final_workflow.py`, `alembic heads` |
| 3 | AUD-003 | `.env.example` had hosted DB + placeholder secret; `docker-compose.yml` weak default `JWT_SECRET` + auto-seed true; Wrangler placeholder CORS | Safe `.env.example`; `config.py` rejects non-local DB in development, requires >=32-char secret and disables auto flags outside development; compose requires `JWT_SECRET`; Wrangler uses `${CORS_ORIGINS}` | **Fixed and verified** | `test_audit_03_*` (note: local `.env` itself was intentionally untouched) |
| 4 | AUD-004 | `X-Forwarded-For` trusted blindly; per-process in-memory counters; 12 rotated headers → all 401 | Only trusted proxy peers (`TRUSTED_PROXY_IPS`) may supply forwarded IP; `login_rate_limits` DB table shared across workers (migration `0009`), 429 after 10 attempts | **Fixed and verified** | `test_audit_04_*` |
| 5 | AUD-005 | `PATCH /auth/profile` allowed self-change of `department_id` and `roll_number` | Both fields locked once set; first save still allowed for new accounts; 403 on change | **Fixed and verified** | `test_audit_05_*` |
| 6 | AUD-006 | Retention cleared DB path but left PDFs on disk; deleted audit logs with no confirmation | `dry_run=True` default with HMAC confirmation token bound to candidate set; confirmed run unlinks only PDFs inside `UPLOAD_ROOT` and archives audit rows via `archived`/`archived_at` (migration `0010`); `audit-logs` listing excludes archived | **Fixed and verified (in isolated `tmp_path`)** | `test_audit_06_*` |
| 7 | AUD-008 | AI server action had no auth, no input cap, `return output!` | `auth()` + `accessToken` check, Zod `min(1).max(6000)`, checked output or error | **Fixed and verified** | `test_audit_07_*`, `frontend tsc --noEmit`, `bun run lint` |
| 8 | AUD-009 | Proxy joined raw path segments; `..` could escape `/api/v1` | Segment regex + `..`/`.`/`%` rejection and normalized `targetUrl.pathname` check | **Fixed and verified (static + compile)** | `test_audit_08_*`, `frontend tsc --noEmit`, `bun run lint` |
| 9 | AUD-007 | No HSTS/CSP/X-Content-Type-Options/X-Frame-Options headers | Headers on FastAPI middleware and `next.config.ts`; CSP starts **report-only** — tell owner before enforcing | **Fixed and verified** | `test_audit_09_*`, `frontend tsc --noEmit`, `bun run lint` |
| 10 | AUD-010 | `/groups/unassigned-students` registered twice | Second copy removed; role guard preserved (coordinator/HOD/admin 200, student/principal 403) | **Fixed and verified** | `test_audit_10_*` |
| 11 | AUD-011, AUD-013 | Docs advertised nonexistent `mentor@prakalp.edu`; README said Admin-only audit logs while Principal had `users.read`/`audit.read` (200) | README + `start.ps1` use `faculty@prakalp.edu` and mark `Password123!` dev-only; PRINCIPAL loses `users.read`/`audit.read` (403 on both endpoints, 200 on analytics); principal dashboard audit view removed | **Fixed and verified** | `test_audit_11_*`, `test_auth_rbac.py`, `frontend tsc --noEmit`, `bun run lint` |
| 12 | AUD-015 (test speed) | 30 tests in 804.57 s (bcrypt 12, repeated seeding) | `BCRYPT_ROUNDS` env (test default 4), session-scoped seeding with per-test SQLite file copy | **Fixed and verified** | `test_audit_12_*`, full suite in ~40 s |

### Tests and checks re-run after all fixes

| Command | Result |
|---|---|
| `& .\.venv\Scripts\python.exe -m pytest -q --tb=short` (from `backend/`) | **51 passed, 2 warnings in 40.02 s** (was 30 passed in 804.57 s) |
| `bunx tsc --noEmit` (from `frontend/`) | exit 0 (0 errors) |
| `bun run lint` (from `frontend/`) | 0 errors, 26 warnings (unchanged from baseline) |
| `bunx tsc --noEmit` (from `backend/`, Cloudflare Worker) | exit 0 (0 errors) |
| `& .\.venv\Scripts\python.exe -m alembic heads` (env-overridden to local SQLite) | single head `0010_archive_audit_logs` |

### Still open (not fixed under this approval)

1. **Live database check:** Root `.env` points at a remote Supabase Session Pooler; connection and migration state on that live DB are **unverified** (hard rule forbids connecting). Run `alembic upgrade head` there only after confirming `APP_ENV=production`, `AUTO_INIT_DB=false`, `AUTO_SEED_DEMO=false` and a strong `JWT_SECRET`; note migrations `0008`–`0010` add hashing of existing setup tokens, `login_rate_limits` and `audit_logs.archived*`.
2. **Endpoint coverage gap:** **45 of 129 `/api/v1` endpoints** had no test reference in the original audit; they are still not fully covered by automated tests.
3. **No frontend/E2E tests:** Frontend unit/component/E2E suite is still absent; findings 7–9 were verified by static assertions, `tsc --noEmit` and ESLint only — no live browser run.
4. **Operational hardening beyond approved FIX DETAILS:** `/docs` and `/openapi.json` exposure in production, per-endpoint rate limiting on `/set-password`, proof of institutional identity on `/auth/request-access` for elevated roles, frontend proxy upstream timeout/response-size limit, ESLint's 26 pre-existing warnings, and N+1 serialization (`AUD-015`) remain as listed in §6.
5. **CSP report-only:** Security headers are active, but CSP is intentionally `Content-Security-Policy-Report-Only`. Review reports before switching to enforcement.
6. **Untracked PDFs:** 42 untracked PDFs in `backend/uploads/proposals/` (generated during test runs) were left untouched; deletion requires owner confirmation.

---

## 9. Master Prompt v2 Execution — branch `fixes-v2`

Date: **2026-12-29** · Branch: `fixes-v2` (branched from `audit-fixes`, `master` untouched).  
No real `.env` secrets were read or edited. No connection was made to remote Supabase. Existing untracked PDFs in `backend/uploads/proposals/` were left untouched.

### Audit Findings 1–12
All 12 audit findings were **already fixed and verified** on `audit-fixes` (`57d3864c` → `7fc59dcb`; see §8 above). None were re-done.

### Role Rename + Approved Changes (C1–C10)

| ID | Commit | Before | After | Status | Tests / Checks |
|---|---|---|---|---|---|
| Rename | `ae3d035c` | Canonical role name was `FACULTY` across RBAC, API, UI, and tests | Renamed `FACULTY` → `MENTOR` with idempotent migration `0011_rename_faculty_role_to_mentor.py` (CSV tokens keep accepting `faculty`/`guide`/`mentor` aliases) | **Fixed and verified** | `MIGRATION_TEST_OK`, `56 passed`, `tsc`, `eslint` |
| C1 | `ba993ff9` | Public sign-in page always displayed `DEMO_ACCOUNTS` and `Password123!`; `admin-ops-panels.tsx` defaulted passwords to `Password123!` | Demo card gated strictly behind `NODE_ENV === "development"` / `NEXT_PUBLIC_APP_ENV === "development"`; hardcoded `Password123!` literals removed from `frontend/app` and `frontend/components` | **Fixed and verified** | `git grep`, `tsc`, `bun run build` |
| C2 | `f79f462c` | `POST /api/v1/auth/register` accepted `verify_with_roster: false` and created `PENDING` accounts for unmatched applicants | Requires matching `StudentProfile(roll_number, department_id)` on ERP roster; rejects unmatched/bypass/unknown-dept requests with uniform `403` | **Fixed and verified** | `test_student_registration_requires_roster_match`, `test_roster_bypass_is_rejected`, `test_audit_01_*`, `38 passed` |
| C3 | `d49a8f49` | `COORDINATOR` could edit all `proposal_config` fields and access retention endpoints; `settings-view.tsx` exposed editable fields to Coordinator | `ADMIN` edits all settings + retention (`require_roles("ADMIN")`); `COORDINATOR` may edit only `edit_window_hours` (other fields return `403`); UI fields disabled accordingly | **Fixed and verified** | `test_c3_settings_permissions_admin_vs_coordinator`, `5 passed` |
| C4 | `7357ade8` | `ADMIN` held `marks.publish` and saw `<MarksVisibilityPanel mode="ADMIN" />` toggle | `marks.publish` removed from `ADMIN`; toggle panel removed from `admin/page.tsx`; Admin sees projects strictly read-only | **Fixed and verified** | `test_workspace_services.py`, `test_scope_and_permissions.py` |
| C5 | `7357ade8` | HOD requested Admin marks visibility toggle; Principal published marks | `marks.publish` granted to `HOD` only; HOD publish updates `Result`, `Project.status = PUBLISHED`, syncs `MarksVisibility(is_visible=True)` (migration `0012`), and notifies students; old request/toggle endpoints removed | **Fixed and verified** | `MIGRATION_0012_OK`, `test_workspace_services.py`, `test_cpms_upgrades.py` |
| C6 | `7357ade8` | `PRINCIPAL` held `projects.publish` and `marks.publish` and saw publish buttons | Both permissions and publish actions removed from `PRINCIPAL` dashboard, `ProjectsTable`, `MarksPipelinePanel`, and `GovernanceWorkflow`; read-only figures, comparison, analytics, results, announcements, and queries kept | **Fixed and verified** | `test_groups_projects.py`, `test_workspace_services.py`, `bun run build` |
| C7 | `eba7b12a` | `GuideAllocation` lacked mentor acceptance state; HOD approved without mentor consent | Added `mentor_status` (`PENDING`/`ACCEPTED`/`DECLINED`), `mentor_responded_at`, `mentor_response_note` (migration `0013`), `POST /api/v1/groups/{id}/guide/{alloc_id}/respond`, server-side `max_groups` check on assign & accept, decline returns group to Coordinator Review, HOD approval requires `ACCEPTED`, Mentor Accept/Decline UI added | **Fixed and verified** | `MIGRATION_0013_OK`, `test_guide_allocation.py`, `test_registration_workflow.py` |
| C8 | `e8e6b331` | `baukit-landing.tsx` and `flow-landing.tsx` claimed attendance tracking | All attendance claims removed from both landing pages | **Fixed and verified** | `git grep`, `bun run build` |
| C9 | `98b7724f` | `settings-view.tsx` Notifications tab had fake toggles with toast-only save | Replaced fake toggles with live in-app notifications feed backed by `workspaceApi.listNotifications()` and `markAllNotificationsRead()` | **Fixed and verified** | `eslint`, `tsc`, `bun run build` |
| C10 | `ebea8749` | Missing `academic_year_id`/`batch_id` filters on endpoints & dashboards; no server check against mixed academic years | Added filters to `/groups`, `/projects`, `/dashboard/summary`, `/workspace/overview`, `/workspace/marks`, `/workspace/analytics` (fixed `batch_id` shadowing bug in `workspace_overview`); enforced same academic year in `_assert_student_can_join`; added shared `AcademicYearBatchFilter` across Admin, Principal, HOD, Coordinator, and Mentor dashboards | **Fixed and verified** | `test_c10_year_batch_filters_and_mixed_year_rejected`, `59 passed` |

### UI Standards (U1–U10, shared components committed in `bf276ccc`)

| ID | Status | Summary |
|---|---|---|
| U1 | **Existing + checked** | `EmptyState` and landing hero sections are centered; tables, forms, and long prose remain left-aligned. Per-screen audit screenshots not yet captured (no live server run). |
| U2 | **Shared tokens added** | Added semantic `--success`, `--warning`, `--danger`, `--info` tokens for both `:root` and `.dark` in `globals.css`. Existing one-off Tailwind badge/button classes across older screens remain for incremental cleanup. |
| U3 | **Partial (new/edited)** | New headings (`Guide Assignments`, `Marks Visibility`, `Results`, `Decline Assignment`) kept 1–2 words; full copy sweep across all untouched screens remains open. |
| U4 | **Existing scale preserved** | Shared `RolePageShell`, `Dialog`, cards, and `EmptyState` follow Tailwind 4px/8px/12px/16px/24px spacing. |
| U5 | **Standardized in Dialog/Card** | Shared `DialogContent` updated to `rounded-[14px]`; globals radius tokens (`4px`, `8px`, `14px`, pill) preserved. |
| U6 | **Fixed and verified** | Replaced `@radix-ui/react-icons` in `mode-toggle.tsx` with `lucide-react`; `git grep` confirms `lucide-react` is the single icon package in `frontend/app`, `frontend/components`, and `frontend/lib`. |
| U7 | **Verified clean** | `git grep` found zero `lorem ipsum` or `foo` placeholders in `frontend/app` and `frontend/components`. |
| U8 | **Shared helper added** | Created `frontend/components/shared/aspect-image.tsx` (`showcase` 16:9 / `avatar` 1:1, `object-cover`, rounded tokens). |
| U9 | **Fixed in Dialog & globals** | `DialogContent` uses `max-h-[90dvh] w-[calc(100%-2rem)] overflow-y-auto`; `globals.css` adds `scroll-padding-bottom` and `scroll-margin-bottom` for focused inputs. Live 360px keyboard test not run. |
| U10 | **Reduced motion hardened** | Global `@media (prefers-reduced-motion: reduce)` caps transition/animation durations and iterations; action buttons include disabled/loading feedback. |

### Final Verification Output (`fixes-v2`)

| Command | Result |
|---|---|
| `py_compile` + SQLite tests (`0011`, `0012`, `0013`) | `MIGRATION_TEST_OK`, `MIGRATION_0012_OK`, `MIGRATION_0013_OK` (exit `0`) |
| `& .\.venv\Scripts\python.exe -m pytest -q` (from `backend/`) | **59 passed, 2 warnings in 82.90s** (exit `0`) |
| `bunx tsc --noEmit` (from `frontend/`) | exit `0` (0 errors) |
| `bunx eslint` (on edited frontend files) | exit `0` (0 errors; 4 pre-existing unused-icon warnings in `coordinator/page.tsx`) |
| `bun run build` (from `frontend/`) | exit `0` — compiled in 88s, 20/20 static pages generated |

### Still Open / Not Run
1. **Live Supabase PostgreSQL check:** Migrations `0008`–`0013` were NOT run against live Supabase (hard rule forbids connecting). Run `alembic upgrade head` on PostgreSQL only after verifying production env flags (`APP_ENV=production`, `AUTO_INIT_DB=false`, `AUTO_SEED_DEMO=false`, strong `JWT_SECRET`), and have active users sign out and back in so JWTs refresh from `FACULTY` to `MENTOR`.
2. **45 untested endpoints & no frontend E2E suite:** Coverage gap from original audit remains open.
3. **360px & desktop live screenshots / keyboard testing:** Not captured because no live dev server + browser pass was executed in this session.
4. **Full U1–U3 copy/class sweep on untouched pages:** Shared tokens, icons, dialogs, reduced-motion, and `AspectImage` are in place; migrating every legacy inline Tailwind color class across all untouched screens is left as a dedicated follow-up.
5. **Untracked PDFs in `backend/uploads/proposals/`:** Left untouched per hard rule (requires owner confirmation before deletion).
6. **CSP report-only:** Still `Content-Security-Policy-Report-Only`; review violation reports before switching to enforcement.
