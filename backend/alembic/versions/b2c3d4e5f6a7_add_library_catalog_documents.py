"""Add library_catalog_documents table

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-11-22 19:40:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'b2c3d4e5f6a7'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'library_catalog_documents',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('doc_id', sa.String(length=255), nullable=False, unique=True),
        sa.Column('title', sa.String(length=500), nullable=False),
        sa.Column('category', sa.String(length=100), nullable=False),
        sa.Column('sub_category', sa.String(length=150), nullable=True),
        sa.Column('court_or_authority', sa.String(length=255), nullable=True),
        sa.Column('citation_or_number', sa.String(length=255), nullable=True),
        sa.Column('publication_date', sa.String(length=50), nullable=True),
        sa.Column('author_publisher', sa.String(length=255), nullable=True),
        sa.Column('source_url', sa.String(length=1000), nullable=True),
        sa.Column('source_identifier', sa.String(length=255), nullable=False),
        sa.Column('language', sa.String(length=20), server_default='en', nullable=False),
        sa.Column('edition_version', sa.String(length=100), nullable=True),
        sa.Column('copyright_license', sa.String(length=255), nullable=True),
        sa.Column('verification_status', sa.String(length=50), server_default='VERIFIED_OFFICIAL', nullable=False),
        sa.Column('completeness_status', sa.String(length=50), server_default='COMPLETE_FULL_TEXT', nullable=False),
        sa.Column('content_hash', sa.String(length=64), nullable=True),
        sa.Column('metadata_json', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('full_text', sa.Text(), nullable=True),
        sa.Column('last_verified_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.UniqueConstraint('source_identifier', name='uq_lib_catalog_source_id')
    )
    op.create_index('ix_lib_catalog_doc_id', 'library_catalog_documents', ['doc_id'])
    op.create_index('ix_lib_catalog_title', 'library_catalog_documents', ['title'])
    op.create_index('ix_lib_catalog_cat', 'library_catalog_documents', ['category'])
    op.create_index('ix_lib_catalog_cat_sub', 'library_catalog_documents', ['category', 'sub_category'])
    op.create_index('ix_lib_catalog_court', 'library_catalog_documents', ['court_or_authority'])
    op.create_index('ix_lib_catalog_verification', 'library_catalog_documents', ['verification_status'])
    op.create_index('ix_lib_catalog_completeness', 'library_catalog_documents', ['completeness_status'])


def downgrade():
    op.drop_index('ix_lib_catalog_completeness', table_name='library_catalog_documents')
    op.drop_index('ix_lib_catalog_verification', table_name='library_catalog_documents')
    op.drop_index('ix_lib_catalog_court', table_name='library_catalog_documents')
    op.drop_index('ix_lib_catalog_cat_sub', table_name='library_catalog_documents')
    op.drop_index('ix_lib_catalog_cat', table_name='library_catalog_documents')
    op.drop_index('ix_lib_catalog_title', table_name='library_catalog_documents')
    op.drop_index('ix_lib_catalog_doc_id', table_name='library_catalog_documents')
    op.drop_table('library_catalog_documents')
