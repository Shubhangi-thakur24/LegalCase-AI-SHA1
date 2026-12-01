-- Legal Knowledge Base Schema with pgvector
-- Run after enabling pgvector extension: CREATE EXTENSION IF NOT EXISTS vector;

-- Sections table: stores document sections with embeddings
CREATE TABLE IF NOT EXISTS sections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_title TEXT NOT NULL,
    section_number TEXT,
    heading TEXT,
    content_text TEXT NOT NULL,
    metadata_json JSONB DEFAULT '{}'::jsonb,
    embedding vector(1536),
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- Citations table: stores citation relationships between documents
CREATE TABLE IF NOT EXISTS citations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_section_id UUID NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    citing_document_title TEXT NOT NULL,
    citation_code TEXT,
    decision_date DATE,
    summary TEXT,
    verbatim_excerpt TEXT,
    created_at TIMESTAMPTZ DEFAULT now(),
    updated_at TIMESTAMPTZ DEFAULT now()
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_sections_document_title ON sections(document_title);
CREATE INDEX IF NOT EXISTS idx_sections_section_number ON sections(section_number);
CREATE INDEX IF NOT EXISTS idx_sections_metadata_gin ON sections USING GIN (metadata_json);
CREATE INDEX IF NOT EXISTS idx_citations_source_section_id ON citations(source_section_id);
CREATE INDEX IF NOT EXISTS idx_citations_citing_document ON citations(citing_document_title);
CREATE INDEX IF NOT EXISTS idx_citations_decision_date ON citations(decision_date);

-- pgvector HNSW index for fast cosine similarity search
CREATE INDEX IF NOT EXISTS idx_sections_embedding_hnsw 
    ON sections USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- Full-text search index for keyword search
ALTER TABLE sections ADD COLUMN IF NOT EXISTS search_vector tsvector 
    GENERATED ALWAYS AS (
        to_tsvector('english', 
            coalesce(document_title, '') || ' ' || 
            coalesce(heading, '') || ' ' || 
            coalesce(content_text, '')
        )
    ) STORED;

CREATE INDEX IF NOT EXISTS idx_sections_search_vector ON sections USING GIN (search_vector);

-- Trigger to auto-update updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS \$\$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
\$\$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS update_sections_updated_at ON sections;
CREATE TRIGGER update_sections_updated_at
    BEFORE UPDATE ON sections
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_citations_updated_at ON citations;
CREATE TRIGGER update_citations_updated_at
    BEFORE UPDATE ON citations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Hybrid search function: combines full-text (ts_rank) + cosine similarity
