# Guard against stale session cookies

- Date: 2026-07-02
- Type: fix
- Scope: appform
- Target: role-based navigation

Applied guard against stale session cookies for role-based navigation to keep the appform module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Checked related dashboard states for loading and error handling
