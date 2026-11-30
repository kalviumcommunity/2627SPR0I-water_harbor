"""add status check constraints

Revision ID: c5e6f7a8b9c0
Revises: b4d5e6f7a8b9
Create Date: 2026-11-30 11:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c5e6f7a8b9c0'
down_revision: Union[str, None] = 'b4d5e6f7a8b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_check_constraint(
        'ck_issue_reports_status',
        'issue_reports',
        "status IN ('reported_unavailable', 'staff_confirmed_resolved')"
    )
    op.create_check_constraint(
        'ck_water_points_type',
        'water_points',
        "type IS NULL OR type IN ('water_cooler', 'bottle_filler', 'drinking_fountain', 'purifier', 'dispenser', 'tap', 'other')"
    )


def downgrade() -> None:
    op.drop_constraint('ck_water_points_type', 'water_points', type_='check')
    op.drop_constraint('ck_issue_reports_status', 'issue_reports', type_='check')
