\getenv app_role LEOBOT_DB_APP_ROLE
\getenv app_password LEOBOT_DB_APP_PASSWORD
\set ON_ERROR_STOP on

SELECT set_config('app.bootstrap_role', :'app_role', false)
\g /dev/null
SELECT set_config('app.bootstrap_password', :'app_password', false)
\g /dev/null

DO $$
DECLARE
    role_name TEXT := current_setting('app.bootstrap_role', true);
    role_password TEXT := current_setting('app.bootstrap_password', true);
BEGIN
    IF role_name IS NULL OR role_name !~ '^[A-Za-z_][A-Za-z0-9_]*$' THEN
        RAISE EXCEPTION 'LEOBOT_DB_APP_ROLE must be a safe PostgreSQL identifier';
    END IF;
    IF role_password IS NULL OR length(role_password) < 16
       OR role_password IN ('password', 'postgres', 'change-me') THEN
        RAISE EXCEPTION 'LEOBOT_DB_APP_PASSWORD must be a non-placeholder secret of at least 16 characters';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = role_name) THEN
        EXECUTE format(
            'CREATE ROLE %I LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE INHERIT NOREPLICATION PASSWORD %L',
            role_name,
            role_password
        );
    ELSE
        EXECUTE format(
            'ALTER ROLE %I LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE INHERIT NOREPLICATION PASSWORD %L',
            role_name,
            role_password
        );
    END IF;
END
$$;

GRANT CONNECT ON DATABASE :"DBNAME" TO :"app_role";
GRANT USAGE ON SCHEMA public TO :"app_role";
GRANT USAGE ON SCHEMA connector_metadata TO :"app_role";
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO :"app_role";
GRANT SELECT, INSERT, UPDATE, DELETE
    ON ALL TABLES IN SCHEMA connector_metadata TO :"app_role";
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO :"app_role";
GRANT USAGE, SELECT, UPDATE
    ON ALL SEQUENCES IN SCHEMA connector_metadata TO :"app_role";
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"app_role";
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO :"app_role";
ALTER DEFAULT PRIVILEGES IN SCHEMA connector_metadata
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO :"app_role";
ALTER DEFAULT PRIVILEGES IN SCHEMA connector_metadata
    GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO :"app_role";
