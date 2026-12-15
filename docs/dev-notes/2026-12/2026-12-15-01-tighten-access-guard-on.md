# Tighten access guard on protected routes

- Date: 2026-12-15
- Type: fix
- Scope: auth
- Target: authentication endpoints

Applied tighten access guard on protected routes for authentication endpoints to keep the auth module consistent with current role and validation rules.

## Verification

- Checked related dashboard states for loading and error handling
- Confirmed API responses remain consistent across environments
