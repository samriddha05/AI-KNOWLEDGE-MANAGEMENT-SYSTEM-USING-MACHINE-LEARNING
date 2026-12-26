-- Initialize pgvector extension for AI Knowledge Management System
CREATE EXTENSION IF NOT EXISTS vector;

-- Confirmation query
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_extension WHERE extname = 'vector'
    ) THEN
        RAISE NOTICE 'pgvector extension successfully initialized';
    ELSE
        RAISE EXCEPTION 'Failed to initialize pgvector extension';
    END IF;
END $$;
