# Tighten access guard on protected routes

- Date: 2026-08-19
- Type: fix
- Scope: deploy
- Target: backend proxy routes

Applied tighten access guard on protected routes for backend proxy routes to keep the deploy module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Ran targeted tests for the affected workflow
