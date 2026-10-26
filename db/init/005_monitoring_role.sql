-- Role exclusiva do postgres_exporter; não é usada pela aplicação.
-- Executada no primeiro bootstrap do volume. Em volumes existentes, use
-- bash scripts/migrate-db.sh após definir DB_EXPORTER_PASSWORD em infra/.env.

\getenv exporter_password DB_EXPORTER_PASSWORD
\getenv database_name POSTGRES_DB

SELECT format('CREATE ROLE prometheus_exporter LOGIN PASSWORD %L', :'exporter_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'prometheus_exporter')
\gexec

ALTER ROLE prometheus_exporter LOGIN PASSWORD :'exporter_password';
GRANT CONNECT ON DATABASE :"database_name" TO prometheus_exporter;
GRANT pg_monitor TO prometheus_exporter;
