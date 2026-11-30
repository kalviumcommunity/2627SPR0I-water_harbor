"""add scale performance indexes

Revision ID: b4d5e6f7a8b9
Revises: a3c4d5e6f7a8
Create Date: 2026-11-30 11:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b4d5e6f7a8b9'
down_revision: Union[str, None] = 'a3c4d5e6f7a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        'ix_issue_reports_water_point_reported',
        'issue_reports',
        ['water_point_id', 'reported_at'],
        unique=False
    )
    op.create_index(
        'ix_issue_reports_status_reported',
        'issue_reports',
        ['status', 'reported_at'],
        unique=False
    )
    op.create_index(
        'ix_issue_reports_assigned_staff_status',
        'issue_reports',
        ['assigned_staff_id', 'status'],
        unique=False
    )
    op.create_index(
        'ix_issue_reports_unresolved_queue',
        'issue_reports',
        ['reported_at'],
        unique=False,
        postgresql_where=sa.text("status = 'reported_unavailable'")
    )


def downgrade() -> None:
    op.drop_index('ix_issue_reports_unresolved_queue', table_name='issue_reports')
    op.drop_index('ix_issue_reports_assigned_staff_status', table_name='issue_reports')
    op.drop_index('ix_issue_reports_status_reported', table_name='issue_reports')
    op.drop_index('ix_issue_reports_water_point_reported', table_name='issue_reports')
