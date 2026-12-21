-- Allow hosted database owner roles (e.g., Neon `neondb_owner`) to drop privileges
-- into the least-privilege NOBYPASSRLS `citeops_app` role via `set_config('role', 'citeops_app', true)`
-- inside every `tenant_transaction()`.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'citeops_app')
       AND current_user <> 'citeops_app' THEN
        EXECUTE format('GRANT citeops_app TO %I', current_user);
    END IF;
EXCEPTION
    WHEN insufficient_privilege THEN
        RAISE NOTICE 'Skipping GRANT citeops_app due to hosted DB privileges.';
END
$$;
