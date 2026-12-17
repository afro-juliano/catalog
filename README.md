# Catálogo de produtos

Plataforma de catálogo de produtos desenvolvida como um monolito modular em Python, com páginas server-rendered, API REST, PostgreSQL e integração com serviços AWS. O projeto inclui desde o ambiente de desenvolvimento e os testes até infraestrutura como código, observabilidade e operações de deploy e teardown.

> **Status atual:** a fundação de containers, automação, testes e validações está implementada. A aplicação e suas funcionalidades de catálogo ainda não foram desenvolvidas. Nenhum ambiente AWS real foi provisionado.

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
- imagens multi-stage da aplicação e imagem assinada do AWS Emulator;
- Docker Compose com perfis para desenvolvimento, testes, AWS local, observabilidade e infraestrutura;
- wrapper `./scripts/catalog` para centralizar os comandos;
- testes unitários, integração com PostgreSQL e contratos STS positivo e negativo;
- lint, typecheck e validação estática do Terraform;
- scans de dependências, código, Dockerfiles, Terraform e filesystems das imagens;
- workflow inicial do GitHub Actions, sem credenciais AWS ou OIDC;
- limpeza de containers, redes, volumes e imagens do projeto.

### Ainda pendente

- walking skeleton e código da aplicação;
- páginas, API de produtos e administração;
- migrations e seeds de domínio;
- testes end-to-end e comando `test all`;
- módulos Terraform e testes apply/destroy no emulador;
- autenticação OIDC/Cognito e o spike prévio de callback/HTTPS;
- deploy, smoke tests e teardown na AWS real.

### Pendência conhecida do CI

No run `50093748818`, os jobs `unit`, `integration` e `quality` passaram, enquanto `contract` e `scan` falharam. Ambos os comandos passaram ao serem executados novamente localmente. A causa remota ainda depende da análise dos logs detalhados e está registrada como **T028** em [`specs/001-base-containers/tasks.md`](specs/001-base-containers/tasks.md).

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

No momento, somente a fundação pode ser iniciada. Por exemplo, para subir o PostgreSQL:

```sh
./scripts/catalog up postgres
./scripts/catalog ps
./scripts/catalog logs postgres
```

Para encerrar o ambiente preservando os volumes nomeados:

```sh
./scripts/catalog down
```

O comando `./scripts/catalog up` sem argumentos ainda não representa um ambiente completo funcional, pois a aplicação não foi implementada.

## Comandos disponíveis

| Comando | Finalidade |
|---|---|
| `./scripts/catalog setup` | Prepara as imagens e os caches do projeto. |
| `./scripts/catalog build` | Constrói as imagens locais da aplicação, emulador e ferramentas. |
| `./scripts/catalog up postgres` | Inicia o PostgreSQL do ambiente local. |
| `./scripts/catalog down` | Encerra o ambiente preservando volumes nomeados. |
| `./scripts/catalog ps` | Mostra o estado dos serviços. |
| `./scripts/catalog logs postgres` | Exibe os logs do PostgreSQL. |
| `./scripts/catalog aws-check` | Valida HTTPS, SigV4 e STS no emulador. |
| `./scripts/catalog test unit` | Executa testes unitários sem serviços externos. |
| `./scripts/catalog test integration` | Executa integração com um PostgreSQL novo e isolado. |
| `./scripts/catalog test contract` | Executa os contratos atualmente suportados no AWS Emulator. |
| `./scripts/catalog lint` | Executa Ruff, ShellCheck e Hadolint. |
| `./scripts/catalog typecheck` | Executa Mypy em modo estrito. |
| `./scripts/catalog infra fmt` | Confere a formatação do Terraform. |
| `./scripts/catalog infra validate` | Valida estaticamente os ambientes Terraform existentes. |
| `./scripts/catalog scan` | Executa todos os scans de segurança disponíveis. |
| `./scripts/catalog clean` | Remove recursos locais do projeto após confirmação. |
| `./scripts/catalog clean --yes` | Executa a limpeza sem interação, para automação. |

`test e2e`, `test all`, `migrate`, `seed` e `infra test` permanecem indisponíveis até as respectivas fatias serem implementadas.

## Testes e qualidade

Uma verificação local típica da fundação é:

```sh
./scripts/catalog test unit
./scripts/catalog test integration
./scripts/catalog test contract
./scripts/catalog lint
./scripts/catalog typecheck
./scripts/catalog infra fmt
./scripts/catalog infra validate
./scripts/catalog scan
```

Cada execução de teste utiliza projeto Compose, rede e estado isolados, com limpeza ao final, inclusive em caso de falha. As redes de teste permanecem sem acesso externo depois da preparação das imagens e das bases de vulnerabilidades necessárias.

O escopo atual dos testes é deliberadamente limitado:

- integração cobre a fundação do PostgreSQL, ainda sem migrations de domínio;
- contratos cobrem somente `sts:GetCallerIdentity` e rejeição de credenciais inválidas;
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
├── app/                    # Código da aplicação; ainda aguarda o walking skeleton
├── containers/             # Dockerfiles, versões e digests das imagens
├── docs/                   # Documentação durável e plano mestre
├── infra/                  # Bootstrap, módulos e ambientes Terraform
├── scripts/                # Interface canônica e automação operacional
├── specs/                  # Especificações, planos e tarefas por fatia
├── tests/
│   ├── unit/               # Regras e estrutura sem serviços externos
│   ├── integration/        # PostgreSQL e futuras migrations
│   ├── contract/           # Contratos com o AWS Emulator
│   └── e2e/                # Futuros fluxos com Playwright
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
- [Guia de contribuição para agentes](AGENTS.md): regras de arquitetura, isolamento e verificação.

A próxima ação é diagnosticar as falhas remotas de `contract` e `scan` na T028. Em seguida, o roadmap prevê a especificação e implementação do walking skeleton local.

## AWS real, custos e teardown

Nenhuma operação na AWS real faz parte dos comandos locais atuais. Provisionamentos futuros exigirão confirmação explícita, autenticação GitHub OIDC, identificação de conta e região, revisão do plano e do custo, além de um caminho de teardown disponível.

O teardown deverá ocorrer mesmo quando deploy ou testes falharem, seguido de busca por recursos remanescentes. O objetivo financeiro é **zero custo recorrente após a destruição**, não custo zero enquanto o laboratório estiver ativo.
