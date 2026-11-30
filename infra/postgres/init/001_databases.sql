CREATE DATABASE datapivot_test;
CREATE DATABASE dolphinscheduler;

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'dolphinscheduler') THEN
    CREATE ROLE dolphinscheduler LOGIN PASSWORD 'dolphinscheduler';
  END IF;
END
$$;

GRANT ALL PRIVILEGES ON DATABASE dolphinscheduler TO dolphinscheduler;

\connect datapivot_test
CREATE EXTENSION IF NOT EXISTS vector;

\connect dolphinscheduler
GRANT ALL ON SCHEMA public TO dolphinscheduler;
