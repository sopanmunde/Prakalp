# Tighten access guard on protected routes

- Date: 2026-07-07
- Type: ci
- Scope: api
- Target: authentication endpoints

Applied tighten access guard on protected routes for authentication endpoints to keep the api module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Validated navigation and redirect behavior after sign-in
