# Fix race condition in approval polling

- Date: 2026-07-02
- Type: test
- Scope: settings
- Target: project submission workflow

Applied fix race condition in approval polling for project submission workflow to keep the settings module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Confirmed API responses remain consistent across environments
