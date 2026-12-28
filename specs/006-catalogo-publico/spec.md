# Especificação 006 — Catálogo público

- **Status:** implementada e validada localmente em containers (aguardando commit/PR para `development`)
- **Fase:** 6 — Catálogo público (antecipada localmente antes da Fase 5 na AWS real, por decisão do usuário em 2026-12-28)
- **Referências:** `docs/plano-mestre.md`, `AGENTS.md`, `specs/001-base-containers/spec.md`, `specs/003-walking-skeleton/spec.md`
- **Última revisão:** 2026-12-28

## 1. Objetivo

Entregar o catálogo público completo de produtos em ambiente local containerizado — tanto via páginas HTML renderizadas no servidor (Jinja2 + HTMX + CSS estático, sem Node.js ou SPA) quanto via API REST documentada em OpenAPI — cobrindo listagem paginada, busca por termo, filtros por categoria e faixa de preço, ordenação, página de detalhes com imagens e observabilidade de buscas sem resultado.

## 2. Escopo

- **Camada de domínio e serviço (`app/catalog/domain/`):**
  - Modelos de domínio e regras puras de filtragem, validação de faixa de preço, ordenação, paginação, formatação de moeda BRL e resolução segura de chaves locais de imagem.
  - `CatalogService` desacoplado do SQLAlchemy via protocolo de repositório, permitindo testes unitários isolados sem PostgreSQL.
- **Persistência e migrations (`app/catalog/db/`):**
  - Nova tabela `product_images` gerenciada por migration Alembic `0002_add_product_images` (`product_id` FK `ON DELETE CASCADE`, `storage_key`, `alt_text`, `position >= 0`, `is_primary`, `created_at`).
  - Índices de consulta em `products` (`active`, `category_id`, `price_cents`) na mesma migration.
  - Repositório SQLAlchemy 2 (`SqlAlchemyCatalogRepository`) sem N+1 (carregando categoria e imagens de forma otimizada).
  - Evolução do seed idempotente (`python -m catalog.db.seed`) para 4 categorias, 15 produtos ativos (cobrindo múltiplas páginas, categorias, faixas de preço e item sem estoque) + 1 produto inativo (para validação de ocultação no catálogo público) + imagens estáticas locais associadas, preservando registros extras pré-existentes.
- **API REST (`/api/v1/...`, coerente com `/openapi.json`):**
  - `GET /api/v1/categories`: lista categorias com contagem de produtos ativos.
  - `GET /api/v1/products`: lista paginada de produtos ativos com busca (`q`), filtro por categoria (`category`), faixa de preço em centavos (`min_price_cents`, `max_price_cents`), ordenação (`sort`), `page` e `page_size`.
  - `GET /api/v1/products/{slug}`: detalhe completo de um produto ativo com categoria e galeria ordenada de imagens (`404` para inexistente ou inativo).
  - Manutenção integral dos endpoints existentes: `GET /health/live`, `GET /health/ready`, `GET /api/v1/status`, `GET /metrics` e `GET /openapi.json`.
- **Interface Web (Jinja2 + HTMX + CSS estático, 100% offline):**
  - `GET /`: vitrine do catálogo público com busca por termo, filtro por categoria, faixa de preço em reais (`min_price`, `max_price`), ordenação, cards de produto (imagem principal, categoria, nome, preço BRL, estoque/disponibilidade), paginação preservando filtros e estado vazio amigável.
  - Interatividade progressiva com HTMX servido localmente em `/static/vendor/htmx-2.0.4.min.js` (versão fixada e checksum SHA-256 verificado; sem CDN e sem Node.js): atualização parcial de `#catalog-results` via fragmento HTML quando `HX-Request: true` e sincronização da URL via `hx-push-url="true"`, mantendo funcionamento completo mesmo sem JavaScript.
  - `GET /produtos/{slug}`: página de detalhes exibindo nome, descrição, categoria (com link filtrado), preço BRL, disponibilidade/quantidade em estoque e galeria de imagens (ou placeholder quando sem imagem), retornando HTML `404` amigável para slug inexistente ou produto inativo.
  - Assets SVG locais leves em `app/catalog/web/static/images/products/` para os produtos do seed (sem egress externo).
