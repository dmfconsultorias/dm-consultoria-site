// G.A.R. — gestão segura de consultores da organização.
// Implantação necessária no Supabase de PRODUÇÃO antes de liberar a interface.
import { withSupabase } from "npm:@supabase/server@1";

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
  if (!["list", "invite", "revoke"].includes(String(action)) ||
      typeof org !== "string" || !/^[0-9a-f-]{36}$/i.test(org))
    return reply({ error: "Operação ou organização inválida." }, 400);

  // Acesso administrativo é reavaliado no servidor a CADA solicitação.
  const { data: identity, error: authError } = await ctx.supabase.auth.getUser();
  const callerId = identity?.user?.id;
  if (authError || !callerId || callerId !== ctx.userClaims?.id)
    return reply({ error: "Sessão não autorizada." }, 401);

  const admin = ctx.supabaseAdmin;
  const { data: permission, error: permissionError } = await admin.from("gar_users")
    .select("role").eq("org_id", org).eq("user_id", callerId).maybeSingle();
  if (permissionError) return reply({ error: "Não foi possível validar a permissão." }, 503);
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
    return reply({ members });
  }

  if (action === "invite") {
    const email = String(input.email || "").trim().toLowerCase();
    const name = String(input.name || "").trim();
    if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ||
        name.length < 2 || name.length > 100)
      return reply({ error: "Informe nome e e-mail profissional válidos." }, 400);

    // A chave administrativa jamais sai desta Edge Function.
    const { data, error } = await admin.auth.admin.inviteUserByEmail(email, {
      data: { full_name: name },
      redirectTo: ORIGIN + "/gar-producao/ativar.html",
    });
    if (error || !data.user?.id)
      return reply({ error: "Não foi possível convidar. Confirme se a conta já existe e se o envio de e-mails está configurado." }, 409);

    const { error: membershipError } = await admin.from("gar_users").insert({
      org_id: org, user_id: data.user.id, role: "consultant",
    });
    if (membershipError)
      return reply({ error: "Convite emitido, mas vínculo não concluído. NÃO reenvie: procure o administrador do Supabase para revisar a conta." }, 409);
    return reply({ ok: true, message: "Convite enviado. O consultor receberá um link para ativar sua conta." }, 201);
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
  const { error } = await admin.from("gar_users").delete()
    .eq("org_id", org).eq("user_id", target).eq("role", "consultant");
  if (error) return reply({ error: "Falha ao revogar acesso." }, 503);
  return reply({ ok: true, message: "Acesso à organização revogado. Sessões e acessos já em cache exigem política adicional de revalidação." });
});

export default {
  fetch(req: Request): Promise<Response> | Response {
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: BASE_HEADERS });
    return authenticated(req);
  },
};
