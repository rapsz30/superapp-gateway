"""Antrean pemberitahuan asesmen Micro-Credential.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "asesmen_microcred",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True, server_default=sa.func.gen_random_uuid()),
        sa.Column("id_asesmen", sa.String(64), nullable=False, unique=True),
        sa.Column("mahasiswa_id", pg.UUID(as_uuid=True), sa.ForeignKey("orang.id", ondelete="CASCADE"), nullable=False),
        sa.Column("jalur", sa.String(128), nullable=False),
        sa.Column("skor_total", sa.Float(), nullable=False),
        sa.Column("status", sa.String(16), server_default="antre", nullable=False),
        sa.Column("keterangan", sa.String(300)),
        sa.Column("percobaan", sa.Integer(), server_default="0", nullable=False),
        sa.Column("alurkerja_instance_id", sa.String(64)),
        sa.Column("dibuat", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('antre','terkirim','dilewati')", name="ck_asesmen_status"),
    )
    op.create_index("ix_asesmen_antre", "asesmen_microcred", ["dibuat"], postgresql_where=sa.text("status = 'antre'"))


def downgrade() -> None:
    op.drop_table("asesmen_microcred")