- **Observabilidade:**
  - Nova métrica de negócio em `GET /metrics`: `catalog_product_searches_total{outcome="hit"|"empty"}` contabilizando buscas por termo (`q` não vazio) que retornam resultados ou zero resultados.
  - Manutenção de logs JSON estruturados com `request_id` e métricas RED.
- **Testes automatizados em containers:**
  - Unitários (`tests/unit/`), Integração com PostgreSQL 17.12 (`tests/integration/`), Contrato STS preservado (`tests/contract/`) e E2E com Playwright em rede interna (`tests/e2e/`).

## 3. Fora do escopo

- Autenticação administrativa OIDC/Cognito e spike OIDC/HTTPS (Fase 7).
- CRUD administrativo de categorias, produtos, estoque e upload de imagens no S3 (Fase 7).
- URLs pré-assinadas S3 em runtime e resolução da limitação de SAN do AWS Emulator (antes dos contratos S3 da Fase 7).
- Provisionamento, deploy ou teardown na AWS real (Fase 5 — postergada por decisão do usuário para após a evolução local do produto).
- Carrinho, checkout, pedidos, pagamentos ou avaliações de clientes.
- Node.js, bundlers JS, CDN externa ou SPA.
- Dashboards Grafana avançados e alertas CloudWatch (Fase 8).

## 4. Regras de negócio

1. **Visibilidade pública:** o catálogo público (HTML e API REST) exibe **exclusivamente** produtos com `active = true`. Produtos inativos nunca aparecem em listagens, contagens por categoria no catálogo público ou páginas/endpoints de detalhe (retornam `404`).
2. **Busca por termo (`q`):** normaliza espaços nas extremidades; quando não vazia, pesquisa de forma insensível a maiúsculas/minúsculas (`ILIKE`) em `products.name`, `products.description` e `categories.name`. Termos com mais de 100 caracteres são rejeitados (`422` na API; erro de validação amigável na web).
3. **Filtro por categoria (`category`):** filtra por `categories.slug` exato (case-insensitive normalizado em lowercase). Uma categoria inexistente retorna lista vazia (`total_items = 0`, `200 OK`) sem erro 500.
4. **Filtro por faixa de preço:**
   - Na API REST: `min_price_cents` e `max_price_cents` são inteiros `>= 0`. Se `min_price_cents > max_price_cents`, retorna `422 Unprocessable Entity`.
   - Na interface web: `min_price` e `max_price` aceitam valores em reais com ponto ou vírgula decimal (ex.: `500`, `429,90`, `429.90`), convertidos exatamente com `Decimal` para centavos. Valores negativos, malformados ou com `min_price > max_price` não provocam erro 500; renderizam aviso de validação no formulário (`422` HTTP) preservando os valores digitados.
5. **Ordenação (`sort`):** valores permitidos: `name_asc` (padrão), `price_asc`, `price_desc` e `newest` (`created_at DESC, id DESC`), sempre com desempate determinístico por `id ASC`.
6. **Paginação:**
   - `page >= 1` (padrão `1`) e `1 <= page_size <= 50` (padrão `6` na web e na API para consistência).
   - `total_pages = ceil(total_items / page_size)` (ou `0` quando `total_items == 0`).
   - Se `page` for maior que `total_pages` (com `total_items > 0`), retorna `items = []` com os metadados reais de paginação (`200 OK`), sem erro 500.
7. **Estoque:** produtos ativos com `stock_quantity == 0` continuam visíveis no catálogo (com `in_stock = false` e selo `Esgotado` na UI); produtos com `stock_quantity > 0` exibem `in_stock = true` e a quantidade disponível.
8. **Imagens:**
   - Ordenadas por `is_primary DESC, position ASC, id ASC`. A primeira imagem dessa ordenação é usada como `primary_image` na listagem.
   - Resolução segura de `storage_key`: na Fase 6, somente chaves iniciadas por `static/` sem `..`, caracteres de controle ou esquemas URL (`http:`, `https:`, `javascript:`) são convertidas em `/static/...`. A interface de resolução (`ImageUrlResolver`) permite acoplar URLs pré-assinadas do S3 na Fase 7 sem mudar contratos de domínio ou API.
   - Produtos sem imagem cadastrada retornam `primary_image = null` / `images = []` na API e exibem placeholder visual acessível na interface web.
