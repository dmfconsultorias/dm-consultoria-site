# G.A.R. — Cadastro de consultores (produção)

## Situação
Esta mudança inclui a área Equipe e consultores, uma Edge Function segura chamada gar-team e uma página de ativação de convite.
IMPORTANTE: GitHub Pages não implanta funções do Supabase. Não integrar a PR na main sem implantar e validar o backend.

## Configurar projeto de produção
1. Usar o projeto Supabase vinculado a gar-producao/config.js, jamais o piloto.
2. Confirmar na tabela public.gar_users as colunas org_id, user_id e role, e os perfis admin e consultant.
3. Confirmar que somente administradores autorizados controlam vínculos na organização correta.
4. Em Authentication > URL Configuration, autorizar https://demconsultorias.com.br/gar-producao/ativar.html como redirect URL.
5. Configurar serviço de envio de e-mail do Supabase Auth e seus limites.
6. Manter a chave de serviço exclusivamente nos segredos do backend; nunca colocá-la no GitHub Pages.

## Implantação da função
- Implantar supabase/functions/gar-team/index.ts como a função gar-team pelo Supabase CLI ou pelo painel.
- Manter autenticação de usuário habilitada; não definir auth:none para essa função.
- A função valida o usuário e o perfil admin no servidor em cada solicitação.
- Conferir compatibilidade do withSupabase auth:user com a versão usada pelo projeto.
- A publicação da interface só deve ocorrer depois de testes completos da função.

## Roteiro de homologação obrigatório
1. Admin da organização A convida um novo e-mail e vê o vínculo como consultor.
2. Destinatário ativa convite, define senha e entra no G.A.R. como consultant.
3. Consultor não pode executar operações gar-team (403).
4. Administrador da organização B não pode listar ou revogar usuários da A.
5. Após revogação, o usuário não pode obter dados, anexos nem sincronizar novos registros.
6. Convite repetido e conta preexistente produzem erro controlado.
7. Verificar falha do SMTP, conectividade e envio de convites.
8. Interface de equipe não aparece offline ou para perfis não administrativos.
9. Service worker da versão nova não prejudica os módulos existentes.
10. Avaliar efeitos de sessões locais em cache e registros pendentes após revogação.

## Limitações atuais
- Convite e inserção do vínculo não são uma transação atômica entre Auth e Database. Se o vínculo falhar, haverá orientação de reparo manual.
- Esta versão convida apenas novos e-mails, não associa contas já existentes.
- Revogar remove o vínculo da organização, mas preserva a identidade global e o histórico.
- A ativação exige internet.
- As políticas de RLS, storage e RPC do Supabase precisam de auditoria específica.

## Reversão
Reverter o HTML e JavaScript no GitHub não remove a função do Supabase. O rollback completo exige desativar/restringir a função separadamente.
