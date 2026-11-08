# Normalize query ordering in admin listings

- Date: 2026-11-08
- Type: fix
- Scope: db
- Target: CPMS service layer

Applied normalize query ordering in admin listings for CPMS service layer to keep the db module consistent with current role and validation rules.

## Verification

- Checked related dashboard states for loading and error handling
- Confirmed form validation matches server-side constraints
