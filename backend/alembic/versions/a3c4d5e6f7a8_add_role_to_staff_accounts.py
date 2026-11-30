"""add role to staff_accounts

Revision ID: a3c4d5e6f7a8
Revises: f2b3c4d5e6f7
Create Date: 2026-11-30 10:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a3c4d5e6f7a8'
down_revision: Union[str, None] = 'f2b3c4d5e6f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'staff_accounts',
        sa.Column('role', sa.String(length=20), server_default='admin', nullable=False)
    )
    op.create_index(
        op.f('ix_staff_accounts_role'),
        'staff_accounts',
        ['role'],
        unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_staff_accounts_role'), table_name='staff_accounts')
    op.drop_column('staff_accounts', 'role')
