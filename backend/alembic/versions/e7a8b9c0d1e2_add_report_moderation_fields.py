"""add public_note and is_description_redacted to issue_reports (BL-5.8)

Revision ID: e7a8b9c0d1e2
Revises: d6f7a8b9c0d1
Create Date: 2026-11-30 12:04:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e7a8b9c0d1e2'
down_revision: Union[str, None] = 'd6f7a8b9c0d1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('issue_reports', sa.Column('public_note', sa.String(length=500), nullable=True))
    op.add_column('issue_reports', sa.Column('is_description_redacted', sa.Boolean(), server_default=sa.text('false'), nullable=False))


def downgrade() -> None:
    op.drop_column('issue_reports', 'is_description_redacted')
    op.drop_column('issue_reports', 'public_note')
