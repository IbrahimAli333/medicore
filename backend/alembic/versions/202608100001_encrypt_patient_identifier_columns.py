"""encrypt patient identifier columns

Widens ``patients.identity_number`` and ``patients.social_guarantee_number``
to ``Text`` (Fernet ciphertext exceeds the previous 100-char limit) and
encrypts any existing plaintext rows in place. Safe on an empty database:
the data pass is a no-op when there are no rows to convert.

Revision ID: 202608100001
Revises: 202606290001
Create Date: 2026-08-10
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Optional, Union

import sqlalchemy as sa
from alembic import op

revision: str = "202608100001"
down_revision: Optional[str] = "202606290001"
branch_labels: Optional[Union[str, Sequence[str]]] = None
depends_on: Optional[Union[str, Sequence[str]]] = None

ENCRYPTED_COLUMNS = ("identity_number", "social_guarantee_number")


def upgrade() -> None:
    for column in ENCRYPTED_COLUMNS:
        op.alter_column(
            "patients",
            column,
            existing_type=sa.String(length=100),
            type_=sa.Text(),
            existing_nullable=True,
        )

    connection = op.get_bind()
    for column in ENCRYPTED_COLUMNS:
        rows = connection.execute(
            sa.text(
                f"SELECT id, {column} AS value FROM patients "
                f"WHERE {column} IS NOT NULL AND {column} NOT LIKE 'enc:v1:%'"
            )
        ).fetchall()
        if not rows:
            continue
        # Import lazily so empty databases never need an encryption key here.
        from app.core.field_crypto import encrypt_value

        for row in rows:
            connection.execute(
                sa.text(f"UPDATE patients SET {column} = :value WHERE id = :id"),
                {"value": encrypt_value(row.value), "id": row.id},
            )


def downgrade() -> None:
    connection = op.get_bind()
    for column in ENCRYPTED_COLUMNS:
        rows = connection.execute(
            sa.text(
                f"SELECT id, {column} AS value FROM patients "
                f"WHERE {column} LIKE 'enc:v1:%'"
            )
        ).fetchall()
        if rows:
            from app.core.field_crypto import decrypt_value

            for row in rows:
                plaintext = decrypt_value(row.value)
                if plaintext is not None and len(plaintext) > 100:
                    raise RuntimeError(
                        f"patients.{column} value for id={row.id} exceeds 100 chars; "
                        "cannot downgrade without truncation"
                    )
                connection.execute(
                    sa.text(f"UPDATE patients SET {column} = :value WHERE id = :id"),
                    {"value": plaintext, "id": row.id},
                )

    for column in ENCRYPTED_COLUMNS:
        op.alter_column(
            "patients",
            column,
            existing_type=sa.Text(),
            type_=sa.String(length=100),
            existing_nullable=True,
        )
