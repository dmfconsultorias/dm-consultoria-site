# G.A.R. — Cadastro direto de consultores (produção)

## Situação
Implementação em Pull Request #7, ainda em rascunho. O cadastro ocorre diretamente no aplicativo, sem convite por e-mail. A conta é criada pela função protegida gar-team no Supabase de produção. A senha provisória é gerada no servidor, entregue apenas uma vez na resposta do cadastro e substituída no primeiro login.

**NÃO INTEGRAR À MAIN ANTES DA HOMOLOGAÇÃO.** GitHub Pages não implanta funções do Supabase.

## Pré-requisitos
1. Confirmar projeto Supabase de produção associado a gar-producao/config.js.
2. Conferir gar_users (org_id, user_id, role), chave única esperada e permissões.
3. Confirmar organização do administrador e papel admin.
4. Verificar a configuração do Auth (senhas e criação de usuários).
5. Credenciais administrativas são gerenciadas exclusivamente pelo Supabase/backend; jamais no JavaScript público.
6. A URL de convite /gar-producao/ativar.html não é usada e pode ser removida da allowlist posteriormente, sem alterar outras URLs.

## Implantação
- Publicar supabase/functions/gar-team/index.ts como função gar-team pelo Supabase.
- Manter autenticação obrigatória de usuário (auth:user); não expor função anônima.
- Conferir as variáveis de ambiente de acesso administrativo e as permissões da função.
- Não alterar o módulo piloto /auditoria/.
- Aguardar testes de ponta a ponta antes de integrar PR #7 à main.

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

**A migração ainda NÃO foi aplicada ao Supabase; a Edge Function ainda NÃO foi publicada.**
Não executar migrations ou criar usuários reais até completar a homologação.

Atenção: a rotina de cadastro lista os projetos disponíveis, mas não oferece edição
posterior das atribuições nesta primeira entrega. Para corrigir atribuições de
usuários existentes, será necessária ampliação administrativa adicional.
