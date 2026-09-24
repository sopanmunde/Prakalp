# Fix race condition in approval polling

- Date: 2026-09-24
- Type: chore
- Scope: workspace
- Target: profile settings

Applied fix race condition in approval polling for profile settings to keep the workspace module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Checked related dashboard states for loading and error handling