CREATE OR REPLACE FUNCTION hybrid_search_sections(
    query_text TEXT,
    query_embedding vector,
    top_k INT DEFAULT 10,
    keyword_weight FLOAT DEFAULT 0.4,
    semantic_weight FLOAT DEFAULT 0.6,
    min_keyword_rank FLOAT DEFAULT 0.0,
    min_similarity FLOAT DEFAULT 0.0
)
RETURNS TABLE (
    id UUID,
    document_title TEXT,
    section_number TEXT,
    heading TEXT,
    content_text TEXT,
    metadata_json JSONB,
    keyword_rank FLOAT,
    cosine_similarity FLOAT,
    combined_score FLOAT
) AS \$\$
BEGIN
    RETURN QUERY
    WITH keyword_results AS (
        SELECT 
            id,
            document_title,
            section_number,
            heading,
            content_text,
            metadata_json,
            ts_rank_cd(search_vector, plainto_tsquery('english', query_text)) AS keyword_rank
        FROM sections
        WHERE search_vector @@ plainto_tsquery('english', query_text)
          AND ts_rank_cd(search_vector, plainto_tsquery('english', query_text)) >= min_keyword_rank
    ),
    semantic_results AS (
        SELECT 
            id,
            document_title,
            section_number,
            heading,
            content_text,
            metadata_json,
            1 - (embedding <=> query_embedding) AS cosine_similarity
        FROM sections
        WHERE embedding IS NOT NULL
          AND 1 - (embedding <=> query_embedding) >= min_similarity
    ),
    combined AS (
        SELECT 
            COALESCE(k.id, s.id) AS id,
            COALESCE(k.document_title, s.document_title) AS document_title,
            COALESCE(k.section_number, s.section_number) AS section_number,
            COALESCE(k.heading, s.heading) AS heading,
            COALESCE(k.content_text, s.content_text) AS content_text,
            COALESCE(k.metadata_json, s.metadata_json) AS metadata_json,
            COALESCE(k.keyword_rank, 0) AS keyword_rank,
            COALESCE(s.cosine_similarity, 0) AS cosine_similarity
        FROM keyword_results k
        FULL OUTER JOIN semantic_results s ON k.id = s.id
    ),
    normalized AS (
        SELECT 
            *,
            CASE WHEN max_kw > 0 THEN keyword_rank / max_kw ELSE 0 END AS kw_norm,
            CASE WHEN max_sim > 0 THEN cosine_similarity / max_sim ELSE 0 END AS sim_norm
        FROM combined,
        LATERAL (SELECT max(keyword_rank) AS max_kw FROM combined) m1,
        LATERAL (SELECT max(cosine_similarity) AS max_sim FROM combined) m2
    )
    SELECT 
        id,
        document_title,
        section_number,
        heading,
        content_text,
        metadata_json,
        keyword_rank,
        cosine_similarity,
        (keyword_weight * kw_norm + semantic_weight * sim_norm) AS combined_score
    FROM normalized
    ORDER BY combined_score DESC
    LIMIT top_k;
END;
\$\$ LANGUAGE plpgsql;

-- Alternative simpler hybrid search using reciprocal rank fusion (RRF)
CREATE OR REPLACE FUNCTION hybrid_search_sections_rrf(
    query_text TEXT,
    query_embedding vector,
    top_k INT DEFAULT 10,
    k INT DEFAULT 60
)
RETURNS TABLE (
    id UUID,
    document_title TEXT,
    section_number TEXT,
    heading TEXT,
    content_text TEXT,
    metadata_json JSONB,
    rrf_score FLOAT
) AS \$\$
BEGIN
    RETURN QUERY
    WITH keyword_ranked AS (
        SELECT 
            id,
            document_title,
            section_number,
            heading,
            content_text,
            metadata_json,
            ROW_NUMBER() OVER (ORDER BY ts_rank_cd(search_vector, plainto_tsquery('english', query_text)) DESC) AS kw_rank
        FROM sections
        WHERE search_vector @@ plainto_tsquery('english', query_text)
    ),
    semantic_ranked AS (
        SELECT 
            id,
            document_title,
            section_number,
            heading,
            content_text,
            metadata_json,
            ROW_NUMBER() OVER (ORDER BY (embedding <=> query_embedding) ASC) AS sem_rank
        FROM sections
        WHERE embedding IS NOT NULL
    ),
    fused AS (
        SELECT 
            COALESCE(k.id, s.id) AS id,
            COALESCE(k.document_title, s.document_title) AS document_title,
            COALESCE(k.section_number, s.section_number) AS section_number,
            COALESCE(k.heading, s.heading) AS heading,
            COALESCE(k.content_text, s.content_text) AS content_text,
            COALESCE(k.metadata_json, s.metadata_json) AS metadata_json,
            COALESCE(1.0 / (k + k.kw_rank), 0) + COALESCE(1.0 / (k + s.sem_rank), 0) AS rrf_score
        FROM keyword_ranked k
        FULL OUTER JOIN semantic_ranked s ON k.id = s.id
    )
    SELECT id, document_title, section_number, heading, content_text, metadata_json, rrf_score
    FROM fused
    ORDER BY rrf_score DESC
    LIMIT top_k;
END;
\$\$ LANGUAGE plpgsql;
