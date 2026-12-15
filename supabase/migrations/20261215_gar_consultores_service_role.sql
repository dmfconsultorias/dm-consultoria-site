-- G.A.R. — permissões mínimas ao cliente administrativo da Edge Function gar-team.
-- Aplicar APENAS no projeto Supabase de PRODUÇÃO, após conferência do ambiente.
-- Não conceder estas permissões a anon nem a authenticated.
-- Sem alteração de registros, sem desativar RLS.
BEGIN;

GRANT USAGE ON SCHEMA public TO service_role;

GRANT SELECT, INSERT, DELETE
ON TABLE public.gar_users
TO service_role;

GRANT SELECT, INSERT, DELETE
ON TABLE public.gar_assignments
TO service_role;

GRANT SELECT
ON TABLE public.gar_projects
TO service_role;

COMMIT;
