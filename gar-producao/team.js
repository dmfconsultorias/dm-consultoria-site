// Interface do G.A.R.: apenas administradores online podem gerenciar a equipe.
export function setupTeamManagement({client, org, isAdmin}) {
  const $ = id => document.getElementById(id);
  const panel = $('teamManagement'), link = $('teamLink');
  const form = $('teamForm'), list = $('teamList'), message = $('teamMessage');
  const credentials = $('teamCredentials'), provisional = $('teamProvisional'), projectsSelect = $('teamProjects');
  let busy = false, generation = 0;
  const status = text => { message.textContent = text; };
  const allowed = () => isAdmin() && navigator.onLine && Boolean(org());
  function hide() {
    generation++;
    panel.hidden = true;
    link.hidden = true;
    list.replaceChildren();
    form.reset();
    credentials.hidden = true;
    provisional.value = '';
    status('');
  }
  async function call(action, payload = {}) {
    if (!allowed()) throw Error('Entre online como administrador da organização.');
    const {data, error} = await client().functions.invoke('gar-team', {
      body: {action, org: org(), ...payload},
    });
    if (error) {
      let reason = error.message || 'Falha na operação.';
      try {
        const detail = await error.context?.json();
        if (detail?.error) reason = detail.error;
      } catch { /* Resposta não JSON */ }
      throw Error(reason);
    }
    if (!data || typeof data !== 'object') throw Error('Resposta inválida da gestão de equipe.');
    if (data.error) throw Error(data.error);
    return data;
  }
  async function refresh() {
    const token = ++generation;
    if (!allowed()) { hide(); return; }
    panel.hidden = false;
    link.hidden = false;
    status('Consultando consultores...');
    try {
      const data = await call('list');
      if (token !== generation || !allowed()) return;
      list.replaceChildren();
      projectsSelect.replaceChildren();
      for (const project of (data.projects || [])) {
        projectsSelect.add(new Option(project.name, project.id));
      }
      const members = data.members || [];
      if (!members.length) {
        const empty = document.createElement('p');
        empty.textContent = 'Nenhum consultor vinculado a esta organização.';
        list.append(empty);
      }
      for (const m of members) {
        const row = document.createElement('div');
        row.className = 'teamRow';
        const detail = document.createElement('div');
        const name = document.createElement('strong');
        name.textContent = m.name || m.email;
        const extra = document.createElement('small');
        const linked = (data.projects || []).filter(p => (m.projects || []).includes(p.id)).map(p => p.name);
        extra.textContent = m.email + (m.confirmed ? ' · conta cadastrada' : ' · confirmação pendente') + ' · Projetos: ' + (linked.join(', ') || 'nenhum');
        detail.append(name, extra);
        const revoke = document.createElement('button');
        revoke.type = 'button';
        revoke.className = 'teamRevoke';
        revoke.textContent = 'Revogar acesso';
        revoke.dataset.userId = m.id;
        revoke.dataset.email = m.email;
        row.append(detail, revoke);
        list.append(row);
      }
      status(members.length + ' consultor(es) vinculado(s) à organização.');
    } catch (e) {
      if (token === generation) status('Equipe indisponível: ' + e.message + ' A função segura deve estar publicada no Supabase.');
    }
  }
  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (busy || !allowed()) return;
    const name = $('teamName').value.trim(), email = $('teamEmail').value.trim();
    const projects = Array.from(projectsSelect.selectedOptions, o => o.value);
    if (name.length < 2 || !$('teamEmail').validity.valid || !projects.length) {
      status('Informe nome, e-mail e pelo menos um projeto autorizado.');
      return;
    }
    busy = true;
    $('teamInvite').disabled = true;
    status('Cadastrando profissional...');
    credentials.hidden = true;
    provisional.value = '';
    try {
      const result = await call('create', {name, email, projects});
      form.reset();
      await refresh();
      if (typeof result.password === 'string' && result.password.length > 0) {
        provisional.value = result.password;
        credentials.hidden = false;
      }
      status(result.message || 'Profissional cadastrado.');
    } catch (e) {
      status('Cadastro não concluído: ' + e.message);
    } finally {
      busy = false; $('teamInvite').disabled = false;
    }
  });
  list.addEventListener('click', async event => {
    const button = event.target.closest('button[data-user-id]');
    if (!button || busy || !allowed()) return;
    const email = button.dataset.email, user_id = button.dataset.userId;
    if (!confirm('Revogar o acesso de ' + email + ' a esta organização? O histórico será preservado.')) return;
    busy = true; button.disabled = true;
    try {
      const result = await call('revoke', {user_id});
      await refresh();
      status(result.message || 'Vínculo revogado.');
    } catch (e) {
      status('Não foi possível revogar: ' + e.message);
    } finally { busy = false; button.disabled = false; }
  });
  $('teamCopyPassword').addEventListener('click', async () => {
    if (!provisional.value) return;
    try {
      await navigator.clipboard.writeText(provisional.value);
      status('Senha copiada. Encaminhe somente ao profissional por canal seguro. Evite mensageiros sem proteção e elimine a cópia após o uso.');
    } catch { status('Não foi possível copiar. Selecione a senha provisória manualmente.'); }
  });
  $('teamReload').addEventListener('click', () => { if (!busy) refresh(); });
  return {hide, refresh};
}
