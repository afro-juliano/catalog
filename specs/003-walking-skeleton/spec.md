# Especificação 003 — Walking skeleton local

- **Status:** implementado e validado localmente em containers
- **Fase:** 3 — Walking skeleton local
- **Referências:** `docs/plano-mestre.md`, `AGENTS.md`, `specs/001-base-containers/spec.md`, `specs/002-aws-emulator/spec.md`
- **Última revisão:** 2026-12-17

## 1. Objetivo

Entregar a primeira fatia vertical executável da aplicação **Catálogo de produtos** em ambiente local containerizado, validando de ponta a ponta a inicialização do monolito modular FastAPI, persistência em PostgreSQL com migrations Alembic, seed idempotente, renderização HTML com Jinja2, observabilidade mínima (logs JSON com `request_id` e métricas Prometheus) e execução automatizada de todos os níveis de teste locais, incluindo E2E com Playwright.

Esta fatia também destrava as tarefas pendentes da fundação (`specs/001-base-containers/tasks.md`): `T018` (`test e2e`), `T019` (`test all`) e `T021` (`migrate` e `seed`), além dos critérios `CA-003`, `CA-007` e `CA-009`.

## 2. Escopo

- Pacote modular `app/catalog/` com separação entre configuração, entrada HTTP (API e web), persistência e observabilidade.
- Endpoints HTTP:
  - `GET /health/live`: liveness sem dependência externa.
  - `GET /health/ready`: readiness validando conectividade com o PostgreSQL.
  - `GET /metrics`: métricas RED mínimas no formato Prometheus text exposition.
  - `GET /api/v1/status`: endpoint REST documentado no OpenAPI retornando estado e contagens do catálogo.
  - `GET /`: página HTML mínima renderizada com Jinja2 e CSS estático, sem Node.js ou SPA.
- Schema relacional inicial (`categories` e `products`) gerenciado por SQLAlchemy 2 e migration Alembic `0001_initial_catalog_schema`.
- Seed idempotente (`python -m catalog.db.seed`) que insere categorias e produtos iniciais sem apagar nem sobrescrever dados existentes.
- Logs estruturados em JSON correlacionados por `request_id` (header `X-Request-ID`) sem registro de segredos ou credenciais.
- Comandos canônicos `./scripts/catalog migrate`, `./scripts/catalog seed`, `./scripts/catalog test e2e` e `./scripts/catalog test all`.
- Atualização de `./scripts/catalog test integration` para aplicar migrations em banco limpo antes da suíte de integração.
- Atualização da configuração de containers (`containers/app/Dockerfile`, `compose.yaml`, `compose.test.yaml`), qualidade (`pyproject.toml` incluindo `app/` no Mypy) e workflow local do GitHub Actions (incluindo job `e2e`).

## 3. Fora do escopo

- Busca, filtros, paginação e página de detalhes do catálogo público (Fase 6).
- CRUD administrativo, autenticação OIDC/Cognito e upload de imagens no S3 (Fase 7).
- Chamadas AWS pela aplicação e resolução da limitação de SAN do emulador para containers separados (tratadas antes dos contratos S3 da aplicação).
- Provisionamento, deploy ou destruição de recursos AWS reais (Fases 4 e 5).
- Dashboards avançados ou alertas de produção no Grafana/CloudWatch (Fase 8).
- Node.js, build frontend ou SPA.

## 4. Regras de negócio e comportamento

