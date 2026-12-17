"""add users.token_version

Revision ID: e92c6f0a7b15
Revises: b3a8e5d41c07
Create Date: 2026-12-17 22:35:00.000000

Access tokens carry the token_version of their user. A password reset
raises it, which cancels every access token issued before the reset.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e92c6f0a7b15'
down_revision: Union[str, Sequence[str], None] = 'b3a8e5d41c07'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'users',
        sa.Column(
            'token_version',
            sa.Integer(),
            server_default=sa.text('0'),
            nullable=False,
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('users', 'token_version')
