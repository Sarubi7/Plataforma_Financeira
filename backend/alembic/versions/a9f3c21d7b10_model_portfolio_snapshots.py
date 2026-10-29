"""model_portfolio_snapshots

Revision ID: a9f3c21d7b10
Revises: d03fb82c1ff7
Create Date: 2026-10-29 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a9f3c21d7b10'
down_revision: Union[str, Sequence[str], None] = 'd03fb82c1ff7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('model_portfolio_snapshots',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('as_of', sa.Date(), nullable=False),
    sa.Column('trigger', sa.String(length=10), nullable=False),
    sa.Column('target_count', sa.Integer(), nullable=False),
    sa.Column('lookback_days', sa.Integer(), nullable=False),
    sa.Column('n_pool', sa.Integer(), nullable=False),
    sa.Column('n_holdings', sa.Integer(), nullable=False),
    sa.Column('methodology_version', sa.String(length=20), nullable=False),
    sa.Column('risk_free_annual_pct', sa.Float(), nullable=False),
    sa.Column('expected_return_pct', sa.Float(), nullable=False),
    sa.Column('expected_volatility_pct', sa.Float(), nullable=False),
    sa.Column('expected_sharpe', sa.Float(), nullable=False),
    sa.Column('avg_correlation', sa.Float(), nullable=True),
    sa.Column('weights', sa.JSON(), nullable=False),
    sa.Column('payload', sa.JSON(), nullable=False),
    sa.Column('fingerprint', sa.String(length=64), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('model_portfolio_snapshots', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_model_portfolio_snapshots_as_of'), ['as_of'], unique=False)
        batch_op.create_index(batch_op.f('ix_model_portfolio_snapshots_fingerprint'), ['fingerprint'], unique=False)


def downgrade() -> None:
    with op.batch_alter_table('model_portfolio_snapshots', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_model_portfolio_snapshots_fingerprint'))
        batch_op.drop_index(batch_op.f('ix_model_portfolio_snapshots_as_of'))

    op.drop_table('model_portfolio_snapshots')
