# Align audit log timestamps to utc

- Date: 2026-11-21
- Type: chore
- Scope: auth
- Target: admin operations

Applied align audit log timestamps to UTC for admin operations to keep the auth module consistent with current role and validation rules.

## Verification

- Verified role-based access rules against seeded accounts
- Reviewed schema compatibility with existing migrations
