"""one active borrowing per book

Revision ID: b3a8e5d41c07
Revises: 293a7c541be4
Create Date: 2026-12-17 22:30:00.000000

A book can have only one borrowing that is not returned yet. The unique
index makes the database refuse a second one, even when two requests
arrive at the same time.

If this migration fails, some book already has two open borrowings. Find
them with:

    SELECT isbn, count(*) FROM borrowing
    WHERE returned_at IS NULL GROUP BY isbn HAVING count(*) > 1;

Return or delete the extra rows, then run the migration again.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3a8e5d41c07'
down_revision: Union[str, Sequence[str], None] = '293a7c541be4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(
        'uq_borrowing_active_book',
        'borrowing',
        ['isbn'],
        unique=True,
        postgresql_where=sa.text('returned_at IS NULL'),
        sqlite_where=sa.text('returned_at IS NULL'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('uq_borrowing_active_book', table_name='borrowing')
