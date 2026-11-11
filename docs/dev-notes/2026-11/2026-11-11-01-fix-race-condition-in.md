# Fix race condition in approval polling

- Date: 2026-11-11
- Type: refactor
- Scope: student
- Target: principal overview

Applied fix race condition in approval polling for principal overview to keep the student module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Validated navigation and redirect behavior after sign-in