9. **Respostas HTMX vs HTML completo:**
   - Quando `GET /` recebe header `HX-Request: true` (e não `HX-Boosted: true`), retorna apenas o fragmento `#catalog-results` (`_catalog_results.html`) e inclui `Vary: HX-Request`.
   - Sem `HX-Request: true`, retorna a página HTML completa (`index.html`), garantindo navegação direta por URL, compartilhamento de links filtrados e degradação graciosa sem JavaScript.
10. **Métrica de busca sem resultado:** toda consulta pública de produtos com `q` não vazio incrementa `catalog_product_searches_total{outcome="hit"}` quando `total_items > 0` e `catalog_product_searches_total{outcome="empty"}` quando `total_items == 0`.
11. **Preservação do seed e integridade:** executar `python -m catalog.db.seed` múltiplas vezes continua estritamente idempotente e preserva categorias, produtos e imagens extras previamente inseridos.

## 5. Contratos de API e modelo de dados

### 5.1 Endpoints HTTP

| Método e rota | Parâmetros / Comportamento | Resposta de sucesso | Erros principais |
|---|---|---|---|
| `GET /` | `q`, `category`, `min_price`, `max_price`, `sort`, `page`, `page_size` | `200` HTML completo (ou fragmento parcial se `HX-Request: true`) | `422` filtro inválido; `503` banco indisponível |
| `GET /produtos/{slug}` | `slug` do produto | `200` HTML página de detalhes | `404` HTML inexistente/inativo; `503` banco indisponível |
| `GET /api/v1/categories` | — | `200` `{"items": [{"id", "name", "slug", "description", "active_products_count"}]}` | `503` banco indisponível |
| `GET /api/v1/products` | `q`, `category`, `min_price_cents`, `max_price_cents`, `sort`, `page`, `page_size` | `200` `{"items": [...], "pagination": {...}, "filters": {...}}` | `422` validação; `503` banco indisponível |
| `GET /api/v1/products/{slug}` | `slug` do produto | `200` objeto completo do produto com `category` e `images` | `404` inexistente/inativo; `503` banco indisponível |
| `GET /api/v1/status` | Preservado da Spec 003 | `200` status e contagens | `503` banco indisponível |
| `GET /health/live`, `GET /health/ready`, `GET /metrics`, `GET /openapi.json` | Preservados da Spec 003 | `200` | `503` no readiness |

### 5.2 Evolução do modelo de dados (`0002_add_product_images`)

- **Nova tabela `product_images`:**
  - `id`: `Integer`, PK autoincrement
  - `product_id`: `Integer`, FK `products.id` (`ON DELETE CASCADE`), obrigatório, indexado
  - `storage_key`: `String(512)`, obrigatório
  - `alt_text`: `String(255)`, obrigatório, default `""`
  - `position`: `Integer`, obrigatório, default `0`, `CheckConstraint("position >= 0")`
  - `is_primary`: `Boolean`, obrigatório, default `false`
  - `created_at`: `DateTime(timezone=True)`, obrigatório, `server_default=now()`
  - `UniqueConstraint("product_id", "storage_key", name="uq_product_images_product_storage_key")` (garante idempotência natural no seed e evita duplicação da mesma imagem no mesmo produto)
- **Novos índices em `products`:**
  - `ix_products_active_category_id` em `(active, category_id)`
  - `ix_products_active_price_cents` em `(active, price_cents)`

## 6. Critérios de aceite