1. A aplicação deve inicializar validando a configuração por variáveis de ambiente (`APP_ENV`, `LOG_LEVEL`, `DATABASE_URL`, `APP_VERSION`), sem segredos hardcoded no código ou em `alembic.ini`.
2. `GET /health/live` deve responder `200 OK` com `{"status": "ok"}` mesmo se o banco estiver indisponível.
3. `GET /health/ready` deve executar verificação ativa no PostgreSQL (`SELECT 1`), respondendo `200 OK` com `{"status": "ready", "database": "ok"}` quando saudável e `503 Service Unavailable` com `{"status": "unavailable", "database": "error"}` quando a conexão falhar.
4. `GET /api/v1/status` deve responder `200 OK` com `status`, `environment`, `version`, `categories_count` e `products_count`, coerente com o schema OpenAPI gerado em `/openapi.json`.
5. `GET /` deve responder `200 OK` com `text/html; charset=utf-8` renderizado por Jinja2 contendo identificação do catálogo e resumo de categorias e produtos cadastrados.
6. Toda resposta HTTP deve incluir o header `X-Request-ID` (preservando um identificador válido enviado na requisição ou gerando UUIDv4) e emitir log estruturado em JSON com método, rota, status, duração e `request_id`.
7. `GET /metrics` deve expor métricas RED básicas (`catalog_http_requests_total`, `catalog_http_request_duration_seconds_sum`, `catalog_http_request_duration_seconds_count`, `catalog_app_info`) em `text/plain; version=0.0.4; charset=utf-8`, compatível com `containers/prometheus/prometheus.yml`.
8. Toda alteração de schema relacional deve passar por migration Alembic. O schema inicial impõe unicidade de `slug` em categorias e produtos, integridade referencial de `products.category_id -> categories.id` e restrições `price_cents >= 0` e `stock_quantity >= 0`.
9. `./scripts/catalog migrate` e `./scripts/catalog seed` não podem apagar dados existentes. Executar `seed` múltiplas vezes deve ser idempotente e preservar registros pré-existentes.
10. `./scripts/catalog test e2e` deve executar contra aplicação, PostgreSQL e Playwright em containers na rede interna de testes, sem browsers ou Node.js no host e sem credenciais AWS reais.
11. `./scripts/catalog test all` deve executar `unit`, `integration`, `contract` e `e2e` nessa ordem, parar ou reportar o primeiro erro preservando o código de saída e garantir teardown de cada etapa.

## 5. Contratos de API e modelo de dados

### 5.1 Endpoints

| Método e rota | Resposta de sucesso | Erro principal |
|---|---|---|
| `GET /health/live` | `200` `{"status": "ok"}` | — |
| `GET /health/ready` | `200` `{"status": "ready", "database": "ok"}` | `503` `{"status": "unavailable", "database": "error"}` |
| `GET /api/v1/status` | `200` `{"status": "ok", "environment": "...", "version": "...", "categories_count": 2, "products_count": 3}` | `503` se banco indisponível |
| `GET /metrics` | `200` `text/plain; version=0.0.4; charset=utf-8` | — |
| `GET /` | `200` `text/html; charset=utf-8` | `503` se banco indisponível |
| `GET /openapi.json` | `200` especificação OpenAPI 3.x | — |

### 5.2 Modelo de dados inicial

- **`categories`**:
  - `id`: inteiro autoincremento (PK)
  - `name`: texto até 120 caracteres, obrigatório
  - `slug`: texto até 120 caracteres, obrigatório e único
  - `description`: texto opcional
  - `created_at` / `updated_at`: timestamp com fuso horário, default `now()`
- **`products`**:
  - `id`: inteiro autoincremento (PK)
  - `category_id`: inteiro FK `categories.id` (`ON DELETE RESTRICT`), obrigatório
  - `name`: texto até 160 caracteres, obrigatório
  - `slug`: texto até 160 caracteres, obrigatório e único
  - `description`: texto opcional
  - `price_cents`: inteiro obrigatório (`>= 0`)
  - `stock_quantity`: inteiro obrigatório (`>= 0`)
  - `active`: booleano obrigatório (default `true`)
  - `created_at` / `updated_at`: timestamp com fuso horário, default `now()`

## 6. Critérios de aceite

