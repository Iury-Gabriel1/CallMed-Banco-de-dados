# CallMed-Banco-de-dados

Conexão MongoDB compartilhada pelos serviços CallMed. `database.py` carrega
`MONGO_URI` e `DB_NAME` do `.env` local e expõe as collections `usuarios`,
`pacientes`, `medicos`, `clinicas`, `especialidades`, `agendamentos`,
`configuracoes`, `configuracoes_usuario`, `logs`, `triagens` e `notificacoes`.

As preferências de acessibilidade ficam em `configuracoes_usuario`, vinculadas
ao `usuarioId` autenticado e identificadas por `tipo: "acessibilidade"`.
O backend cria um índice único parcial por usuário para evitar registros
duplicados; não é necessário migrar documentos existentes.

O backend correspondente é `../CallMed-backend`. Ele também pode conectar
diretamente usando `MONGO_URI` e `DB_NAME` do ambiente, sem ler credenciais no
código-fonte. Configure os valores localmente e nunca os envie ao Git.

**Segurança:** credenciais de banco chegaram a ser incluídas no histórico Git
deste repositório. Remova/rotacione imediatamente o usuário ou senha do MongoDB
afetado; apagar o arquivo em um commit posterior não apaga o segredo dos commits
anteriores. O `.env` local está excluído do Git e foi removido do índice desta
cópia sem apagar o arquivo do computador.

## Papéis dos usuários

O backend reconhece os papéis canônicos `admin`, `medico` e `paciente`. Contas
pacientes usam `tipo: "paciente"`. Contas administrativas e profissionais podem
usar `tipo: "admin"`/`tipo: "medico"` ou o formato legado
`tipo: "clinica"` com `tipoClinica: "admin"`/`tipoClinica: "medico"`.

Um documento com `tipo: "clinica"` e sem `tipoClinica` não é reconhecido e não
recebe autorização administrativa ou profissional. Corrija esse dado com uma
migração allowlist revisada; não infira o papel automaticamente para não
conceder acesso indevido. O script aditivo `normalize_legacy_roles.py` cobre
apenas as contas canônicas de demonstração e nunca sobrescreve um valor já
existente.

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

## Catálogo, profissionais e disponibilidade

O matchmaking valida todas as especialidades contra documentos ativos da
collection `especialidades`. O endpoint público de leitura é
`GET /api/catalogo/especialidades`. Um perfil em `medicos` só entra nos
resultados quando está ativo, tem ID persistido e corresponde a uma
especialidade do catálogo. Registros de demonstração são filtrados dos
resultados públicos; linhas repetidas são consolidadas pelo ID, sem apagar
documentos do banco. CRM só aparece publicamente quando a validação foi marcada
por um administrador.

A disponibilidade não vem de horários padrão. Para permitir consulta e reserva,
o perfil precisa ter uma agenda real, por exemplo:

```json
{
  "duracaoConsultaMinutos": 30,
  "fusoHorario": "America/Sao_Paulo",
  "horariosSemana": {
    "1": [{"inicio": "09:00", "fim": "12:00"}],
    "3": [{"inicio": "13:00", "fim": "17:00"}]
  },
  "bloqueios": [{"data": "2099-01-01", "inicio": "09:00", "fim": "10:00"}]
}
```

`horariosSemana` mapeia o dia ISO (`1` = segunda-feira; `7` = domingo) para
faixas de início e fim. A API calcula os slots conforme a duração, aplica
bloqueios e reservas e verifica novamente a disponibilidade no momento do
agendamento. Sem agenda cadastrada, a consulta retorna uma lista vazia.

O backend cria índices únicos parciais em `agendamentos` para a chave da
solicitação do cliente e para cada minuto ocupado pelo profissional. Eles
impedem reenvio idempotente duplicado e conflitos simultâneos de horários
sobrepostos. A primeira inicialização do backend cria esses índices, portanto o
usuário MongoDB configurado no Railway precisa de permissão `createIndex`.

A coleção `notificacoes` é criada pelo repositório MongoDB e indexada por
`usuarioId` + data e por `idempotenciaChave`. Cada registro pertence ao usuário
destinatário e possui tipo, título, mensagem, referência ao agendamento, estado
de leitura e datas de criação/leitura. A chave de idempotência evita que
requisições repetidas da mesma operação criem notificações duplicadas.

O matchmaking não cria uma coleção separada de recomendações. Ele consulta
`medicos`, `especialidades`, `clinicas` e `agendamentos` já existentes e envia
ao backend apenas preferências explícitas da requisição ou da conversação
persistida em `triagens`. A pontuação e suas justificativas são recalculadas
de forma determinística a cada busca; não são armazenadas como dados clínicos
nem usadas para inferir atributos sensíveis.

Se existentes, os perfis profissionais ou clínicas podem informar bairro,
coordenadas validadas e gênero profissional declarado. Esses campos são
opcionais e não substituem especialidade, status ou cadastro profissional.
Coordenadas não são geocodificação automática de endereços e não são enviadas
ao provedor de IA. A distância é calculada no backend por Haversine em linha
reta apenas quando latitude e longitude são fornecidas pelo usuário autorizado
e pelo local real de atendimento.

## Dados fictícios isolados

O script `scripts/seed_demo_agenda.py` do backend usa o conjunto determinístico
descrito em `../CallMed-backend/docs/dados_ficticios.md`. Ele cria ou atualiza
administradores, clínicas, especialidades, médicos, pacientes, agendamentos,
notificações, histórico e pré-triagem. Todos os documentos são identificados por
`dataOrigin: "demo"`, `demoScope: "callmed-local-demo-v1"`, `seedVersion: 1` e
códigos `DEMO-*`. Esses metadados não alteram regras de negócio: o marcador
`isDemo` não é gravado nos registros operacionais porque o backend o usa para
ocultar registros e bloquear agendamentos. O filtro de limpeza ainda reconhece
`isDemo` de versões anteriores do seed.

O script exige `ALLOW_DEMO_DATA=true`, bloqueia `ENVIRONMENT`, `ENV`,
`RAILWAY_ENVIRONMENT`, `RENDER` e `RENDER_SERVICE_ID` de produção, nomes de banco
como `callmed`, `prod` ou `production`, e hosts de `MONGO_URI` que contenham
`callmed`, `prod` ou `production`. `--dry-run` e `--verify` são somente leitura;
`--clean` remove somente documentos fictícios. O seed sem flags cria ou atualiza
registros e aborta se um ID já pertencer a um registro não fictício; nunca
sobrescreve nem exclui dados reais.

`normalize_legacy_roles.py` corrige apenas a ausência de `tipoClinica` em duas
contas legadas fictícias. Por padrão e com `--dry-run`, ele é somente leitura;
a escrita exige `--apply` explícito após autorização e nunca sobrescreve um
valor existente. Não foi executado nesta revisão.

Para testes sem persistência, `scripts/e2e_server.py` carrega o mesmo conjunto
em um repositório em memória e não abre conexão com MongoDB. Cadastros médicos
feitos publicamente iniciam como `pendente_validacao`; só um administrador pode
ativá-los após verificar as credenciais profissionais e a especialidade
declarada.
