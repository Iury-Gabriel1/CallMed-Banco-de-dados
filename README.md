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


---

## CallMed complete: dashboard + Matchmaking + PRESENCIAL/ONLINE + dados demonstrativos + Consultas

### Stack (verificada)
- Backend `CallMed-backend`: Flask + PyMongo, `app.py`, `controllers`, `services`, `repositories`, `models`, `routes`, `scripts`. `InMemoryRepository`. 
- Frontend `Callmed-react`: React 19 + Vite + Expo. `src`,`app`,`api.js`,`services`,`CarePortal`,`HomeOverview`,`MatchmakingPanel`,`AgendaCalendar`,`ProfessionalProfilePanel`,`styles.css`. 
- Banco `CallMed-Banco-de-dados`: `database.py`, `MongoClient`, coleções + `disponibilidades`. 

### Execução
Backend `python app.py` (`SECRET_KEY`,`MONGO_URI`,`DB_NAME`,`CORS_ORIGINS`; `.env` não commitado; `CALLMED` `ENABLE_DEMO_DATA=false` prod). Frontend `npm install`, `VITE_API_URL=http://127.0.0.1:5000/api`, `npm run dev`. `VITE_API_URL`. 

### Modalidades canônicas
`PRESENCIAL` / `ONLINE`. `services/modality.py` ↔ `src/utils/modality.js`. `modalidades`+`modalidade`. presencial/online/ambos. `PRESENCIAL` clínica vinculada; `ONLINE` sem clínica; `_doctor_offers`; `_scheduled_slots` `modalidade`; matchmaking `modalidade`; `_normalize_modality`; invalid→400. 

### Matchmaking
`POST /api/matchmaking`. `_get_patient`,`_active_specialty_catalog`,`_doctor_specialties`,`_doctor_clinics`,`_scheduled`,`get_availability`,`_hidden`,`status=ativo`, filtering pre-scoring,`MATCH_WEIGHTS 35/25/20/10/10+`,`_compatibility`,`criterios`,`nota`,`pagina/por_pagina/total/total_paginas`,`ordenacao`,`_normalize_match_text`,`_contains_filter`,`_validated`,`_public`,`isDemo`,`verificado=false`,**não inventa**. 

### Base demonstrativa (seed idempotente)
`services/demo_dataset.py::build_demo_dataset`. **30 médicos, 10 clínicas, 16 especialidades, 53 grades, 33 profissional-clínica, 84 disponibilidades, +24 agendamentos + notificações.** `isDemo`+`is_demo`+`dataOrigin=demo`+`origem=demo`+`demoCode`,`crmValidado=false`,`verificado=false`,`DEMO-REG`,`@demo.callmed.test`,`(00)`,**sem dado pessoal real**,**Perfil demonstrativo**,**não verificado**. `PRESENCIAL`/`ONLINE`. 

```powershell
python scripts/seed_demo_data.py --dry-run
$env:ENABLE_DEMO_DATA="true"; $env:MONGO_URI="..."; $env:DB_NAME="callmed_test"
python scripts/seed_demo_data.py
python scripts/seed_demo_data.py --verify
```
**Idempotente `demoCode`,2× sem duplicar,preserva reais,nunca apaga/sobrescreve,nunca toca usuários/agendamentos reais,transacional,`production` block,`ENABLE_DEMO_DATA`,não automático.** legado `scripts/seed_demo_agenda.py`,`build_demo_fixtures`,`e2e_server`,`run_demo`. 

### Dashboard
`HomeOverview`. contadores reais `doctors/clinics/specialties/appointments`,`directoryLoading→…`,`directoryErrors→—`,**não 0**,`greetingName user`,`_dedup`,`isDemo`,não hardcode,`_scenario`,**texto integral,`min-width:0`,`overflow-wrap`,`max-width`,`overflow-x`,`@media`,`flex`,`grid`,`@media480`,responsivo,modo claro/escuro**,`directoryReloadKey`,`onRetry`. 

### Consultas
`AgendaCalendar`. `modalidade` `Todas/PRESENCIAL/ONLINE`,`status` `Todos/...`,`STATUS_META`,`_normalize`,`_schedule`,`_emit`,`get_calendar`,`reagendado/concluido/cancelado`,`reagendadas/concluídas/canceladas`,`bloqueios`,**seletores legíveis**,`PRESENCIAL/ONLINE`,`_scheduled`. 

### Segurança/LGPD
`.env`,`.gitignore`,`token_required`,`_authorize`,`sanitize`,`_apply`,`crm` strip,`_is_real`,**demo não verificado**,**sem real-notif**,`_emit`,`production`,`no force/reset/clean`,`no secret`. 

### Testes
`python -m unittest discover -s . -p "test_*.py"` (175 OK); `npm test` (18 OK); `npm run build`. docs `FEATURE_INVENTORY`,`PROJECT_ARCHITECTURE`,`UX_UI_AUDIT`,`QUALITY_AND_TEST_REPORT`,`SECURITY_AUDIT`,`APPOINTMENTS_AUDIT`,`MATCHMAKING_DATA_AUDIT`,`FUNCTIONALITY_PRESERVATION_MATRIX`,`modalidades_e_matchmaking`,`dados_ficticios`. 

### Git
`origin ArthEmmanuel/CallMed-backend`,`origin ArthEmmanuel/Callmed-react`,`origin Iury-Gabriel1/CallMed-Banco-de-dados`,`main`. `git fetch`,`no force`,`no reset --hard`,`no clean`,`no drop`,`no reset`. 
