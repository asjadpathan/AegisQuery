-- Initialize pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create dedicated read-only role for SQL Agent
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'aegis_readonly') THEN
        CREATE ROLE aegis_readonly WITH LOGIN PASSWORD 'aegis_readonly';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE aegisquery TO aegis_readonly;
GRANT USAGE ON SCHEMA public TO aegis_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO aegis_readonly;