| ID | Cenário | Verificação automatizada |
|---|---|---|
| CA-CAT-001 | Listagem paginada e ocultação de inativos | `GET /api/v1/products` e `GET /` retornam apenas produtos ativos com paginação correta (`page`, `page_size`, `total_items`, `total_pages`, `has_previous`, `has_next`) e nunca exibem o produto inativo do seed. |
| CA-CAT-002 | Busca por termo | Buscar por termo em nome, descrição ou categoria retorna somente correspondências (case-insensitive) tanto na API quanto na UI. |
| CA-CAT-003 | Filtros combinados e ordenação | Combinar `category`, `min_price`/`max_price` (ou `*_cents`), `q` e `sort` (`name_asc`, `price_asc`, `price_desc`, `newest`) retorna o subconjunto exato e preserva filtros nos links de paginação. |
| CA-CAT-004 | Validação de filtros inválidos | Faixa invertida (`min > max`), preço negativo ou `page < 1` retornam `422` com mensagem clara na API e feedback amigável na UI sem erro 500. |
| CA-CAT-005 | Página e API de detalhes com imagens | `GET /api/v1/products/{slug}` e `GET /produtos/{slug}` exibem nome, descrição, categoria, preço BRL, estoque/esgotado e imagens ordenadas (ou placeholder); slug inexistente ou produto inativo retornam `404`. |
| CA-CAT-006 | Interatividade HTMX offline | Na rede interna de testes (sem internet), o Chromium carrega `/static/vendor/htmx-2.0.4.min.js`, aplica filtros/paginação via `HX-Request: true` atualizando `#catalog-results` e a URL do navegador sem reload completo; acesso direto à URL filtrada renderiza a página completa. |
| CA-CAT-007 | Migration `0002` e seed idempotente | `alembic upgrade head` em banco limpo aplica `0001` e `0002`, impõe constraints de `product_images` (`position >= 0`, unicidade e `ON DELETE CASCADE`) e `seed` executado duas vezes é idempotente preservando registros pré-existentes. |
| CA-CAT-008 | OpenAPI e observabilidade | `/openapi.json` documenta `/api/v1/categories`, `/api/v1/products` e `/api/v1/products/{slug}`; buscas com e sem resultados incrementam `catalog_product_searches_total{outcome="hit"|"empty"}` em `/metrics`; `X-Request-ID` e logs JSON sem segredos permanecem íntegros. |
| CA-CAT-009 | Qualidade, scans e suíte completa em containers | `./scripts/catalog test all` (`unit`, `integration`, `contract`, `e2e`), `lint`, `typecheck`, `infra fmt`, `infra validate` e `scan` passam em containers com código zero. |

## 7. Requisitos não funcionais, segurança e observabilidade

- **Segurança:**
  - Autoescape Jinja2 habilitado; nenhuma interpolação HTML crua (`| safe`) com dados do banco ou query string.
  - Queries 100% parametrizadas via SQLAlchemy 2 (sem concatenação SQL); escape de curingas `%` e `_` em termos `ILIKE` quando necessário para evitar padrões inesperados.
  - Validação rígida de `storage_key` local rejeitando path traversal (`..`) e esquemas externos.
  - Asset HTMX fixado em versão específica (`2.0.4`) e verificado por SHA-256 em teste unitário; zero requisições a CDNs externas.
  - Nenhuma credencial AWS real, nenhum segredo em logs.
- **Desempenho e acessibilidade:**
  - Sem queries N+1 na listagem (carregamento antecipado de `category` e `images`).
  - HTML semântico (`<main>`, `<nav>`, `<form>`, `<label>`, `aria-live="polite"` na área de resultados, `alt` em todas as imagens e foco visível).
- **Observabilidade:**
  - Métrica `catalog_product_searches_total{outcome="hit"|"empty"}` em `/metrics` + RED + logs JSON com `request_id`.

## 8. Impacto em custo e teardown

- Nenhum recurso AWS real é provisionado ou alterado nesta fatia (custo AWS zero).
- Nenhum arquivo Terraform é alterado.
- Teardown local preservado pelos comandos `./scripts/catalog down` e `./scripts/catalog clean --yes`, com volumes/redes de teste isolados e removidos por `trap`.

## 9. Operações AWS e cobertura do emulador

- Esta fatia não adiciona novas operações AWS na aplicação.
- O contrato local permanece restrito a `sts:GetCallerIdentity` (`tests/contract/test_sts.py`).
- A resolução da limitação de SAN do certificado do AWS Emulator e os contratos S3 de upload/leitura pré-assinada permanecem para a Fase 7.

## 10. Estratégia de testes e rollback

