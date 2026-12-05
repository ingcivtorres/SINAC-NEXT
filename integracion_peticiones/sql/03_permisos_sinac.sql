-- =====================================================================
-- Rol de ejecución del microservicio SINAC: sólo invoca sinac.pkg_*.
-- Ejecutar después de 01_paquetes_sinac.sql.
-- Contraseña del rol: asignar fuera del script (ALTER ROLE … PASSWORD).
-- =====================================================================

DO $$
DECLARE
  f record;
BEGIN
  FOR f IN
    SELECT p.oid::regprocedure AS firma
    FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
    WHERE n.nspname = 'sinac' AND p.proname LIKE 'pkg\_%'
  LOOP
    EXECUTE format(
      'ALTER FUNCTION %s SECURITY DEFINER SET search_path = pg_catalog, public, sinac',
      f.firma
    );
  END LOOP;
END $$;

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA sinac FROM PUBLIC;

DO $$ BEGIN
  CREATE ROLE app_peticiones LOGIN;
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

GRANT USAGE ON SCHEMA sinac TO app_peticiones;
DO $$
DECLARE
  f record;
BEGIN
  FOR f IN
    SELECT p.oid::regprocedure AS firma
    FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
    WHERE n.nspname = 'sinac' AND p.proname LIKE 'pkg\_%'
  LOOP
    EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO app_peticiones', f.firma);
  END LOOP;
END $$;
