# CallMed-Banco-de-dados

Conexão MongoDB compartilhada pelos serviços CallMed. `database.py` carrega
`MONGO_URI` e `DB_NAME` do `.env` local e expõe as collections `usuarios`,
`pacientes`, `medicos`, `clinicas`, `especialidades`, `agendamentos`,
`configuracoes`, `configuracoes_usuario`, `logs` e `triagens`.

O backend correspondente é `../CallMed-backend`. Ele também pode conectar
diretamente usando `MONGO_URI` e `DB_NAME` do ambiente, sem ler credenciais no
código-fonte. Configure os valores localmente e nunca os envie ao Git.

**Segurança:** credenciais de banco chegaram a ser incluídas no histórico Git
deste repositório. Remova/rotacione imediatamente o usuário ou senha do MongoDB
afetado; apagar o arquivo em um commit posterior não apaga o segredo dos commits
anteriores. O `.env` local está excluído do Git e foi removido do índice desta
cópia sem apagar o arquivo do computador.

## Pré-triagem e compatibilidade dos documentos

A coleção existente `triagens` guarda as conversas sem exigir uma migração de
schema. Os novos campos `motor_interpretacao`, `base_conhecimento`,
`interpretacoes`, `consentimento_provedor_externo` e `dados.circunstancias` são
opcionais e compatíveis com conversas já persistidas.
`interpretacoes` registra texto normalizado, campos inferidos, origem do
provedor e confirmação posterior do resumo; a mensagem original continua em
`mensagens`. Nenhum paciente, médico ou agendamento foi alterado para adicionar
esses campos. A autorização por paciente continua aplicada pelo backend antes
de ler ou alterar uma conversa.
