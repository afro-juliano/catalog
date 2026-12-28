# Catálogo de produtos

Plataforma de catálogo de produtos desenvolvida como um monolito modular em Python, com páginas server-rendered, API REST, PostgreSQL e integração com serviços AWS. O projeto inclui desde o ambiente de desenvolvimento e os testes até infraestrutura como código, observabilidade e operações de deploy e teardown.

> **Status atual:** a fundação de containers, o walking skeleton local e a infraestrutura Terraform inicial local estão implementados e verificados. As funcionalidades do catálogo público e da administração ainda não foram desenvolvidas. Nenhum ambiente AWS real foi provisionado.

## Visão do produto

Quando concluído, o catálogo oferecerá:

- listagem pública de produtos com paginação;
- busca por termo e filtros por categoria e faixa de preço;
- página de detalhes com descrição, preço, estoque e imagens;
- API REST documentada com OpenAPI;
- administração de produtos, categorias, preços, estoque e imagens;
- autenticação administrativa com OIDC e Amazon Cognito;
- armazenamento privado de imagens no S3 com URLs pré-assinadas;
- health checks, logs estruturados, métricas, traces e dashboards.

O ambiente AWS será um laboratório descartável, não uma arquitetura de produção. Seu ciclo de vida prevê provisionamento, validação e destruição completa, sem deixar recursos com custo recorrente.

## Arquitetura

| Camada | Tecnologias e decisões |
|---|---|
| Aplicação | Python 3.12, FastAPI e Uvicorn |
| Interface | Jinja2, HTMX e CSS, sem SPA ou build Node.js |
| Dados | PostgreSQL 17, SQLAlchemy 2, Alembic e Psycopg 3 |
| Validação | Pydantic |
| Integração AWS | Boto3, configurado por ambiente |
| Dependências Python | `uv`, com lock versionado e execução em container |
| Testes | Pytest, HTTPX e Playwright Python |
| Qualidade | Ruff, Mypy, ShellCheck e Hadolint |
| Segurança | Bandit, pip-audit, Trivy e Checkov |
| Infraestrutura | Terraform e GitHub Actions |
| AWS prevista | ECS Fargate, ECR, S3, Cognito e CloudWatch |
| Observabilidade | OpenTelemetry, Prometheus, Grafana e CloudWatch |

Todas as imagens externas usam versão e digest fixados. O AWS Emulator oficial é construído pelo projeto com versão fixada, assinatura GPG verificada, SigV4 habilitado e telemetria desabilitada. LocalStack e Testcontainers não fazem parte da arquitetura.

## Estado da implementação

### Disponível

- devcontainer isolado com Podman rootless;
- walking skeleton FastAPI com páginas, health checks, PostgreSQL, migrations e seed idempotente;
- imagens multi-stage da aplicação e imagem assinada do AWS Emulator;
- Docker Compose com perfis para desenvolvimento, testes, AWS local, observabilidade e infraestrutura;
- wrapper `./scripts/catalog` para centralizar os comandos;
- testes unitários, integração com PostgreSQL, contratos STS positivo/negativo e E2E com Playwright;
- módulos Terraform `image_bucket`, `app_repository` e `app_log_group`, compostos nos ambientes `local` e `aws`;
- `infra test` com apply, plan sem drift, destroy e verificação de remanescentes no AWS Emulator;
- lint, typecheck e validação estática do Terraform;
- scans de dependências, código, Dockerfiles, Terraform e filesystems das imagens;
- workflow do GitHub Actions com jobs de testes, qualidade, infraestrutura e scan, sem credenciais AWS ou OIDC;
- limpeza de containers, redes, volumes e imagens do projeto.

### Ainda pendente

- páginas e API completas do catálogo público e da administração;
- contratos S3, ECR e CloudWatch Logs pela aplicação, incluindo objetos, imagens e eventos de logs;
- módulos IAM, rede, ECS, Cognito, métricas, alarmes, backend remoto e bootstrap;
- autenticação OIDC/Cognito e o spike prévio de callback/HTTPS;
- deploy, smoke tests e teardown na AWS real.

### Verificação do CI

