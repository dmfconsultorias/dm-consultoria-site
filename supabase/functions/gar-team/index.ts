// G.A.R. — gestão segura de consultores da organização.
// Implantação e homologação no PILOTO antes de liberar em produção.
import { withSupabase } from "npm:@supabase/server@1";
import { createClient } from "npm:@supabase/supabase-js@2";

const ORIGIN = "https://demconsultorias.com.br";
const BASE_HEADERS = {
  "Access-Control-Allow-Origin": ORIGIN,
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Vary": "Origin",
  "Cache-Control": "no-store",
};
const reply = (data: unknown, status = 200) =>
  Response.json(data, { status, headers: BASE_HEADERS });

const authenticated = withSupabase({ auth: "user" }, async (req, ctx) => {
  if (req.method !== "POST") return reply({ error: "Método não permitido." }, 405);
  if (req.headers.get("origin") !== ORIGIN) return reply({ error: "Origem não permitida." }, 403);
  if (!req.headers.get("content-type")?.includes("application/json"))
    return reply({ error: "Envie JSON." }, 415);
  let input: Record<string, unknown>;
  try {
    input = await req.json();
    if (!input || typeof input !== "object" || Array.isArray(input)) throw Error();
  } catch {
    return reply({ error: "Corpo JSON inválido." }, 400);
  }

  const action = input.action;
  const org = input.org;
  if (!["list", "create", "revoke", "change_password"].includes(String(action)))
    return reply({ error: "Operação inválida." }, 400);
  if (action !== "change_password" && (typeof org !== "string" || !/^[0-9a-f-]{36}$/i.test(org)))
    return reply({ error: "Organização inválida." }, 400);

  // Acesso administrativo é reavaliado no servidor a CADA solicitação.
  const { data: identity, error: authError } = await ctx.supabase.auth.getUser();
  const callerId = identity?.user?.id;
  if (authError || !callerId || callerId !== ctx.userClaims?.id)
    return reply({ error: "Sessão não autorizada." }, 401);

  // Cliente administrativo isolado da sessão do usuário. A chave service_role
  // é injetada automaticamente no runtime das Edge Functions hospedadas.
  // Nunca recebe Authorization do navegador e nunca é devolvida na resposta.
  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const serviceRoleKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (!supabaseUrl || !serviceRoleKey) {
    console.error("GAR_TEAM_SERVICE_ROLE_UNAVAILABLE");
    return reply({ error: "Credencial administrativa do servidor indisponível." }, 503);
  }
  const admin = createClient(supabaseUrl, serviceRoleKey, {
    auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false },
  });
  if (action === "change_password") {
    // Troca inicial é validada no servidor; a senha provisória não é reutilizável.
    const { data: current, error: currentError } = await admin.auth.admin.getUserById(callerId);
    if (currentError || !current.user) return reply({ error: "Conta não encontrada." }, 404);
    if (current.user.app_metadata?.gar_password_change_required !== true)
      return reply({ error: "Troca inicial não necessária." }, 403);
    const password = input.password;
    if (typeof password !== "string" || password.length < 14 || password.length > 128 ||
        !/[a-z]/.test(password) || !/[A-Z]/.test(password) || !/[0-9]/.test(password))
      return reply({ error: "A senha deve ter de 14 a 128 caracteres, incluindo maiúsculas, minúsculas e números." }, 400);
    const { error } = await admin.auth.admin.updateUserById(callerId, {
      password,
      app_metadata: { ...current.user.app_metadata, gar_password_change_required: false },
    });
    if (error) return reply({ error: "Falha na atualização da senha." }, 503);
    return reply({ ok: true, message: "Senha alterada. Entre novamente com sua senha definitiva." });
  }
  const { data: permission, error: permissionError } = await admin.from("gar_users")
    .select("role").eq("org_id", org).eq("user_id", callerId).maybeSingle();
  if (permissionError) {
    // Registra somente o erro do PostgREST, sem tokens, e-mail, senha ou JWT.
    console.error("GAR_TEAM_ADMIN_LOOKUP_FAILED", {
      code: permissionError.code ?? "UNKNOWN",
      message: permissionError.message ?? "Falha ao consultar gar_users",
    });
    return reply({
      error: "Não foi possível validar a permissão.",
      diagnostic: "GAR_TEAM_ADMIN_LOOKUP_FAILED",
      db_code: permissionError.code ?? "UNKNOWN",
    }, 503);
  }
  if (permission?.role !== "admin")
    return reply({ error: "Somente administradores desta organização." }, 403);

  if (action === "list") {
    const { data, error } = await admin.from("gar_users").select("user_id,role")
      .eq("org_id", org).eq("role", "consultant").order("user_id").limit(101);
    if (error) return reply({ error: "Falha ao consultar equipe." }, 503);
    if ((data || []).length > 100) return reply({ error: "Limite de listagem excedido; procure o suporte." }, 409);
    const members = [];
    for (const member of data || []) {
      const { data: authData, error: lookupError } = await admin.auth.admin.getUserById(member.user_id);
      if (lookupError) return reply({ error: "Não foi possível consultar identidade de um membro." }, 503);
      const u = authData.user;
      members.push({
        id: member.user_id,
        email: u?.email || "(sem e-mail)",
        name: typeof u?.user_metadata?.full_name === "string"
          ? u.user_metadata.full_name.slice(0, 100) : "",
        confirmed: Boolean(u?.email_confirmed_at),
      });
    }
    const { data: projects, error: projectError } = await admin.from("gar_projects")
      .select("id,name").eq("org_id", org).eq("archived", false).order("name").limit(501);
    if (projectError || !projects || projects.length > 500)
      return reply({ error: "Não foi possível listar os projetos da organização." }, 503);
    const { data: assignments, error: assignError } = await admin.from("gar_assignments")
      .select("project_id,user_id").eq("org_id", org).limit(2001);
    if (assignError || !assignments || assignments.length > 2000)
      return reply({ error: "Não foi possível listar vínculos de projetos." }, 503);
    return reply({ members: members.map(m => ({
      ...m, projects: assignments.filter(a => a.user_id === m.id).map(a => a.project_id),
    })), projects });
  }

  if (action === "create") {
    const email = String(input.email || "").trim().toLowerCase();
    const name = String(input.name || "").trim();
    if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ||
        name.length < 2 || name.length > 100)
      return reply({ error: "Informe nome e e-mail profissional válidos." }, 400);

    // Senha forte criada no servidor e retornada apenas nesta resposta.
    // NUNCA persistir, enviar por e-mail ou registrar em log.
    const bytes = new Uint8Array(24);
    crypto.getRandomValues(bytes);
    const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
    const secret = Array.from(bytes, x => alphabet[x % alphabet.length]).join("");
    const password = "Gar!" + secret + "7z";
    const projectIds = input.projects;
    if (!Array.isArray(projectIds) || !projectIds.length || projectIds.length > 50 ||
        projectIds.some(p => typeof p !== "string" || !/^[0-9a-f-]{36}$/i.test(p)) ||
        new Set(projectIds).size !== projectIds.length)
      return reply({ error: "Selecione de 1 a 50 projetos válidos, sem duplicações." }, 400);
    // Verificar que TODOS os projetos escolhidos pertencem à organização solicitada.
    const { data: allowedProjects, error: projectError } = await admin.from("gar_projects")
      .select("id").eq("org_id", org).eq("archived", false).in("id", projectIds);
    if (projectError || (allowedProjects || []).length !== projectIds.length)
      return reply({ error: "Um ou mais projetos são inválidos para esta organização." }, 400);

    const { data, error } = await admin.auth.admin.createUser({
      email, password, email_confirm: true,
      user_metadata: { full_name: name },
      app_metadata: { gar_password_change_required: true },
    });
    if (error || !data.user?.id)
      return reply({ error: "Não foi possível cadastrar. Confirme se o e-mail já possui conta no sistema." }, 409);

    const { error: membershipError } = await admin.from("gar_users").insert({
      org_id: org, user_id: data.user.id, role: "consultant",
    });
    if (membershipError) {
      // Evitar contas órfãs; se limpeza falhar, solicitar revisão manual.
      const cleanup = await admin.auth.admin.deleteUser(data.user.id);
      return reply({ error: cleanup.error
        ? "Cadastro incompleto; solicite revisão administrativa antes de tentar novamente."
        : "Não foi possível atribuir acesso à organização. Nenhuma conta ativa foi mantida." }, 409);
    }
    const { error: assignmentError } = await admin.from("gar_assignments").insert(
      projectIds.map(project_id => ({ org_id: org, user_id: data.user.id, project_id }))
    );
    if (assignmentError) {
      // Compensação: nunca deixar vínculo parcial para uma conta recém-criada.
      const links = await admin.from("gar_assignments").delete()
        .eq("org_id", org).eq("user_id", data.user.id);
      const member = await admin.from("gar_users").delete()
        .eq("org_id", org).eq("user_id", data.user.id);
      const account = await admin.auth.admin.deleteUser(data.user.id);
      return reply({ error: links.error || member.error || account.error
        ? "Cadastro incompleto. Não repita a operação: solicite revisão administrativa."
        : "Falha ao atribuir os projetos; conta criada foi revertida." }, 409);
    }
    return reply({
      ok: true, password, email,
      message: "Consultor cadastrado. Copie a senha provisória e entregue-a ao profissional por canal seguro; ela não será exibida novamente.",
    }, 201);
  }

  // Revoga apenas o vínculo com a organização, sem apagar a identidade global
  // nem os registros históricos. Um consultor de outra organização não é afetado.
  const target = input.user_id;
  if (typeof target !== "string" || !/^[0-9a-f-]{36}$/i.test(target))
    return reply({ error: "Identificador inválido." }, 400);
  const { data: existing, error: findError } = await admin.from("gar_users")
    .select("role").eq("org_id", org).eq("user_id", target).maybeSingle();
  if (findError || existing?.role !== "consultant")
    return reply({ error: "Vínculo de consultor não encontrado." }, 404);
  // A chave estrangeira gar_assignments(org_id,user_id) referencia gar_users.
  // Excluir primeiro as atribuições; se a remoção do vínculo falhar,
  // a operação exige revisão administrativa antes de ser repetida.
  const { error: assignmentError } = await admin.from("gar_assignments").delete()
    .eq("org_id", org).eq("user_id", target);
  if (assignmentError) return reply({ error: "Falha ao revogar atribuições de projetos." }, 503);
  const { error } = await admin.from("gar_users").delete()
    .eq("org_id", org).eq("user_id", target).eq("role", "consultant");
  if (error) return reply({ error: "Falha ao revogar o vínculo; atribuições já removidas. Solicite revisão administrativa." }, 503);
  return reply({ ok: true, message: "Acesso à organização revogado. Sessões e acessos já em cache exigem política adicional de revalidação." });
});

export default {
  fetch(req: Request): Promise<Response> | Response {
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: BASE_HEADERS });
    return authenticated(req);
  },
};
