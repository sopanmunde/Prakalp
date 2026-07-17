# Verify migration constraints on initial schema

- Date: 2026-07-17
- Type: fix
- Scope: tests
- Target: authentication endpoints

Applied verify migration constraints on initial schema for authentication endpoints to keep the tests module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Confirmed form validation matches server-side constraints
