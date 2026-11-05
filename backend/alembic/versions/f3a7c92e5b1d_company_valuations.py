"""company valuations

Revision ID: f3a7c92e5b1d
Revises: a9f3c21d7b10
Create Date: 2026-11-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f3a7c92e5b1d'
down_revision: Union[str, Sequence[str], None] = 'a9f3c21d7b10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'company_valuations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('asset_id', sa.Integer(), nullable=False),
        sa.Column('as_of', sa.Date(), nullable=False),
        sa.Column('computed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('methodology_version', sa.String(length=20), nullable=True),
        sa.Column('sector_class', sa.String(length=20), nullable=False),
        sa.Column('price_at_calc', sa.Float(), nullable=True),
        sa.Column('graham_fair_value', sa.Float(), nullable=True),
        sa.Column('owner_earnings', sa.Float(), nullable=True),
        sa.Column('owner_earnings_yield', sa.Float(), nullable=True),
        sa.Column('wacc', sa.Float(), nullable=True),
        sa.Column('terminal_growth', sa.Float(), nullable=True),
        sa.Column('dcf_fair_value_bear', sa.Float(), nullable=True),
        sa.Column('dcf_fair_value_base', sa.Float(), nullable=True),
        sa.Column('dcf_fair_value_bull', sa.Float(), nullable=True),
        sa.Column('reverse_dcf_implied_growth', sa.Float(), nullable=True),
        sa.Column('multiples_fair_value_pl', sa.Float(), nullable=True),
        sa.Column('multiples_fair_value_pvp', sa.Float(), nullable=True),
        sa.Column('multiples_fair_value_ev_ebitda', sa.Float(), nullable=True),
        sa.Column('consolidated_fair_value', sa.Float(), nullable=True),
        sa.Column('margin_of_safety_pct', sa.Float(), nullable=True),
        sa.Column('margin_of_safety_band', sa.String(length=30), nullable=True),
        sa.Column('confidence', sa.String(length=10), nullable=False),
        sa.Column('inputs_json', sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(['asset_id'], ['assets.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('asset_id', 'as_of', name='uq_valuation_asset_date'),
    )
    with op.batch_alter_table('company_valuations', schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f('ix_company_valuations_asset_id'), ['asset_id'], unique=False
        )
        batch_op.create_index(
            batch_op.f('ix_company_valuations_as_of'), ['as_of'], unique=False
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('company_valuations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_company_valuations_as_of'))
        batch_op.drop_index(batch_op.f('ix_company_valuations_asset_id'))
    op.drop_table('company_valuations')
