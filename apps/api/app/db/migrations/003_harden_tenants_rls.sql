-- Harden the `tenants` table under least-privilege `citeops_app` role:
-- 1. Revoke UPDATE/DELETE so `citeops_app` can never trigger `ON DELETE CASCADE` across tenants.
-- 2. Enforce Row-Level Security on `tenants` matching `app.current_tenant_id`.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'citeops_app') THEN
        REVOKE UPDATE, DELETE ON tenants FROM citeops_app;
        GRANT SELECT, INSERT ON tenants TO citeops_app;
    END IF;
EXCEPTION
    WHEN insufficient_privilege THEN
        RAISE NOTICE 'Skipping tenants privilege tightening due to hosted DB privileges.';
END
$$;

ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenants FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation_tenants ON tenants;
CREATE POLICY tenant_isolation_tenants ON tenants
    USING (id = NULLIF(current_setting('app.current_tenant_id', true), ''))
    WITH CHECK (id = NULLIF(current_setting('app.current_tenant_id', true), ''));
