ALTER TABLE alembic_version DISABLE ROW LEVEL SECURITY;

INSERT INTO alembic_version (version_num) VALUES ('91422e54113e')
ON CONFLICT (version_num) DO UPDATE SET version_num = '91422e54113e';

