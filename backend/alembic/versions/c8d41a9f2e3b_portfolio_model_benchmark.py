"""portfolio model benchmark flag

Revision ID: c8d41a9f2e3b
Revises: f3a7c92e5b1d
Create Date: 2026-11-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c8d41a9f2e3b'
down_revision: Union[str, Sequence[str], None] = 'f3a7c92e5b1d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('portfolios', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'is_model_benchmark', sa.Boolean(), nullable=False, server_default=sa.false()
            )
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('portfolios', schema=None) as batch_op:
        batch_op.drop_column('is_model_benchmark')
