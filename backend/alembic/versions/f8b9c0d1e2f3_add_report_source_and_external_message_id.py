"""add source and external_message_id to issue_reports for WhatsApp reporting

Revision ID: f8b9c0d1e2f3
Revises: e7a8b9c0d1e2
Create Date: 2026-12-02 14:45:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f8b9c0d1e2f3'
down_revision: Union[str, None] = 'e7a8b9c0d1e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'issue_reports',
        sa.Column('source', sa.String(length=32), server_default=sa.text("'web'"), nullable=False),
    )
    op.add_column(
        'issue_reports',
        sa.Column('external_message_id', sa.String(length=128), nullable=True),
    )
    op.create_index('ix_issue_reports_source', 'issue_reports', ['source'], unique=False)
    op.create_check_constraint(
        'ck_issue_reports_source',
        'issue_reports',
        "source IN ('web', 'whatsapp')",
    )
    op.create_unique_constraint(
        'uq_issue_reports_external_message_id',
        'issue_reports',
        ['external_message_id'],
    )


def downgrade() -> None:
    op.drop_constraint('uq_issue_reports_external_message_id', 'issue_reports', type_='unique')
    op.drop_constraint('ck_issue_reports_source', 'issue_reports', type_='check')
    op.drop_index('ix_issue_reports_source', table_name='issue_reports')
    op.drop_column('issue_reports', 'external_message_id')
    op.drop_column('issue_reports', 'source')
