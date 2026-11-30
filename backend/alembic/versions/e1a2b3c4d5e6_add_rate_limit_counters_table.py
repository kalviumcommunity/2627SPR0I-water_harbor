"""add rate_limit_counters table

Revision ID: e1a2b3c4d5e6
Revises: d4f6b8c0e2a3
Create Date: 2026-11-30 10:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e1a2b3c4d5e6'
down_revision: Union[str, None] = 'd4f6b8c0e2a3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'rate_limit_counters',
        sa.Column('key', sa.String(length=255), nullable=False),
        sa.Column('window_start', sa.DateTime(timezone=True), nullable=False),
        sa.Column('count', sa.Integer(), server_default='1', nullable=False),
        sa.PrimaryKeyConstraint('key', 'window_start', name='pk_rate_limit_counters')
    )
    op.create_index(
        'ix_rate_limit_counters_window_start',
        'rate_limit_counters',
        ['window_start'],
        unique=False
    )


def downgrade() -> None:
    op.drop_index('ix_rate_limit_counters_window_start', table_name='rate_limit_counters')
    op.drop_table('rate_limit_counters')
