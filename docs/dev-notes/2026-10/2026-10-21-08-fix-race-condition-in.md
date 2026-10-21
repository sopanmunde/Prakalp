# Fix race condition in approval polling

- Date: 2026-10-21
- Type: perf
- Scope: projects
- Target: deployment pipeline

Applied fix race condition in approval polling for deployment pipeline to keep the projects module consistent with current role and validation rules.

## Verification

- Validated navigation and redirect behavior after sign-in
- Confirmed form validation matches server-side constraints
