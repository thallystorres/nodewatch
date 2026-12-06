"""cria agentes e amostras

Revision ID: 802ef7dabf0b
Revises:
Create Date: 2026-12-06 17:25:29.104639

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "802ef7dabf0b"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agentes",
        sa.Column("agent_id", sa.UUID(), primary_key=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("hostname", sa.Text(), nullable=True),
    )
    op.create_table(
        "amostras",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("sample_id", sa.UUID(), nullable=False, unique=True),
        sa.Column(
            "cpu_pct",
            sa.Numeric(5, 2),
            nullable=False,
        ),
        sa.Column(
            "ram_pct",
            sa.Numeric(5, 2),
            nullable=False,
        ),
        sa.Column(
            "disk_pct",
            sa.Numeric(5, 2),
            nullable=False,
        ),
        sa.Column("uptime_s", sa.Integer(), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "agent_id", sa.UUID(), sa.ForeignKey("agentes.agent_id"), nullable=False
        ),
        sa.CheckConstraint("cpu_pct >= 0 AND cpu_pct <= 100", name="check_cpu_pct"),
        sa.CheckConstraint("ram_pct >= 0 AND ram_pct <= 100", name="check_ram_pct"),
        sa.CheckConstraint("disk_pct >= 0 AND disk_pct <= 100", name="check_disk_pct"),
        sa.CheckConstraint("uptime_s >= 0", name="check_uptime_s"),
    )


def downgrade() -> None:
    op.drop_table("amostras")
    op.drop_table("agentes")
