# Plano técnico 003 — Walking skeleton local

## 1. Arquitetura da aplicação

A aplicação segue um monolito modular sob `app/catalog/`, importável tanto no container `development` quanto no `runtime` por meio de `PYTHONPATH=/app/app`:

```text
app/catalog/
├── __init__.py
├── config.py
├── logging.py
├── metrics.py
├── main.py
├── api/
│   ├── __init__.py
│   ├── health.py
│   └── status.py
├── db/
│   ├── __init__.py
│   ├── base.py
│   ├── models.py
│   ├── session.py
│   ├── seed.py
│   └── migrations/
│       ├── env.py
│       ├── script.py.mako
│       └── versions/
│           └── 0001_initial_catalog_schema.py
└── web/
    ├── __init__.py
    ├── routes.py
    ├── templates/
    │   ├── base.html
    │   └── index.html
    └── static/
        └── styles.css
```

## 2. Persistência, migrations e seed

- `alembic.ini` na raiz aponta para `app/catalog/db/migrations` e não contém credenciais.
- `app/catalog/db/migrations/env.py` lê `DATABASE_URL` via `get_settings()`, usa `Base.metadata` e executa migrations online/offline.
- `0001_initial_catalog_schema.py` cria `categories` e `products` com chaves únicas em `slug`, FK `products.category_id -> categories.id` e check constraints de `price_cents >= 0` e `stock_quantity >= 0`.
- `app/catalog/db/seed.py` implementa `seed_initial_data(session)` usando inserção idempotente verificada por `slug`, retornando resumo do que foi inserido e preservando registros existentes.

## 3. Observabilidade mínima

- `app/catalog/logging.py` configura formatter JSON gravando em `stdout`, enriquecido com `request_id` de `ContextVar`, sem registrar valores de headers sensíveis ou credenciais.
- `app/catalog/metrics.py` mantém registro em memória thread-safe de contadores e somas de latência por método, rota normalizada e classe/código de status, serializando em formato Prometheus `0.0.4`.
- `app/catalog/main.py` adiciona middleware HTTP único para correlacionar `X-Request-ID`, registrar log de acesso em JSON e atualizar as métricas RED.

## 4. Containers e comandos canônicos

- `containers/app/Dockerfile`:
  - Adiciona `PYTHONPATH=/app/app` em `development` e `runtime`.
  - No estágio `runtime`, copia `alembic.ini` e `app/` com ownership `10001:10001`.
- `compose.yaml` e `compose.test.yaml`:
  - `compose.yaml` mantém `app` com `uvicorn catalog.main:app --reload` no `dev`, healthcheck em `/health/live`, alias de rede `catalog-web` (para evitar upgrade HSTS do TLD `.app` no Chromium) e `playwright` apontando `CATALOG_BASE_URL=http://catalog-web:8000` na rede interna de testes.
  - `compose.test.yaml` configura `app` no perfil `test` executando `uvicorn` sem `--reload`, dependendo de `postgres` saudável, sem depender do `aws-emulator` para os testes E2E que ainda não usam AWS.
- `scripts/lib/data.sh` (novo módulo POSIX):
  - `catalog_migrate`: garante `postgres` saudável no ambiente local e executa `alembic upgrade head` no container `app`.
  - `catalog_seed`: garante `postgres` saudável no ambiente local e executa `python -m catalog.db.seed` no container `app`.
- `scripts/lib/test.sh`:
  - `catalog_test_integration`: sobe `postgres`, executa `alembic upgrade head` e roda `tests/integration`.
  - `catalog_test_e2e`: constrói `app` e `playwright`, sobe `postgres`, executa `alembic upgrade head` e `python -m catalog.db.seed`, sobe `app` aguardando healthcheck e executa `tests/e2e` no container `playwright` com `CATALOG_BASE_URL=http://app:8000`.
  - `catalog_test_all`: executa `unit`, `integration`, `contract` e `e2e` em subshells/invocações isoladas, interrompendo na primeira falha e retornando o código original.
- `.github/workflows/local-validation.yml`:
  - Adiciona o job `e2e` reutilizando `./scripts/catalog test e2e` e `./scripts/catalog clean --yes`, mantendo `contents: read` e sem credenciais AWS.

## 5. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| `app` em `compose.test.yaml` falhar em E2E por aguardar `aws-emulator` sem necessidade | Remover dependência do emulador em `app` apenas no `compose.test.yaml` (ou manter `depends_on` explícito em `postgres`), preservando `dev` intacto. |
| Bind mount `python-venv` ocultar arquivos ou divergir do `PYTHONPATH` | Definir `PYTHONPATH=/app/app` no Dockerfile e validar tanto em `development` quanto em `runtime`. |
| Playwright em rede interna tentar baixar browser ou fontes externas | Usar apenas CSS local estático sem CDN e imagem `catalog-playwright:development` já validada com `--network none`. |
| Mypy/Ruff/Bandit reprovarem módulos novos | Incluir `app` no `[tool.mypy]` e executar `lint`, `typecheck` e `scan` em containers. |

## 6. Rollback

Reverter os commits/arquivos desta fatia, restaurar `.gitkeep` se necessário e executar `./scripts/catalog clean --yes`.