| ID | Cenário | Verificação automatizada |
|---|---|---|
| CA-WS-001 | Liveness e readiness | `GET /health/live` retorna 200 sem banco; `GET /health/ready` retorna 200 com PostgreSQL saudável e 503 quando indisponível. |
| CA-WS-002 | Migrations em banco limpo | `test integration` cria PostgreSQL novo, aplica `alembic upgrade head` duas vezes em execuções independentes e confirma tabelas e restrições. |
| CA-WS-003 | Seed idempotente | Executar `seed` duas vezes cria exatamente as categorias e produtos iniciais sem duplicar nem remover registros extras pré-existentes. |
| CA-WS-004 | Página HTML e OpenAPI | `GET /` renderiza HTML Jinja2 válido com resumo do catálogo; `GET /api/v1/status` e `GET /openapi.json` são coerentes. |
| CA-WS-005 | Observabilidade mínima | Respostas retornam `X-Request-ID`, logs são emitidos em JSON sem credenciais e `GET /metrics` expõe contadores RED para o Prometheus. |
| CA-WS-006 | Ambiente local completo (`CA-003`) | `./scripts/catalog up` sobe `app`, `postgres`, `aws-emulator`, `prometheus` e `grafana` saudáveis e publicados somente em `127.0.0.1`. |
| CA-WS-007 | E2E em container (`CA-009`) | `./scripts/catalog test e2e` sobe aplicação migrada e populada em rede interna e valida o fluxo no Chromium via Playwright em container, com cleanup garantido. |
| CA-WS-008 | Agregação local (`T019`) | `./scripts/catalog test all` executa `unit`, `integration`, `contract` e `e2e`, preservando código de falha e removendo recursos temporários. |
| CA-WS-009 | Qualidade e segurança | `lint` (Ruff, ShellCheck, Hadolint), `typecheck` (Mypy estrito incluindo `app/` e `tests/`) e `scan` passam em containers sem novas vulnerabilidades. |

## 7. Requisitos não funcionais, segurança e observabilidade

- **Segurança:** containers sem privilégios, `cap_drop: ALL`, `no-new-privileges`, usuário não-root `10001:10001` no estágio `runtime`, nenhuma credencial AWS real, nenhum segredo em logs ou arquivos versionados, autoescape habilitado no Jinja2.
- **Observabilidade:** logs JSON com `request_id`, cabeçalho `X-Request-ID` propagado, `/metrics` compatível com o job `catalog` do Prometheus local e health checks reais de liveness/readiness.
- **Tipagem e qualidade:** Mypy estrito cobrindo `app/` e `tests/`; Ruff e Bandit sem exceções injustificadas.

## 8. Impacto em custo e teardown

- Nenhum recurso AWS real é provisionado ou alterado; custo AWS zero.
- Todo estado local reside em volumes Docker do projeto Compose, preservados em `down`, removidos em `clean --yes` e isolados/destruídos por `trap` em cada execução de teste.

## 9. Operações AWS e cobertura do emulador

- Esta fatia não introduz novas operações AWS na aplicação.
- O contrato local permanece restrito a `sts:GetCallerIdentity`, já validado na `specs/002-aws-emulator/spec.md`.
- A limitação de SAN do certificado do emulador continua bloqueando apenas futuras integrações AWS da aplicação (Fase 7 / S3) e não impede o walking skeleton local.

## 10. Estratégia de testes e rollback

- **Unitários (`tests/unit/`):** configuração, formatação/redação de logs JSON, métricas RED, validação de `X-Request-ID`, `GET /health/live`, `GET /health/ready` (positivo e negativo com dependência injetada), contratos dos scripts `migrate`, `seed`, `test e2e` e `test all`.
- **Integração (`tests/integration/`):** aplicação de migrations Alembic em PostgreSQL novo, restrições de integridade, idempotência do seed (incluindo preservação de dados extras), `/health/ready`, `/api/v1/status` e `/` contra PostgreSQL real.
- **Contrato (`tests/contract/`):** manutenção dos contratos STS positivos e negativos sem regressão.
- **E2E (`tests/e2e/`):** navegação com Playwright em container contra `http://catalog-web:8000` (alias de rede do serviço `app`, evitando upgrade HSTS do TLD `.app` no Chromium) na rede interna de testes, validando renderização HTML, dados do seed, endpoints de health, `/metrics` e `/openapi.json`.
- **Rollback:** reverter os arquivos da fatia, reconstruir as imagens e executar `./scripts/catalog clean --yes`. Nenhum recurso externo ou estado remoto é afetado.