As causas das falhas remotas anteriores de `contract` e `scan` foram corrigidas na T028. No run `50919015216` do PR #1, os sete jobs (`unit`, `integration`, `contract`, `e2e`, `infra`, `quality` e `scan`) passaram, incluindo a primeira execução remota de `infra`. O PR foi mergeado na `main`, e a proteção da branch exige PR, checks verdes, branch atualizada e conversas resolvidas.

## Requisitos

Para a stack de desenvolvimento e testes:

- Docker Engine;
- Docker Compose v2;
- shell compatível com POSIX.

Não é necessário instalar Python, `uv`, Terraform, AWS CLI, PostgreSQL, browsers ou scanners no host. As dependências do projeto não devem ser instaladas fora dos containers.

O sandbox opcional do agente usa separadamente:

- Podman rootless;
- Dev Container CLI.

## Primeiros passos

```sh
git clone git@github.com:afro-juliano/catalog.git
cd catalog
./scripts/catalog setup
```

O `setup` baixa as imagens externas fixadas e constrói as imagens locais. O primeiro uso pode baixar um volume considerável de dados e exigir espaço em disco.

Para subir o walking skeleton e suas dependências:

```sh
./scripts/catalog up
./scripts/catalog ps
```

O `up` aplica as migrations e aguarda os health checks. Para executar somente o PostgreSQL, use `./scripts/catalog up postgres`.

Para encerrar o ambiente preservando os volumes nomeados:

```sh
./scripts/catalog down
```

## Comandos disponíveis

| Comando | Finalidade |
|---|---|
| `./scripts/catalog setup` | Prepara as imagens e os caches do projeto. |
| `./scripts/catalog build` | Constrói as imagens locais da aplicação, emulador e ferramentas. |
| `./scripts/catalog up` | Inicia o walking skeleton e suas dependências. |
| `./scripts/catalog up postgres` | Inicia somente o PostgreSQL do ambiente local. |
| `./scripts/catalog down` | Encerra o ambiente preservando volumes nomeados. |
| `./scripts/catalog ps` | Mostra o estado dos serviços. |
| `./scripts/catalog logs [serviço]` | Exibe os logs de um serviço. |
| `./scripts/catalog migrate` | Aplica as migrations Alembic. |
| `./scripts/catalog seed` | Executa o seed idempotente. |
| `./scripts/catalog aws-check` | Valida HTTPS, SigV4 e STS no emulador. |
| `./scripts/catalog test unit` | Executa testes unitários sem serviços externos. |
| `./scripts/catalog test integration` | Executa integração com um PostgreSQL novo e isolado. |
| `./scripts/catalog test contract` | Executa os contratos STS atualmente suportados no AWS Emulator. |
| `./scripts/catalog test e2e` | Executa o fluxo do walking skeleton com Playwright/Chromium. |
| `./scripts/catalog test all` | Executa unit, integration, contract e e2e em sequência. |
| `./scripts/catalog lint` | Executa Ruff, ShellCheck e Hadolint. |
| `./scripts/catalog typecheck` | Executa Mypy em modo estrito. |
| `./scripts/catalog infra fmt` | Confere a formatação do Terraform. |
| `./scripts/catalog infra validate` | Valida os ambientes Terraform usando o mirror local do provider. |
| `./scripts/catalog infra test` | Aplica, verifica drift, destrói e confere ausência dos três módulos no emulador. |
| `./scripts/catalog scan` | Executa todos os scans de segurança disponíveis. |
| `./scripts/catalog clean` | Remove recursos locais do projeto após confirmação. |
| `./scripts/catalog clean --yes` | Executa a limpeza sem interação, para automação. |

## Testes e qualidade

Uma verificação local típica é:

```sh
./scripts/catalog test unit
./scripts/catalog test integration
./scripts/catalog test contract
./scripts/catalog test e2e
./scripts/catalog lint
./scripts/catalog typecheck
./scripts/catalog infra fmt
./scripts/catalog infra validate
./scripts/catalog infra test
./scripts/catalog scan
```

Cada execução de teste utiliza projeto Compose, rede e estado isolados, com limpeza ao final, inclusive em caso de falha. As redes de teste permanecem sem acesso externo depois da preparação das imagens e das bases de vulnerabilidades necessárias.

O escopo atual dos testes é deliberadamente limitado:

