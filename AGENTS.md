# AGENTS.md

## Contexto

Este diretório é a raiz do projeto **Catálogo de produtos**. A fundação de containers, o walking skeleton local, a infraestrutura Terraform do laboratório/bootstrap (promovida para `main` via PR #3) e o catálogo público local (Spec 006) estão implementados e verificados em containers; a administração, os contratos S3 da aplicação, a observabilidade avançada e o ambiente AWS real seguem nas próximas fases.

Antes de qualquer tarefa, leia `docs/plano-mestre.md`. Ele registra as decisões aprovadas de produto, arquitetura, SDD, testes, containers, AWS Emulator, CI/CD, observabilidade, custos e teardown.

## Regras não negociáveis

1. Use Spec-Driven Development: especificação e critérios de aceite vêm antes da implementação.
2. Execute todo o toolchain e todos os testes em containers.
3. Não instale dependências do projeto no host, mesmo que pareça mais rápido.
4. Não use credenciais AWS reais em testes locais.
5. Use somente o AWS Emulator oficial; não introduza LocalStack.
6. Não trate o AWS Emulator como prova de funcionamento do ECS/Fargate ou de segurança IAM.
7. Mantenha o ambiente AWS descartável e destrutível.
8. Não adicione recursos AWS com custo fixo ou fora da arquitetura aprovada sem autorização explícita.
9. Não introduza Node.js ou uma SPA para o frontend.
10. Não faça commit, push, merge ou crie PR sem solicitação explícita do usuário.

## Fluxo Git e Pull Requests

- `main` é a branch estável e `development` é a branch de integração do trabalho aprovado pelo usuário.
- Novas fatias podem usar branches próprias derivadas de `development`, com PR para `development`; a promoção de um conjunto estável para `main` ocorre por PR de `development` para `main`.
- Todo PR deve descrever escopo, critérios de aceite, verificações executadas, limites da evidência e impactos relevantes em segurança, custo e teardown.
- Commit, push, abertura e merge de PR exigem autorização explícita do usuário em cada operação. A revisão e os checks do PR devem ser acompanhados antes de solicitar aprovação para merge.

## Decisões de arquitetura

- Python 3.12+, FastAPI e Uvicorn.
- Jinja2, HTMX e CSS, sem build Node.js.
- PostgreSQL, SQLAlchemy 2, Alembic e Psycopg 3.
- Pydantic para validação.
- Boto3 para integração AWS.
- `uv` para dependências, executado em container.
- Pytest, HTTPX e Playwright para testes.
- Ruff e Mypy para qualidade estática.
- Monolito modular servindo páginas e API REST.
- Terraform para toda a infraestrutura.
- GitHub Actions para CI/CD.
- ECS Fargate, ECR e S3 no ambiente real.
- OpenTelemetry, Prometheus, Grafana e CloudWatch para observabilidade.

## Fluxo SDD obrigatório

Para cada funcionalidade ou fatia técnica:

1. Criar ou atualizar a especificação em `specs/`.
2. Registrar objetivo, escopo, exclusões, regras e cenários de aceite.
3. Registrar impactos em API, dados, segurança, observabilidade, custo e teardown.
4. Para integrações AWS, listar operações utilizadas e cobertura do emulador.
5. Criar plano técnico e tarefas verificáveis.
6. Implementar em pequenos incrementos verticais.
7. Derivar testes dos critérios de aceite.
8. Executar as verificações em containers.
9. Atualizar a especificação antes de alterar um comportamento previamente acordado.

Use, conforme a complexidade:

```text
specs/NNN-nome-da-fatia/
├── spec.md
├── plan.md
└── tasks.md
```

Não inicie código de uma nova fatia sem localizar ou criar sua especificação.

## Responsabilidades dos diretórios

- `app/`: código da aplicação.
- `containers/app/`: imagem e arquivos de runtime da aplicação.
- `containers/aws-emulator/`: build isolado do AWS Emulator oficial.
- `tests/unit/`: regras de negócio sem serviços externos.
- `tests/integration/`: PostgreSQL, migrations e integrações locais.
- `tests/contract/`: contratos com AWS Emulator.
- `tests/e2e/`: fluxos da aplicação com Playwright.
- `infra/bootstrap/`: backend de estado, OIDC e fundação AWS.
- `infra/modules/`: módulos Terraform reutilizáveis.
- `infra/envs/local/`: configuração local/emulador.
- `infra/envs/aws/`: ambiente AWS descartável.
- `scripts/`: automação do projeto, executada em container quando houver toolchain.
- `.github/workflows/`: CI/CD e operações de deploy/destroy.
- `specs/`: especificações, planos e tarefas das fatias.
- `docs/`: documentação durável do projeto.

Remova um `.gitkeep` quando o diretório passar a conter arquivos reais.

## Containers e ambiente local

A stack de aplicação e testes deve precisar apenas de Docker Engine e Docker Compose. O sandbox opcional do agente usa Podman rootless e Dev Container CLI, com estado e cleanup separados da stack Docker.

- Não execute Python, `pip`, `uv`, Terraform, AWS CLI, Playwright ou scanners diretamente no host para tarefas do projeto.
- Não proponha instalação dessas ferramentas no host.
- Não monte `~/.aws` do host.
- Não monte sockets Docker ou Podman nos containers de teste ou no sandbox.
- Não use Testcontainers; gerencie dependências pelo Docker Compose.
- Não use containers privilegiados.
- Mantenha redes locais isoladas e sem egress quando possível.
- Publique portas somente em `127.0.0.1`.
- Remova containers, redes e volumes temporários ao final.
- Fixe versões de imagens e dependências para reprodutibilidade.
- Reutilize as mesmas definições de containers no GitHub Actions.

Os Dockerfiles, o Compose e os comandos canônicos da stack estão implementados e são a referência obrigatória para desenvolvimento e CI. O devcontainer do agente é executado separadamente com Podman.

## AWS Emulator

- Construa a imagem a partir do Dockerfile oficial, pois não há imagem pronta publicada pela AWS.
- Fixe a versão do pacote e verifique sua assinatura no build.
- Mantenha SigV4 habilitado e a telemetria desabilitada.
- Use volumes próprios para credenciais e certificados temporários.
- Configure o Boto3 por ambiente, sem condicionais de negócio específicas para emulador.
- Defina `AWS_DISABLE_HOST_PREFIX_INJECTION=true` somente no ambiente local do emulador.
- Remova credenciais AWS reais do ambiente dos testes.
- Antes dos testes, verifique se STS responde com a conta `000000000000`.
- Use estado limpo entre execuções.
- Consulte a cobertura das operações na versão fixada; não dependa apenas dos scores agregados.

O emulador não executa atualmente o workload dos containers ECS. Portanto, não o utilize para afirmar que health checks ECS, rede `awsvpc`, task roles, logs de containers ou substituição de tarefas funcionam na AWS.

Não use o emulador para validar políticas IAM, resource policies ou segurança da aplicação.

## AWS real e custos

O ambiente real é um laboratório, não produção.

Não adicione automaticamente:

- NAT Gateway;
- ALB ou NLB;
- RDS;
- EFS;
- Route 53 ou domínio;
- CloudFront;
- CodeDeploy blue/green;
- Prometheus ou Grafana gerenciados;
- backups ou snapshots automáticos.

Antes de qualquer operação real de provisionamento, alteração ou destruição:

1. Confirme a operação com o usuário.
2. Identifique conta, região e escopo.
3. Use o fluxo OIDC previsto, sem chaves AWS permanentes.
4. Verifique o plano e o impacto em custo.
5. Garanta que o caminho de teardown esteja disponível.

O teardown deve executar mesmo quando deploy ou testes falharem. Após a destruição, procure recursos remanescentes por tags e nos serviços utilizados.

Não afirme custo zero enquanto o ambiente estiver ativo. O requisito é zero custo recorrente após `destroy-all`, com revisão posterior do faturamento.

## Autenticação e HTTPS

A autenticação administrativa será baseada em OIDC, com Cognito previsto para AWS.

Antes de implementar essa fatia, valide por um spike o fluxo de callback com o endpoint temporário do laboratório. Se HTTPS ou recursos adicionais forem necessários, apresente o trade-off e obtenha aprovação. Não adicione ALB, domínio ou outro componente para contornar o problema sem autorização.

## Convenções de implementação

- Preserve o monolito modular e separe domínio, entrada HTTP, persistência e integrações.
- Use tipagem Python de forma consistente.
- Toda alteração de schema deve ter migration Alembic.
- Mantenha a API OpenAPI coerente com o comportamento implementado.
- Faça validação nas fronteiras e tratamento de erros consistente.
- Não registre segredos, tokens, senhas ou dados sensíveis em logs.
- Use logs estruturados e correlação por `request_id`.
- Não exponha buckets ou recursos publicamente sem necessidade específica e aprovada.
- Não adicione comentários ao código, salvo solicitação explícita.
- Siga os padrões existentes nos arquivos vizinhos quando o código for criado.

## Testes e verificação

- Todo critério de aceite deve ter verificação automatizada sempre que possível.
- Testes unitários não devem depender de PostgreSQL ou AWS Emulator.
- Testes de integração usam serviços gerenciados pelo Compose.
- Testes de contrato devem verificar também erros e respostas negativas.
- Testes de segurança IAM exigem AWS real e aprovação para execução.
- Não marque como validado na AWS um requisito testado apenas no emulador.
- Para infraestrutura, execute pelo menos formatação e validação em container.
- Ao concluir uma tarefa, execute lint, typecheck e testes relevantes definidos pelo projeto.

## Comandos canônicos

O sandbox do agente já está disponível e foi validado com Dev Container CLI `0.92.0` e Podman rootless `4.9.3`:

```sh
devcontainer up --docker-path podman --workspace-folder .
devcontainer exec --docker-path podman --workspace-folder . <comando>
```

A CLI injeta `keep-id` para o usuário não-root e `label=disable` no modo Podman. Em hosts com SELinux, revise essa última opção antes do uso. Remova o devcontainer pelo ID retornado por `up`, com `podman rm -f <container-id>`, quando o sandbox não for mais necessário.

O wrapper `./scripts/catalog` valida Docker Engine e Compose v2 e executa todo toolchain em containers. Comandos já implementados e verificados localmente:

```sh
./scripts/catalog setup
./scripts/catalog build
./scripts/catalog up
./scripts/catalog down
./scripts/catalog ps
./scripts/catalog logs [serviço]
./scripts/catalog migrate
./scripts/catalog seed
./scripts/catalog test unit
./scripts/catalog test integration
./scripts/catalog test contract
./scripts/catalog test e2e
./scripts/catalog test all
./scripts/catalog lint
./scripts/catalog typecheck
./scripts/catalog infra fmt
./scripts/catalog infra validate
./scripts/catalog infra test
./scripts/catalog aws-check
./scripts/catalog scan
./scripts/catalog clean --yes
```

`./scripts/catalog infra validate` valida `infra/envs/local`, `infra/envs/aws` e `infra/bootstrap` usando o filesystem mirror offline do provider AWS `6.22.0`. `./scripts/catalog infra test` executa os seis módulos de aplicação (`image_bucket`, `app_repository`, `app_log_group`, `network`, `ecs_iam` e `ecs_service`) contra o emulador, verificando apply de 28 recursos, plan sem drift (`No changes`), destroy e ausência de remanescentes em S3, ECR, CloudWatch Logs, EC2/VPC, IAM e ECS; cenários fora da matriz e endpoints externos são rejeitados. Os testes de integração cobrem banco limpo, migrations Alembic (`0001_initial_catalog_schema` e `0002_add_product_images`), seed idempotente, restrições de schema (incluindo `product_images` com `ON DELETE CASCADE`) e endpoints HTTP do catálogo contra PostgreSQL 17.12. Os testes E2E executam Playwright/Chromium em container na rede interna contra o alias `catalog-web:8000`, validando o catálogo público com HTMX offline (`htmx-2.0.4.min.js`) sem egress externo. Os contratos da aplicação continuam limitados a STS positivo e negativo; o ciclo Terraform não comprova objetos S3, push/pull ECR, ingestão de logs, autorização IAM/OIDC, rede real ou runtime Fargate.

O workflow `.github/workflows/local-validation.yml` reutiliza somente esses comandos nos jobs `unit`, `integration`, `contract`, `e2e`, `infra`, `quality` e `scan`, com permissão `contents: read`, sem OIDC ou credenciais AWS, projetos Compose separados e `clean --yes` com `if: always()`. Sua estrutura foi validada pelos testes unitários e os sete jobs passaram no run `50919015216` do PR #1, incluindo a primeira execução remota de `infra`.

Esses comandos são a referência obrigatória para desenvolvimento e CI e devem ser atualizados junto com qualquer mudança de comportamento.

## Definition of Done

Uma tarefa só está concluída quando:

- está rastreada a uma especificação;
- os critérios de aceite foram atendidos;
- os testes relevantes foram adicionados ou atualizados;
- lint, typecheck e testes passaram em containers;
- segurança, observabilidade, custo e teardown foram considerados;
- a documentação afetada foi atualizada;
- nenhum recurso AWS real foi deixado ativo sem ciência explícita do usuário;
- nenhum commit foi criado sem solicitação.

## Próxima tarefa planejada

A Spec 005 (`infra/modules/*` e `infra/bootstrap`) foi promovida para `main` via PR #3, e o **Catálogo público (Fase 6 / Spec 006)** foi implementado e validado localmente em containers na branch `feat/catalogo-publico`. Próximo passo após commit, push e PR para `development`: continuar evoluindo o produto localmente (Fase 7 — Administração, iniciando pelo spike OIDC/callback/HTTPS e resolução do SAN do AWS Emulator para contratos S3) ou executar a **Fase 5 (Walking skeleton AWS)** quando o usuário decidir provisionar o laboratório efêmero na AWS real.
