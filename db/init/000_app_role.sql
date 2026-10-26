-- Creates the least-privileged application role.
-- The script is safe on fresh and existing databases; run it as POSTGRES_USER.
\getenv app_password DB_APP_PASSWORD
\getenv postgres_user POSTGRES_USER
\getenv database_name POSTGRES_DB

SELECT format('CREATE ROLE bank_app LOGIN PASSWORD %L', :'app_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bank_app')
\gexec

SELECT format('ALTER ROLE bank_app LOGIN PASSWORD %L', :'app_password')
\gexec

GRANT CONNECT ON DATABASE :"database_name" TO bank_app;
GRANT USAGE ON SCHEMA public TO bank_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO bank_app;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO bank_app;

ALTER DEFAULT PRIVILEGES FOR ROLE :"postgres_user" IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO bank_app;
ALTER DEFAULT PRIVILEGES FOR ROLE :"postgres_user" IN SCHEMA public
  GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO bank_app;
