"""add issue_events table for assignment lifecycle tracking (BL-5.2)

Revision ID: d6f7a8b9c0d1
Revises: c5e6f7a8b9c0
Create Date: 2026-11-30 11:47:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd6f7a8b9c0d1'
down_revision: Union[str, None] = 'c5e6f7a8b9c0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'issue_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('report_id', sa.Integer(), nullable=False),
        sa.Column('staff_id', sa.Integer(), nullable=True),
        sa.Column('event_type', sa.String(length=50), nullable=False),
        sa.Column('details', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['report_id'], ['issue_reports.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['staff_id'], ['staff_accounts.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_issue_events_id'), 'issue_events', ['id'], unique=False)
    op.create_index(op.f('ix_issue_events_report_id'), 'issue_events', ['report_id'], unique=False)
    op.create_index(op.f('ix_issue_events_created_at'), 'issue_events', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_issue_events_created_at'), table_name='issue_events')
    op.drop_index(op.f('ix_issue_events_report_id'), table_name='issue_events')
    op.drop_index(op.f('ix_issue_events_id'), table_name='issue_events')
    op.drop_table('issue_events')
