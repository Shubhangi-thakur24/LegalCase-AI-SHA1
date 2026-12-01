-- 1. e913ac7b2f40: documents.processing_metadata
ALTER TABLE documents ADD COLUMN IF NOT EXISTS processing_metadata JSONB;

-- 2. 19a4d2f67c10: cases.language, cases.intake_request_id
ALTER TABLE cases ADD COLUMN IF NOT EXISTS language VARCHAR(10);
ALTER TABLE cases ADD COLUMN IF NOT EXISTS intake_request_id UUID;
CREATE UNIQUE INDEX IF NOT EXISTS uq_cases_intake_request_id ON cases (intake_request_id);

-- 3. 001_last_synced_at: last_synced_at on library tables
ALTER TABLE library_bookmarks ADD COLUMN IF NOT EXISTS last_synced_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_library_bookmarks_last_synced ON library_bookmarks (last_synced_at);

ALTER TABLE library_highlights ADD COLUMN IF NOT EXISTS last_synced_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_library_highlights_last_synced ON library_highlights (last_synced_at);

ALTER TABLE library_notes ADD COLUMN IF NOT EXISTS last_synced_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_library_notes_last_synced ON library_notes (last_synced_at);

ALTER TABLE library_collections ADD COLUMN IF NOT EXISTS last_synced_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_library_collections_last_synced ON library_collections (last_synced_at);

ALTER TABLE library_reading_progress ADD COLUMN IF NOT EXISTS last_synced_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_library_reading_progress_last_synced ON library_reading_progress (last_synced_at);

ALTER TABLE library_reading_history ADD COLUMN IF NOT EXISTS last_synced_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_library_reading_history_last_synced ON library_reading_history (last_synced_at);

-- 4. 002_document_verification: documents verification fields
ALTER TABLE documents ADD COLUMN IF NOT EXISTS verification_status VARCHAR(50) DEFAULT 'unverified' NOT NULL;
CREATE INDEX IF NOT EXISTS ix_documents_verification_status ON documents (verification_status);

ALTER TABLE documents ADD COLUMN IF NOT EXISTS full_text_status VARCHAR(30) DEFAULT 'metadata_only' NOT NULL;
CREATE INDEX IF NOT EXISTS ix_documents_full_text_status ON documents (full_text_status);

ALTER TABLE documents ADD COLUMN IF NOT EXISTS content_hash VARCHAR(64);
CREATE INDEX IF NOT EXISTS ix_documents_content_hash ON documents (content_hash);

ALTER TABLE documents ADD COLUMN IF NOT EXISTS last_verified_at TIMESTAMP WITH TIME ZONE;
CREATE INDEX IF NOT EXISTS ix_documents_last_verified_at ON documents (last_verified_at);

CREATE INDEX IF NOT EXISTS ix_documents_verification_full_text ON documents (verification_status, full_text_status);

-- 5. Module 02 indexes (f1e2d3c4b5a6) - safe to run
CREATE INDEX IF NOT EXISTS ix_cases_status_updated_at ON cases (status, updated_at);
CREATE INDEX IF NOT EXISTS ix_documents_case_id_status ON documents (case_id, status);
CREATE INDEX IF NOT EXISTS ix_documents_status_updated_at ON documents (status, updated_at);
CREATE INDEX IF NOT EXISTS ix_analysis_status_created_at ON analyses (status, created_at);
CREATE INDEX IF NOT EXISTS ix_document_chunks_doc_page_chunk ON document_chunks (document_id, page_number, chunk_index);
CREATE INDEX IF NOT EXISTS ix_refresh_sessions_user_id_revoked_at ON refresh_sessions (user_id, revoked_at);

-- 6. Set alembic_version to head (91422e54113e) - requires bypassing RLS
-- First disable RLS on alembic_version (run as postgres/service_role)
ALTER TABLE alembic_version DISABLE ROW LEVEL SECURITY;

-- Then insert the head revision
INSERT INTO alembic_version (version_num) VALUES ('91422e54113e')
ON CONFLICT (version_num) DO UPDATE SET version_num = '91422e54113e';

-- Re-enable RLS if desired (optional)
-- ALTER TABLE alembic_version ENABLE ROW LEVEL SECURITY;
