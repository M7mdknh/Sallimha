-- Database roles for staging and production (ADR-0003 #13; docs/PRODUCTION_SETUP.md, "Database").
--
--   sallimha_owner     owns the schema; used ONLY by the release job (migrate, deploy_check)
--   sallimha_app       the web and worker processes: read and write data, but the audit table is insert/select only
--                      (no UPDATE, DELETE or TRUNCATE) and it owns nothing, so it cannot drop or disable a trigger
--   sallimha_readonly  reports and exports
--
-- Idempotent: safe to run again. Run it as a user allowed to create roles (the provider's admin user), connected to
-- the Sallimha database, once BEFORE the first `migrate` (roles and default privileges) and once AFTER it (privileges
-- on the tables that now exist). Later migrations create tables as sallimha_owner, and the default privileges below
-- cover them.
--
-- No password is set here. Set each one in the provider's console or with `\password <role>` in psql, then store the
-- two connection URLs in the secret store: the owner URL for the release job, the app URL for web and worker.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sallimha_owner') THEN
        CREATE ROLE sallimha_owner LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sallimha_app') THEN
        CREATE ROLE sallimha_app LOGIN;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'sallimha_readonly') THEN
        CREATE ROLE sallimha_readonly LOGIN;
    END IF;
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO sallimha_owner, sallimha_app, sallimha_readonly',
                   current_database());
    EXECUTE format('GRANT CREATE ON DATABASE %I TO sallimha_owner', current_database());
END
$$;

-- The owner creates and owns the schema's objects (PostgreSQL 15+ no longer lets every role create in public).
GRANT USAGE, CREATE ON SCHEMA public TO sallimha_owner;
GRANT USAGE ON SCHEMA public TO sallimha_app, sallimha_readonly;

-- Tables and sequences the owner creates from now on.
ALTER DEFAULT PRIVILEGES FOR ROLE sallimha_owner IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO sallimha_app;
ALTER DEFAULT PRIVILEGES FOR ROLE sallimha_owner IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO sallimha_app;
ALTER DEFAULT PRIVILEGES FOR ROLE sallimha_owner IN SCHEMA public
    GRANT SELECT ON TABLES TO sallimha_readonly;

-- Tables that already exist (after the first migrate).
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO sallimha_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO sallimha_app;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO sallimha_readonly;

-- The audit trail is append-only for the application (the triggers in core migrations 0003 and 0008 also refuse it).
DO $$
BEGIN
    IF to_regclass('public.core_auditevent') IS NOT NULL THEN
        REVOKE UPDATE, DELETE, TRUNCATE ON core_auditevent FROM sallimha_app;
    END IF;
END
$$;
