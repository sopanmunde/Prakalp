"""Hash existing plaintext password setup tokens at rest."""

from __future__ import annotations

import hashlib
import re

from alembic import op
import sqlalchemy as sa

revision = "0008_hash_password_setup_tokens"
down_revision = "0007_page3_schema_hardening"
branch_labels = None
depends_on = None

_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, token FROM password_setup_tokens")).fetchall()
    for row in rows:
        token = row[1]
        if isinstance(token, str) and not _HEX64.fullmatch(token):
            digest = hashlib.sha256(token.strip().encode("utf-8")).hexdigest()
            bind.execute(
                sa.text("UPDATE password_setup_tokens SET token = :digest WHERE id = :id"),
                {"digest": digest, "id": row[0]},
            )


def downgrade() -> None:
    # Plaintext tokens cannot be recovered from hashes.
    pass
