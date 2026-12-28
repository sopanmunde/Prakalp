"""Regression tests for approved audit findings (see AUDIT_REPORT.md)."""

from __future__ import annotations

import bcrypt

from app.security import hash_password


def test_audit_12_test_config_uses_low_bcrypt_rounds() -> None:
    """Test environment must not pay production bcrypt cost on every seed."""
    hashed = hash_password("rounds-check-password")
    rounds = int(hashed.split("$")[2])
    assert rounds <= 6, f"expected low bcrypt rounds in test config, got {rounds}"
