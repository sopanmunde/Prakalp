# Split large router handlers into helpers

- Date: 2026-10-29
- Type: style
- Scope: workspace
- Target: HOD approval queue

Applied split large router handlers into helpers for HOD approval queue to keep the workspace module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Checked related dashboard states for loading and error handling