- **Unitários (`tests/unit/`):** regras de domínio (parsing BRL para centavos, validação de filtros, cálculo de paginação, formatação BRL, resolução segura de `storage_key`), `CatalogService` com repositório fake (ativos/inativos, métricas de busca hit/empty), endpoints REST/HTML/HTMX com dependência injetada, e integridade SHA-256 do arquivo local `htmx-2.0.4.min.js`.
- **Integração (`tests/integration/`):** `alembic upgrade head` em PostgreSQL 17.12 limpo validando `0002_add_product_images`, constraints de `product_images` (`position >= 0`, `CASCADE`, unicidade), idempotência do seed expandido preservando dados extras, e consultas reais de `SqlAlchemyCatalogRepository` + endpoints HTTP contra PostgreSQL real (paginação, busca case-insensitive, categoria, faixa de preço, ordenação, detalhes e `404` para produto inativo).
- **Contrato (`tests/contract/`):** execução sem regressão dos contratos STS positivo e negativo no AWS Emulator.
- **E2E (`tests/e2e/`):** fluxos reais no Chromium via Playwright em rede interna (`--internal`, sem internet): carregamento da vitrine com imagens locais, busca e filtros via HTMX sem reload completo (validando `HX-Request` e atualização da URL), paginação preservando filtros, busca sem resultados com estado vazio e limpeza de filtros, navegação para página de detalhes, troca de imagem na galeria (quando aplicável), retorno `404` em produto inativo/inexistente, mais verificação de `/health/live`, `/health/ready`, `/api/v1/products`, `/metrics` e `/openapi.json`.
- **Rollback:** reverter a branch `feat/catalogo-publico`, reconstruir as imagens e executar `./scripts/catalog clean --yes`. Como a migration `0002_add_product_images` implementa `downgrade()` completo e não há estado AWS real afetado, o rollback local é determinístico.

## 11. Evidências de aceite local

Em 2026-12-28, todas as verificações canônicas foram executadas em containers na branch `feat/catalogo-publico`:

- `./scripts/catalog test all`: código zero nos quatro níveis:
  - `unit`: **111 testes aprovados** (incluindo regras de domínio BRL, `LocalStaticImageUrlResolver`, `CatalogService`, API REST, HTMX/HTML, erros 422/404/503, verificação de integridade SHA-256 de `htmx-2.0.4.min.js` e aplicação automática de migrations no `./scripts/catalog up`);
  - `integration`: **4 testes aprovados** contra PostgreSQL 17.12 limpo (`alembic upgrade head` até `0002_add_product_images`, constraints de `product_images` e `ON DELETE CASCADE`, seed idempotente com 4 categorias, 16 produtos e 16 imagens preservando dados extras, e consultas/endpoints reais);
  - `contract`: **2 contratos STS** (positivo e negativo) aprovados no AWS Emulator;
  - `e2e`: **2 testes aprovados** no Chromium em rede interna sem egress (`test_walking_skeleton_e2e.py` e `test_public_catalog_e2e.py` cobrindo HTMX offline sem reload, paginação, filtros combinados, validação `422`, busca sem resultados, detalhes, galeria multi-imagem, produto esgotado, placeholder sem imagem, `404` em produto inativo e métricas `catalog_product_searches_total`, com zero erros de console e zero falhas de rede);
- `./scripts/catalog lint`: Ruff, ShellCheck e Hadolint aprovados sem avisos;
- `./scripts/catalog typecheck`: Mypy estrito aprovado sem problemas em **35 arquivos**;
- `./scripts/catalog scan`: código zero — Bandit (0 achados Medium/High), `pip-audit` (sem vulnerabilidades conhecidas), Trivy nas cinco imagens e Checkov Terraform + Dockerfile sem novas exceções;
- `./scripts/catalog infra fmt` e `./scripts/catalog infra validate`: aprovados sem regressão nos três roots Terraform via mirror offline.

**Limites preservados:** nenhum recurso AWS real foi provisionado nesta fatia; imagens locais usam `LocalStaticImageUrlResolver` sobre assets estáticos e não exercitam URLs pré-assinadas do S3 (previstas para a Fase 7).
