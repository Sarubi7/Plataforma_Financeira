"""external portfolios

Revision ID: d1e5a8c3f9b2
Revises: c8d41a9f2e3b
Create Date: 2026-11-03 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd1e5a8c3f9b2'
down_revision: Union[str, Sequence[str], None] = 'c8d41a9f2e3b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('portfolios', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                'is_external_reference', sa.Boolean(), nullable=False, server_default=sa.false()
            )
        )

    op.create_table(
        'external_portfolios',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('portfolio_id', sa.Integer(), nullable=False),
        sa.Column('house', sa.String(length=80), nullable=False),
        sa.Column('source_name', sa.String(length=60), nullable=False),
        sa.Column('source_url', sa.String(length=500), nullable=False),
        sa.Column('reference_month', sa.Date(), nullable=False),
        sa.Column('fetched_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.ForeignKeyConstraint(['portfolio_id'], ['portfolios.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('portfolio_id'),
        sa.UniqueConstraint('house', 'reference_month', name='uq_external_house_month'),
    )
    with op.batch_alter_table('external_portfolios', schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f('ix_external_portfolios_reference_month'), ['reference_month'], unique=False
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('external_portfolios', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_external_portfolios_reference_month'))
    op.drop_table('external_portfolios')
    with op.batch_alter_table('portfolios', schema=None) as batch_op:
        batch_op.drop_column('is_external_reference')
