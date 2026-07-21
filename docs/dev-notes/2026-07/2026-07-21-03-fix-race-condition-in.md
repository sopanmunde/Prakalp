# Fix race condition in approval polling

- Date: 2026-07-21
- Type: build
- Scope: router
- Target: principal overview

Applied fix race condition in approval polling for principal overview to keep the router module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Inspected rendered layout at desktop and mobile widths
