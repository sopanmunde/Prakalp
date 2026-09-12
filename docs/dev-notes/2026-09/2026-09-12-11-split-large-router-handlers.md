# Split large router handlers into helpers

- Date: 2026-09-12
- Type: perf
- Scope: seed
- Target: backend proxy routes

Applied split large router handlers into helpers for backend proxy routes to keep the seed module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Inspected rendered layout at desktop and mobile widths
