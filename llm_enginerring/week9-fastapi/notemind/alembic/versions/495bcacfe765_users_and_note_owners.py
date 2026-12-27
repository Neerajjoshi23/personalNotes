"""users and note owners

Revision ID: 495bcacfe765
Revises: 908bfbb8c7e9
Create Date: 2026-12-27 09:11:53.190587

"""
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '495bcacfe765'
down_revision: Union[str, Sequence[str], None] = '908bfbb8c7e9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'users',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('email', sa.String(length=320), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
    )

    # Step 1: Add owner_id as nullable first so existing rows don't fail
    op.add_column('notes', sa.Column('owner_id', sa.Uuid(), nullable=True))

    # Step 2: Insert legacy placeholder user ('!' cannot be verified) and backfill existing notes
    legacy_id = uuid.uuid4()
    op.execute(
        sa.text("INSERT INTO users (id, email, password_hash) VALUES (:id, 'legacy@notemind.local', '!')")
        .bindparams(id=legacy_id)
    )
    op.execute(
        sa.text("UPDATE notes SET owner_id = :id WHERE owner_id IS NULL")
        .bindparams(id=legacy_id)
    )

    # Step 3: Enforce NOT NULL and add an explicitly named foreign key
    op.alter_column('notes', 'owner_id', nullable=False)
    op.create_foreign_key(
        'fk_notes_owner_id_users', 'notes', 'users', ['owner_id'], ['id'], ondelete='CASCADE'
    )

    # Swap old index for owner-scoped composite index
    op.drop_index(op.f('ix_notes_pinned_updated'), table_name='notes')
    op.create_index('ix_notes_owner_pinned_updated', 'notes', ['owner_id', 'pinned', 'updated_at'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_notes_owner_pinned_updated', table_name='notes')
    op.create_index(op.f('ix_notes_pinned_updated'), 'notes', ['pinned', 'updated_at'], unique=False)
    op.drop_constraint('fk_notes_owner_id_users', 'notes', type_='foreignkey')
    op.drop_column('notes', 'owner_id')
    op.drop_table('users')
