# G.A.R. — Cadastro direto de consultores (produção)

## Situação
Implementação em Pull Request #7, ainda em rascunho. O cadastro ocorre diretamente no aplicativo, sem convite por e-mail. A conta é criada pela função protegida gar-team no Supabase de produção. A senha provisória é gerada no servidor, entregue apenas uma vez na resposta do cadastro e substituída no primeiro login.

**Piloto homologado para o fluxo principal em 15/12/2026:** cadastro, troca obrigatória de senha, lista de projetos e revogação online. Acesso direto a projetos não autorizados, modo offline e outras superfícies de API não foram auditados integralmente. GitHub Pages não implanta funções do Supabase. **Não integrar à main antes de configurar e conferir o Supabase de produção.**

## Pré-requisitos
1. Confirmar projeto Supabase de produção associado a gar-producao/config.js.
2. Conferir gar_users (org_id, user_id, role), chave única esperada e permissões.
3. Confirmar organização do administrador e papel admin.
4. Verificar a configuração do Auth (senhas e criação de usuários).
5. Credenciais administrativas são gerenciadas exclusivamente pelo Supabase/backend; jamais no JavaScript público.
6. A URL de convite /gar-producao/ativar.html não é usada e pode ser removida da allowlist posteriormente, sem alterar outras URLs.

## Implantação em produção — ordem operacional
1. **Confirmar que o Supabase selecionado é `gar-producao`, não o piloto `dm-consultoria-gar`.**
2. Preparar um ponto de recuperação adequado dos dados de produção e registrar definições atuais de `gar_role`, `users_read`, `assignments_read` antes de modificar RLS. O SQL de rollback **do piloto não deve ser aplicado cegamente em produção**.
3. Executar `supabase/migrations/20261214_gar_consultores_ativacao_rls.sql` em produção. Essa proteção é pré-requisito do primeiro acesso de contas provisórias.
4. Executar `supabase/migrations/20261215_gar_consultores_service_role.sql` em produção. No piloto a falta desses GRANTs produziu `42501: permission denied for table gar_users`.
5. No Supabase de produção, publicar **`supabase/functions/gar-team/index.ts`** como Edge Function `gar-team`. O backend utiliza `withSupabase({auth:"user"})` e cliente administrativo explícito com `SUPABASE_SERVICE_ROLE_KEY`, exclusivamente no servidor. No piloto foi necessário deixar **"Verify JWT with legacy secret" OFF** para esse modelo moderno; a autenticação de usuário permanece obrigatória no código. Não fornecer chaves manualmente ao navegador.
6. Realizar uma única checagem operacional com administrador autorizado: `list` deve exibir consultores/projetos; se falhar, corrigir antes de habilitar a interface. Não criar contas reais para diagnosticar configuração.
7. Após configurar o backend, verificar revisão e checks da PR #7, então liberar merge em `main`. Apenas esse merge publica a interface em `/gar-producao/`.
8. Confirmar versão `V14.18.0-PROD.4` sincronizada em `index.html`, `app.js` e `sw.js`; certificar-se de que o serviço no navegador carregou a nova versão.

Não alterar o módulo piloto `/auditoria/`. Não conceder GRANT a `anon` ou `authenticated`. Não tentar corrigir `42501` desativando políticas RLS.

## Fluxo
1. Administrador escolhe organização, abre Equipe e Consultores e insere nome e e-mail.
2. O administrador seleciona de 1 a 50 projetos da própria organização. A função valida todos os projetos no servidor, consulta perfil admin e cria a conta com senha provisória.
3. Função cria vínculo em gar_users com role consultant e vincula os projetos selecionados em gar_assignments.
4. Senha aparece UMA VEZ no painel do administrador; não é guardada no banco próprio nem no navegador como preferência.
5. Consultor usa e-mail e senha provisória para entrar, e vê tela para definir senha definitiva.
6. Função recebe a senha definitiva e atualiza a conta removendo sinalizador de primeira troca.
7. Consultor entra novamente com a nova senha. Administrador pode revogar vínculo com a organização sem apagar o histórico.

## Segurança e limitações
- A interface bloqueia a operação normal até a mudança da senha. **Isso sozinho NÃO é uma barreira de dados no servidor.** É indispensável comprovar que as políticas RLS, Storage e RPC negam leitura/gravação a usuários pendentes de ativação e revogados, inclusive com JWT antigo.
- A senha é exibida ao administrador e deve ser compartilhada por meio privado e seguro. Evitar capturas de tela e mensagens públicas; apagar a cópia depois do uso.
- Atualização de senha é via API administrativa protegida, sem disparar convite.
- Criação de contas que já existem retorna erro; vínculo de conta preexistente não é suportado nesta versão.
- Se criação do vínculo falhar, o backend tenta excluir a conta criada; falha de compensação exige revisão manual.
- Sem e-mails SMTP, não haverá recuperação de senha por e-mail. Definir procedimento seguro de suporte e reemissão de credenciais em próxima versão.
- Nem os testes do GitHub nem a leitura de código substituem auditoria real das políticas do Supabase.

## Testes de homologação
1. Admin A cria conta nova e recebe senha exibida uma vez.
2. Consultor entra pela primeira vez e não acessa painel antes de alterar senha.
3. Troca de senha; senha antiga falha e a nova funciona.
4. Consulta e alteração direta de dados com JWT provisório: devem ser negadas pelo servidor até ativação (validar/adaptar RLS).
5. Usuário consultant tenta listar/criar/revogar: recebe 403.
6. Admin B tenta gerenciar organização A: recebe 403.
7. Revogação remove acesso online e impede sincronização de pendências.
8. Testes em modo offline, multiabas, usuário existente, falhas de internet.
9. Não há regressão em relatórios, auditoria, evidências e sincronização.
10. Confirmar nova versão do Service Worker e deploy GitHub Pages.

## Migração RLS prévia à ativação
Arquivo: supabase/migrations/20261214_gar_consultores_ativacao_rls.sql

A migração contém gar_account_activated e atualiza gar_role e as políticas de leitura própria
users_read e assignments_read. A ativação usa a flag protegida no JWT
app_metadata.gar_password_change_required=true. Sem a flag, os usuários atuais
mantêm a mesma experiência. É NECESSÁRIO testar rollback, permissões e função de
sincronização em ambiente controlado antes de executar na produção.

**Estado em 15/12/2026:** a migração e a Edge Function foram aplicadas no Supabase do **piloto**, com fluxo principal exercitado e GRANTs internos corrigidos. **Não há confirmação de execução dessas mudanças no Supabase de produção**. A PR #7 continua em rascunho.

Atenção: a rotina de cadastro lista os projetos disponíveis, mas não oferece edição
posterior das atribuições nesta primeira entrega. Para corrigir atribuições de
usuários existentes, será necessária ampliação administrativa adicional.

## Limite da homologação
A seleção de apenas um projeto no menu do consultor e o desaparecimento da organização após revogação demonstram o comportamento online observado, **não** prova abrangente de bloqueio de requisições diretas ou acesso a dados previamente armazenados offline. Antes de disponibilizar o módulo amplamente, acompanhar qualquer falha nesse controle, inclusive JWT antigo, RPCs e Storage. Não prometer revogação instantânea de caches offline.
