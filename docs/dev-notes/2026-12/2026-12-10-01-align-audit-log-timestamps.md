# Align audit log timestamps to utc

- Date: 2026-12-10
- Type: build
- Scope: principal
- Target: backend proxy routes

Applied align audit log timestamps to UTC for backend proxy routes to keep the principal module consistent with current role and validation rules.

## Verification

- Validated navigation and redirect behavior after sign-in
- Confirmed form validation matches server-side constraints
