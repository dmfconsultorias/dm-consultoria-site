-- G.A.R. PILOTO — REVERTER migração de ativação, se previamente aplicada.
-- Cópia baseada no CSV exportado em 14/12/2026 do projeto dm-consultoria-gar.
-- Executar APENAS após revisão e em caso de rollback no ambiente correto.
-- Não reverte alterações de usuários ou outros dados.
begin;
create or replace function public.gar_role(o uuid)
returns text
language sql
stable security definer
set search_path to ''
as $function$ select role from public.gar_users where org_id=o and user_id=auth.uid() $function$;

drop policy if exists users_read on public.gar_users;
create policy users_read on public.gar_users
 for select to authenticated
 using ((user_id = auth.uid()) or (public.gar_role(org_id) = 'admin'::text));

drop policy if exists assignments_read on public.gar_assignments;
create policy assignments_read on public.gar_assignments
 for select to authenticated
 using ((user_id = auth.uid()) or (public.gar_role(org_id) = 'admin'::text));

drop function if exists public.gar_account_activated();
commit;
