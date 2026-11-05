"""analyst consensus

Revision ID: e2f6b4a1c7d9
Revises: d1e5a8c3f9b2
Create Date: 2026-11-04 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e2f6b4a1c7d9'
down_revision: Union[str, Sequence[str], None] = 'd1e5a8c3f9b2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'analyst_consensus',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('asset_id', sa.Integer(), nullable=False),
        sa.Column('as_of', sa.Date(), nullable=False),
        sa.Column('computed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('methodology_version', sa.String(length=20), nullable=True),
        sa.Column('price_at_calc', sa.Float(), nullable=True),
        sa.Column('target_mean', sa.Float(), nullable=True),
        sa.Column('target_median', sa.Float(), nullable=True),
        sa.Column('target_high', sa.Float(), nullable=True),
        sa.Column('target_low', sa.Float(), nullable=True),
        sa.Column('n_analysts', sa.Integer(), nullable=True),
        sa.Column('recommendation_mean', sa.Float(), nullable=True),
        sa.Column('recommendation_label', sa.String(length=20), nullable=True),
        sa.Column('discount_vs_mean_pct', sa.Float(), nullable=True),
        sa.Column('discount_vs_median_pct', sa.Float(), nullable=True),
        sa.Column('discount_vs_high_pct', sa.Float(), nullable=True),
        sa.Column('discount_vs_low_pct', sa.Float(), nullable=True),
        sa.Column('discount_band', sa.String(length=30), nullable=True),
        sa.Column('relative_range_pct', sa.Float(), nullable=True),
        sa.Column('mean_median_gap_pct', sa.Float(), nullable=True),
        sa.Column('reliability', sa.String(length=15), nullable=False),
        sa.Column('reliability_reasons_json', sa.JSON(), nullable=True),
        sa.Column('distribution_json', sa.JSON(), nullable=True),
        sa.Column('trend_json', sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(['asset_id'], ['assets.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('asset_id', 'as_of', name='uq_consensus_asset_date'),
    )
    with op.batch_alter_table('analyst_consensus', schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f('ix_analyst_consensus_asset_id'), ['asset_id'], unique=False
        )
        batch_op.create_index(
            batch_op.f('ix_analyst_consensus_as_of'), ['as_of'], unique=False
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('analyst_consensus', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_analyst_consensus_as_of'))
        batch_op.drop_index(batch_op.f('ix_analyst_consensus_asset_id'))
    op.drop_table('analyst_consensus')
