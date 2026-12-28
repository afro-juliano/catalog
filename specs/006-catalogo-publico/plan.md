# Plano técnico 006 — Catálogo público

## 1. Estrutura modular planejada

Mantém o monolito modular sob `app/catalog/`, separando explicitamente domínio, persistência e interfaces HTTP (API REST e Web Jinja2/HTMX):

```text
app/catalog/
├── domain/
│   ├── __init__.py
│   ├── models.py          # DTOs, SortOrder, parsing BRL -> centavos, formatação BRL, ImageUrlResolver
│   └── service.py         # CatalogRepository (Protocol) e CatalogService + métrica de buscas
├── db/
│   ├── models.py          # Category, Product, ProductImage
│   ├── repository.py      # SqlAlchemyCatalogRepository (queries parametrizadas, sem N+1)
│   ├── seed.py            # Seed idempotente: 4 categorias, 15 ativos + 1 inativo + imagens locais
│   ├── session.py         # Database (mantém check_health/get_counts + cria repositório/sessões)
│   └── migrations/versions/
│       ├── 0001_initial_catalog_schema.py
│       └── 0002_add_product_images.py
├── api/
│   ├── health.py          # Preservado
│   ├── status.py          # Preservado
│   └── catalog.py         # Schemas Pydantic + GET /api/v1/categories, /products, /products/{slug}
├── web/
│   ├── routes.py          # GET / (completo e parcial HTMX) e GET /produtos/{slug} (+ 404 amigável)
│   ├── templates/
│   │   ├── base.html
│   │   ├── index.html
│   │   ├── _catalog_results.html
│   │   ├── product_detail.html
│   │   └── not_found.html
│   └── static/
│       ├── styles.css
│       ├── vendor/
│       │   └── htmx-2.0.4.min.js
│       └── images/products/
│           └── *.svg      # Ilustrações vetoriais leves dos produtos do seed (sem egress)
├── metrics.py             # Adiciona catalog_product_searches_total{outcome="hit"|"empty"}
└── main.py                # Registra catalog_api_router, CatalogService e dependências
```

## 2. Decisões técnicas principais

### 2.1 Separação de protocolos e injeção de dependência
- `create_app(..., settings=..., database=..., catalog_service=...)` continua aceitando injeção opcional para testes unitários sem banco.
- Quando `catalog_service` não for fornecido, `create_app` instancia `CatalogService(repository=SqlAlchemyCatalogRepository(active_database.session_factory), image_resolver=LocalStaticImageUrlResolver(), metrics=metrics)`.
- `DatabaseClient` continua enxuto e compatível com `FakeDatabase` existente ou estendido com `session_factory` apenas quando usado pelo repositório real.

### 2.2 Queries SQLAlchemy 2 sem N+1
- `list_categories()`: `SELECT categories.*, COUNT(products.id)` com `LEFT OUTER JOIN products ON products.category_id = categories.id AND products.active = true`, `GROUP BY categories.id`, `ORDER BY categories.name ASC, categories.id ASC`.
- `list_products(filter)`:
  - Base filtrada com `Product.active.is_(True)`.
  - `q`: escape de `\`, `%` e `_` e uso de `ILIKE` com `escape="\\"` sobre `Product.name`, `Product.description` e `Category.name` (via `JOIN Category`).
  - `category`: filtro por `func.lower(Category.slug) == filter.category.lower()`.
  - `min_price_cents` / `max_price_cents`: `Product.price_cents >= ...` / `<= ...`.
  - Contagem total com `SELECT COUNT(Product.id)` sobre os mesmos filtros.
  - Ordenação determinística (`name_asc`, `price_asc`, `price_desc`, `newest`) com `Product.id.asc()` como critério final.
  - Paginação `OFFSET (page - 1) * page_size LIMIT page_size` com `joinedload(Product.category)` e `selectinload(Product.images)` para evitar N+1.
- `get_product_by_slug(slug)`: filtra `Product.slug == slug` e `Product.active.is_(True)` com `joinedload(Product.category)` e `selectinload(Product.images)`.

### 2.3 HTMX offline e progressive enhancement
- O arquivo `htmx-2.0.4.min.js` será salvo em `app/catalog/web/static/vendor/htmx-2.0.4.min.js` com checksum SHA-256 verificado e travado em teste unitário (`tests/unit/test_public_catalog.py`), sem uso de Node.js, npm ou CDN.
- O formulário de filtros usa `method="get" action="/"` e atributos `hx-get="/" hx-target="#catalog-results" hx-swap="innerHTML" hx-push-url="true"`.
- Os links de paginação e chips/links de categoria também usam `href="/?..."` (funcionando sem JS) combinados com `hx-get`, `hx-target="#catalog-results"` e `hx-push-url="true"`.
- A rota `GET /` inspeciona `request.headers.get("HX-Request") == "true"` e `request.headers.get("HX-Boosted") != "true"` para escolher entre `_catalog_results.html` e `index.html`, sempre definindo `Vary: HX-Request`.
- Na página de detalhes (`product_detail.html`), a galeria de múltiplas imagens funciona com links/estado simples em HTML ou HTMX/CSS (sem necessidade de JS inline inseguro) — por exemplo, query param `?image=<id>` com `hx-get` na área da galeria, mantendo CSP-friendly e zero `<script>` inline!

### 2.4 Imagens estáticas locais e preparação para S3 (Fase 7)
- `LocalStaticImageUrlResolver` aceita somente `storage_key` no formato `static/<subpath>` sem `..`, `\\` ou caracteres inválidos, retornando `/<storage_key>`.
- Produtos do seed incluem 1 ou 2 imagens SVG estáticas (permitindo testar galeria multi-imagem no Playwright) e 1 produto sem imagem cadastrada (permitindo testar fallback/placeholder).
- Na Fase 7, bastará substituir ou compor o `ImageUrlResolver` com um resolver S3 pré-assinado para chaves não-estáticas.

## 3. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| Quebra dos testes da Spec 003 (`test_database.py` e `test_walking_skeleton_e2e.py`) devido à migration `0002` e expansão do seed | Atualizar asserções de revisão (`0002_add_product_images`) e contagens do seed mantendo todos os invariantes anteriores (`/health/*`, `/api/v1/status`, `/metrics`, `/openapi.json`, idempotência do seed). |
| Trivy/Bandit/Checkov sinalizarem artefato JS estático ou SVGs | Verificar com `./scripts/catalog scan` em container; manter SVGs limpos sem `<script>` nem event handlers e HTMX oficial em versão estável `2.0.4`. |
| HTMX tentar buscar recurso externo no Playwright em rede interna | Servir `htmx-2.0.4.min.js`, CSS e SVGs exclusivamente de `/static/`; validar nos testes E2E que não há erros de página nem falhas de rede no console do Chromium. |
| Divisão de responsabilidade entre API (centavos) e Web (reais) causar inconsistência | Centralizar `parse_brl_to_cents()` e `format_brl()` no domínio com `Decimal` e cobrir bordas (vírgula, ponto, centavos extras, negativo, texto inválido) em testes unitários. |
| Mypy estrito reprovar relacionamentos SQLAlchemy ou templates | Tipar todas as entidades de domínio, schemas Pydantic, repositórios e fixtures de teste e validar com `./scripts/catalog typecheck`. |

## 4. Rollback

Reverter a branch `feat/catalogo-publico` (ou executar `alembic downgrade 0001_initial_catalog_schema` em ambiente de desenvolvimento local) e rodar `./scripts/catalog clean --yes`. Nenhum recurso AWS real ou estado remoto é impactado.
