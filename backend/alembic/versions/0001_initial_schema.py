"""Initial database schema matching backend/db/schema.sql.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-31
"""

from pathlib import Path
from typing import Sequence, Union

from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    schema_path = Path(__file__).resolve().parents[2] / "db" / "schema.sql"
    sql = schema_path.read_text(encoding="utf-8")
    op.execute(sql)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON audit_logs;")
    op.execute("DROP FUNCTION IF EXISTS prevent_audit_log_mutation();")
    for table in [
        "audit_logs",
        "analysis_model_versions",
        "model_versions",
        "feedback",
        "share_links",
        "evidence",
        "claims",
        "analyses",
        "submissions",
        "sources",
        "verification_tokens",
        "refresh_tokens",
        "users",
    ]:
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE;")
