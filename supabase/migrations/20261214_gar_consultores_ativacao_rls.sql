-- G.A.R. produção — segurança de cadastro direto
-- REVISAR E TESTAR EM AMBIENTE CONTROLADO ANTES DE EXECUTAR EM PRODUÇÃO.
-- Regras existentes (gar_role, gar_access e gar_edit) foram consultadas em 14/12/2026.
-- A flag é escrita exclusivamente no app_metadata pelo servidor Supabase Auth.
begin;

create or replace function public.gar_account_activated()
returns boolean
language sql
stable security definer
set search_path to ''
as $function$
  select auth.uid() is not null
    and coalesce(auth.jwt() -> 'app_metadata' ->> 'gar_password_change_required', 'false') <> 'true';
$function$;

create or replace function public.gar_role(o uuid)
returns text
language sql
stable security definer
set search_path to ''
as $function$
  select case
    when public.gar_account_activated() then (
      select role from public.gar_users
      where org_id = o and user_id = auth.uid()
    )
    else null
  end;
$function$;

-- Políticas que, diferentemente das outras, possuem um caminho de leitura
-- baseado diretamente em auth.uid(), sem passar obrigatoriamente por gar_role.
drop policy if exists users_read on public.gar_users;
create policy users_read on public.gar_users
  for select to authenticated
  using (
    public.gar_account_activated()
    and (user_id = auth.uid() or public.gar_role(org_id) = 'admin')
  );

drop policy if exists assignments_read on public.gar_assignments;
create policy assignments_read on public.gar_assignments
  for select to authenticated
  using (
    public.gar_account_activated()
    and (user_id = auth.uid() or public.gar_role(org_id) = 'admin')
  );

commit;

-- Aceitação: sem app_metadata flag, usuários antigos permanecem autorizados.
-- Com flag true, acesso a public.gar_role e leituras próprias retorna vazio.
-- Depois de alteração via Edge Function, refazer login/renovar JWT é obrigatório.