- integração cobre PostgreSQL, migrations, seed, restrições de schema e endpoints HTTP do walking skeleton;
- contratos da aplicação cobrem somente `sts:GetCallerIdentity` e rejeição de credenciais inválidas;
- infraestrutura cobre o ciclo de bucket, repositório ECR e grupo de logs, sem objetos, imagens de container ou eventos de logs;
- nenhum teste local comprova comportamento de ECS/Fargate, segurança IAM ou serviços AWS reais.

## Isolamento e segurança

- Nenhuma credencial AWS real é necessária ou propagada para os testes locais.
- O diretório `~/.aws` e sockets Docker/Podman não são montados nos containers de teste.
- Containers não usam modo privilegiado e têm capabilities removidas por padrão.
- Portas locais são publicadas somente em `127.0.0.1` quando necessário.
- Credenciais e certificados do emulador são temporários e mantidos em volumes próprios.
- O preflight exige que STS responda com a conta local `000000000000`.
- Vulnerabilidades e achados bloqueantes fazem o scan falhar conforme a política versionada.

O AWS Emulator não executa workloads ECS/Fargate e não comprova rede `awsvpc`, task roles, logs de containers, health checks reais ou políticas IAM. Esses comportamentos exigem validação separada na AWS real.

## Estrutura do repositório

```text
.
├── app/                    # Walking skeleton FastAPI e código da aplicação
├── containers/             # Dockerfiles, versões e digests das imagens
├── docs/                   # Documentação durável e plano mestre
├── infra/                  # Módulos e ambientes Terraform; bootstrap pendente
├── scripts/                # Interface canônica e automação operacional
├── specs/                  # Especificações, planos e tarefas por fatia
├── tests/
│   ├── unit/               # Regras e estrutura sem serviços externos
│   ├── integration/        # PostgreSQL, migrations, seed e HTTP
│   ├── contract/           # Contratos STS com o AWS Emulator
│   └── e2e/                # Walking skeleton com Playwright
├── compose.yaml            # Serviços e perfis locais
├── compose.test.yaml       # Isolamento das execuções de teste
└── .github/workflows/      # Validação local no GitHub Actions
```

## Desenvolvimento orientado por especificações

O projeto usa Spec-Driven Development. Cada fatia registra objetivo, escopo, exclusões, critérios de aceite, impactos e tarefas verificáveis antes da implementação.

Documentos principais:

- [Plano mestre](docs/plano-mestre.md): visão de produto, arquitetura, fases, custos e teardown;
- [Base de containers](specs/001-base-containers/spec.md): ambiente local, interface operacional e critérios de aceite;
- [Tarefas da fundação](specs/001-base-containers/tasks.md): progresso, evidências e pendências;
- [AWS Emulator](specs/002-aws-emulator/spec.md): operações previstas, cobertura e limites da emulação;
- [Infraestrutura inicial local](specs/004-infra-local-inicial/spec.md): módulos iniciais, matriz e evidências do ciclo Terraform;
- [Módulos de infraestrutura do laboratório e bootstrap](specs/005-infra-modulos-laboratorio/spec.md): rede, IAM ECS, serviço Fargate (`app` + sidecar PostgreSQL), bootstrap S3/OIDC/Budgets e evidências locais;
- [Guia de contribuição para agentes](AGENTS.md): regras de arquitetura, isolamento e verificação.

A Fase 4 inicial foi mergeada na `main` pelo PR #1, e os módulos pendentes de infraestrutura e `infra/bootstrap` foram implementados e verificados localmente na spec 005 (`feat/infra-modulos-fase5`). O próximo marco é a **Fase 5 (Walking skeleton AWS)** após revisão e PR desta fatia para `development`.

## AWS real, custos e teardown

Nenhuma operação na AWS real faz parte dos comandos locais atuais. Provisionamentos futuros exigirão confirmação explícita, autenticação GitHub OIDC, identificação de conta e região, revisão do plano e do custo, além de um caminho de teardown disponível.

O teardown deverá ocorrer mesmo quando deploy ou testes falharem, seguido de busca por recursos remanescentes. O objetivo financeiro é **zero custo recorrente após a destruição**, não custo zero enquanto o laboratório estiver ativo.
