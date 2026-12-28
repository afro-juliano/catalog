# Plano mestre — Catálogo de produtos

- **Data de consolidação:** 2026-12-07
- **Status:** fundação de containers, módulos de infraestrutura do laboratório + `infra/bootstrap` (na `main` via PR #3) e **Fase 6 — Catálogo público** (`specs/006-catalogo-publico/`) implementados e verificados localmente em containers; Fase 7 (Administração), Fase 8 (Observabilidade avançada) e Fase 5 (AWS real) pendentes
- **Raiz do futuro repositório:** `catalog/`
- **Metodologia:** Spec-Driven Development (SDD) de ponta a ponta

## 1. Objetivo

Construir uma plataforma completa, versionada e replicável de catálogo de produtos, abrangendo aplicação, testes, infraestrutura, CI/CD, observabilidade e operações de provisionamento e destruição.

O ambiente AWS é um laboratório descartável: deve ser possível provisionar, validar e destruir tudo, sem deixar recursos com custo recorrente. Depois da conclusão do catálogo, a experiência será reutilizada em um projeto posterior de status page de serviços.

## 2. Princípios e invariantes

1. Especificar antes de implementar.
2. Manter produto, infraestrutura, testes e automação no mesmo repositório.
3. Executar todo o toolchain e todos os testes em containers.
4. Exigir no host apenas Docker Engine, Docker Compose e o código-fonte.
5. Usar as mesmas imagens e definições de execução localmente e no CI.
6. Não utilizar credenciais AWS reais nos testes locais.
7. Não instalar Python, `uv`, Terraform, AWS CLI, AWS Emulator, PostgreSQL, Prometheus, Grafana ou browsers de teste no host.
8. Minimizar o tempo e o custo dos recursos AWS reais.
9. Garantir que nenhum recurso com custo recorrente permaneça após `destroy-all`.
10. Tratar dados do laboratório como descartáveis e recriáveis por migrations e seeds.
11. Não expandir escopo, arquitetura ou custo sem atualizar a especificação e obter aprovação.

## 3. Escopo funcional

### 3.1 Catálogo público

- Listagem de produtos com paginação.
- Busca por termo.
- Filtros por categoria e faixa de preço.
- Página de detalhes do produto.
- Exibição de nome, descrição, categoria, preço, estoque e imagens.
- API REST documentada com OpenAPI.
- Endpoints de health check para aplicação e dependências.

### 3.2 Administração

- Autenticação administrativa baseada em OIDC.
- Integração prevista com Amazon Cognito na AWS.
- CRUD de produtos.
- CRUD de categorias.
- Gestão de preço e estoque.
- Upload e associação de imagens.
- Validação de entradas e tratamento consistente de erros.
- Dados iniciais recriáveis por seed.

### 3.3 Fora do escopo inicial

- Carrinho, checkout, pedidos e pagamentos.
- Alta disponibilidade e recuperação de desastres.
- Persistência duradoura do banco no laboratório.
- Backups e snapshots automáticos.
- Multi-região.
- Domínio próprio, ALB e HTTPS gerenciado no perfil gratuito/descartável.
- Arquitetura de microserviços.
- Status page, que será um projeto posterior.

## 4. Stack de desenvolvimento

| Camada | Decisão |
|---|---|
| Linguagem | Python 3.12+ |
| Web e API | FastAPI + Uvicorn |
| Interface | Jinja2 + HTMX + CSS, sem SPA e sem build Node.js |
| Validação | Pydantic |
| Banco | PostgreSQL |
| ORM | SQLAlchemy 2 |
| Migrações | Alembic |
| Driver PostgreSQL | Psycopg 3 |
| Integração AWS | Boto3 |
| Gerenciamento de dependências | `uv`, dentro de container |
| Testes | Pytest e HTTPX |
| Testes end-to-end | Playwright em container |
| Qualidade | Ruff e Mypy |
| Segurança de dependências | `pip-audit` e Bandit |
| Empacotamento | Docker multi-stage e usuário não-root |
| Infraestrutura | Terraform |
| CI/CD | GitHub Actions |
| Orquestração na AWS | ECS Fargate |
| Imagens de aplicação | Amazon ECR |
| Armazenamento de imagens | Amazon S3 com URLs pré-assinadas |
| Observabilidade | OpenTelemetry, Prometheus, Grafana e CloudWatch |

A aplicação será um monolito modular que serve páginas HTML e API REST no mesmo deploy. As versões exatas das dependências e imagens serão fixadas durante a implementação.

## 5. Estratégia de execução isolada em containers

### 5.1 Requisito do host

Uma máquina limpa contendo somente Docker Engine e Docker Compose deve conseguir clonar o repositório e executar o ambiente completo. Nenhuma dependência do projeto será instalada diretamente no host.

### 5.2 Perfis previstos no Docker Compose

- `dev`: aplicação e dependências para desenvolvimento.
- `test`: testes unitários, integração, contrato e aceite.
- `aws-local`: AWS Emulator e ferramentas AWS.
- `observability`: Prometheus e Grafana.
- `infra-local`: validações Terraform contra o emulador.

Os nomes e limites exatos dos perfis poderão ser ajustados na especificação de fundação, desde que o isolamento seja preservado.

### 5.3 Containers de ferramentas

- Aplicação e ambiente Python.
- AWS Emulator.
- AWS CLI.
- Terraform.
- PostgreSQL.
- Prometheus e Grafana.
- Playwright com browsers.
- Scanners de imagens, código e infraestrutura.

### 5.4 Regras de isolamento

- Rede Docker dedicada por execução.
- Rede interna, sem saída para internet, para testes locais sempre que possível.
- Nenhuma montagem de `~/.aws` do host.
- Nenhuma credencial AWS real nos containers locais.
- Credenciais e certificados temporários do emulador em volumes Docker próprios.
- Telemetria do AWS Emulator desabilitada.
- Portas publicadas somente em `127.0.0.1` quando necessário.
- Containers sem privilégios.
- Nenhuma montagem de `/var/run/docker.sock` nos containers de teste.
- Volumes e redes temporários removidos ao final da execução.

Testcontainers não será utilizado. O PostgreSQL e os demais serviços serão gerenciados pelo Docker Compose, evitando acesso dos testes ao daemon Docker do host.

## 6. AWS Emulator oficial

### 6.1 Decisão

Utilizar o AWS Emulator oficial, mantido em `aws/aws-emulator`. LocalStack não faz parte da arquitetura.

O emulador:

- Não exige conta AWS.
- Não possui cobrança adicional.
- Atende às APIs em endpoint HTTPS local.
- Mantém os recursos em memória.
- Elimina o estado ao ser encerrado.
- Funciona com AWS CLI e SDKs por configuração de endpoint.

### 6.2 Execução em container

A AWS não publica uma imagem pronta. O projeto construirá sua própria imagem a partir do Dockerfile oficial, com:

- Pacote do emulador em versão fixada.
- Verificação da assinatura do pacote durante o build.
- Compatibilidade com a arquitetura do ambiente de execução.
- Endpoint publicado somente localmente quando necessário.
- Autenticação SigV4 habilitada.
- Credenciais e CA temporários isolados em volumes.

### 6.3 Integração com a aplicação

O Boto3 será direcionado ao emulador por variáveis de ambiente. Não haverá ramificações de regra de negócio do tipo `if emulator`.

A configuração local deverá:

- Definir `AWS_ENDPOINT_URL` para o endpoint do emulador.
- Configurar CA e credenciais temporários.
- Definir `AWS_EC2_METADATA_DISABLED=true`.
- Definir `AWS_DISABLE_HOST_PREFIX_INJECTION=true` somente no ambiente do emulador.
- Remover credenciais AWS reais do ambiente.
- Confirmar que STS retorna a conta `000000000000` antes dos testes.

### 6.4 Cobertura e limites

Cada integração terá uma matriz das operações AWS utilizadas e da cobertura delas na versão fixada do emulador. A análise poderá usar a skill oficial `aws-emulator`, o manifesto da suíte de fidelidade e os scores da release.

Scores agregados não serão aceitos como prova de compatibilidade do fluxo completo.

Limites conhecidos:

- O suporte a Terraform e outras ferramentas de IaC varia por serviço.
- O ECS emula operações de control plane, mas atualmente não executa o workload dos containers.
- Não é possível validar aplicação iniciada pelo Fargate, rede `awsvpc`, task role no processo, logs do container ou substituição real de tarefas.
- O emulador não deve ser usado para validar segurança IAM ou resource policies.
- Não será usado para testes de carga ou execução prolongada.

## 7. Arquitetura AWS do laboratório

A topologia AWS é intencionalmente descartável e não representa uma arquitetura de produção.

### 7.1 Recursos principais

- Um cluster ECS.
- Um serviço ECS com uma tarefa Fargate.
- Containers de aplicação, PostgreSQL, Prometheus e Grafana na topologia de laboratório.
- Repositório ECR para a imagem da aplicação.
- Bucket S3 privado para imagens dos produtos.
- URLs pré-assinadas para upload e leitura das imagens.
- Subnet pública e IP público temporário para a tarefa.
- Security group restrito ao IP do operador para acesso administrativo.
- CloudWatch Logs com retenção mínima, inicialmente planejada como um dia.
- IAM roles com escopo mínimo necessário, validadas na AWS real.
- Cognito para autenticação administrativa, após validação do fluxo OIDC e callback.

### 7.2 Recursos excluídos do perfil laboratório

- NAT Gateway.
- Application/Network Load Balancer.
- RDS.
- EFS.
- Route 53 e domínio próprio.
- CloudFront.
- CodeDeploy blue/green.
- Amazon Managed Service for Prometheus.
- Amazon Managed Grafana.
- Snapshots e backups automáticos.

### 7.3 Deploy e disponibilidade

- Acesso inicial por endereço HTTP temporário e restrito.
- Nenhum dado real ou sensível no laboratório.
- Atualização rolling de uma única tarefa.
- Indisponibilidade durante atualização é aceita.
- Banco e demais dados são recriados por migrations e seeds.
- Não há garantia de alta disponibilidade ou durabilidade.

### 7.4 Risco de HTTPS e autenticação

Antes da fatia de autenticação administrativa, um spike deverá validar o fluxo OIDC/Cognito com o endpoint temporário do laboratório, especialmente os requisitos de callback.

Se o fluxo exigir HTTPS ou componentes adicionais, a decisão e o custo deverão ser apresentados antes de qualquer alteração. ALB, domínio ou outros recursos não serão adicionados implicitamente.

## 8. Terraform

### 8.1 Organização

- `infra/bootstrap`: backend de estado, OIDC do GitHub e recursos fundamentais.
- `infra/modules`: módulos reutilizáveis.
- `infra/envs/local`: configuração para testes locais e emulador.
- `infra/envs/aws`: ambiente AWS descartável.

Os endpoints do emulador ficarão em configuração ou override local, sem poluir os módulos destinados à AWS.

### 8.2 Backend e bootstrap

- Estado remoto em S3 no ambiente AWS.
- Lock nativo do backend S3 quando suportado, evitando dependência desnecessária de DynamoDB.
- Autenticação do GitHub Actions por OIDC, sem chaves AWS permanentes.
- Separação entre bootstrap e ambiente da aplicação para permitir destruição controlada.

### 8.3 Regras gerais

- Tags obrigatórias: `Project`, `Environment`, `Owner` e `ManagedBy`.
- Nenhum segredo em código, logs ou arquivos versionados.
- Buckets, imagens ECR e logs precisam de tratamento explícito no teardown.
- Nenhum recurso sem estratégia conhecida de destruição.
- Nenhum módulo poderá introduzir NAT, ALB, RDS ou outro recurso excluído sem nova especificação e aprovação.

## 9. CI/CD

### 9.1 Pull requests e validações locais

Executados sem credenciais AWS:

1. Testes unitários.
2. Testes de integração com PostgreSQL em container.
3. Testes de contrato com AWS Emulator.
4. Testes end-to-end da aplicação local.
5. Ruff, Mypy e demais verificações.
6. Scans de dependências, código e imagem.
7. Terraform `fmt` e `validate`.
8. Apply/destroy no emulador somente para fluxos com cobertura comprovada.
9. Build e scan da imagem Docker.

### 9.2 Validação real e descartável

Execução separada e explícita:

1. Autenticação na AWS via GitHub OIDC.
2. Estimativa de custo com Infracost.
3. Aprovação do ambiente quando configurada.
4. `terraform apply`.
5. Build e push da imagem para ECR com identificação pelo SHA do commit.
6. Deploy rolling no ECS.
7. Espera pela estabilização do serviço.
8. Smoke tests de aplicação, banco, imagens, autenticação e observabilidade.
9. `terraform destroy`, inclusive quando os testes falharem.
10. Verificação de recursos remanescentes.

Um workflow agendado poderá atuar como rede de segurança para destruir ambientes esquecidos, mas não substituirá o teardown explícito nem a verificação.

## 10. Observabilidade

### 10.1 Logs

- Logs estruturados em JSON.
- `request_id` para correlação.
- Nenhum segredo, token ou dado sensível nos logs.
- CloudWatch Logs no ambiente real.
- Visualização e diagnóstico local pelos containers da stack.

### 10.2 Métricas e traces

- Instrumentação com OpenTelemetry.
- Métricas RED: requisições, erros e duração.
- CPU, memória e estado dos containers.
- Métricas de banco e conexões quando disponíveis.
- Métricas de negócio: produtos cadastrados, buscas sem resultados e falhas de upload.

### 10.3 Dashboards e alertas

- Prometheus para coleta local e do laboratório.
- Grafana para dashboards.
- CloudWatch para métricas e alarmes de infraestrutura.
- Alertas para indisponibilidade, aumento de erros, saturação e falhas de deploy.
- Nenhum serviço gerenciado de Prometheus ou Grafana no perfil laboratório.

## 11. Estratégia de testes

| Nível | Ambiente | Objetivo |
|---|---|---|
| Unitário | Container Python | Regras de negócio isoladas |
| Integração | Compose + PostgreSQL | Repositórios, migrations e fluxos de dados |
| Contrato AWS | AWS Emulator | Chamadas Boto3, respostas e erros das operações suportadas |
| End-to-end | Containers reais + Playwright | Páginas, API e fluxos do usuário |
| Infraestrutura local | Terraform em container | Sintaxe, validação e fluxos emulados suportados |
| Smoke AWS | AWS real efêmera | ECR, ECS/Fargate, rede, IAM, Cognito, logs e acesso real |
| Teardown | AWS real | Destruição completa e ausência de recursos remanescentes |

Testes que dependem do comportamento real do ECS ou de controles de segurança não serão considerados cobertos pelo emulador.

## 12. Fluxo SDD

Cada funcionalidade ou fatia técnica terá um diretório em `specs/`, contendo, conforme necessário:

- `spec.md`: objetivo, escopo, regras e critérios de aceite.
- `plan.md`: desenho técnico, componentes, riscos e rollback.
- `tasks.md`: tarefas pequenas, ordenadas e verificáveis.

### 12.1 Conteúdo mínimo da especificação

- Objetivo e escopo.
- Itens fora do escopo.
- Regras de negócio.
- Cenários de aceite.
- Contratos de API e modelo de dados.
- Requisitos não funcionais.
- Segurança e permissões.
- Observabilidade.
- Impacto em custo e teardown.
- Operações AWS utilizadas.
- Cobertura e limitações do AWS Emulator.
- Estratégia de testes.
- Estratégia de rollback e destruição.

### 12.2 Sequência obrigatória

1. Escrever ou atualizar a especificação.
2. Revisar e obter alinhamento.
3. Criar plano técnico e tarefas.
4. Implementar em incrementos verticais.
5. Adicionar testes derivados dos critérios de aceite.
6. Executar todas as verificações em containers.
7. Atualizar a especificação se o comportamento esperado mudar.
8. Registrar evidências de validação e teardown quando houver AWS real.

Mudanças comportamentais devem atualizar primeiro a especificação. O SDD não substitui testes; cada critério de aceite deverá ser verificável e automatizado sempre que possível.

## 13. Estrutura inicial do repositório

```text
catalog/
├── .github/
│   └── workflows/
├── AGENTS.md
├── app/
├── containers/
│   ├── app/
│   └── aws-emulator/
├── docs/
│   └── plano-mestre.md
├── infra/
│   ├── bootstrap/
│   ├── envs/
│   │   ├── aws/
│   │   └── local/
│   └── modules/
├── scripts/
├── specs/
└── tests/
    ├── contract/
    ├── e2e/
    ├── integration/
    └── unit/
```

Os arquivos `.gitkeep` preservam os diretórios ainda vazios e poderão ser removidos quando houver conteúdo real.

## 14. Fases de implementação

### Fase 0 — Consolidação

- Criar a raiz `catalog/`.
- Criar a estrutura inicial.
- Versionar este plano e o `AGENTS.md`.

### Fase 1 — Especificações de fundação

- Especificar produto, arquitetura, dados, API e NFRs.
- Criar matriz de operações AWS e cobertura do emulador.
- Definir comandos canônicos em containers.
- Resolver o spike de OIDC, Cognito, callback e HTTPS antes da autenticação.

### Fase 2 — Base de containers

- Criar Dockerfiles e Compose.
- Construir a imagem do AWS Emulator.
- Configurar redes, volumes e perfis.
- Validar ambiente limpo sem credenciais AWS.

### Fase 3 — Walking skeleton local

- Aplicação mínima com health check.
- PostgreSQL, migration e seed iniciais.
- Testes básicos e lint em containers.
- Instrumentação mínima.

### Fase 4 — Infraestrutura e pipeline local

- Módulos Terraform iniciais.
- Validações estáticas.
- Testes suportados contra o emulador.
- Pipeline de pull request.

**Situação em 2026-12-22:** a Fase 4 inicial passou no run `50919015216` do PR #1 (mergeado na `main`). Na spec 005 (`feat/infra-modulos-fase5`), foram completadas as matrizes de EC2/VPC, IAM, ECS Terraform, Bootstrap/Backend S3, AWS Budgets e Resource Groups Tagging API, implementados os módulos `network`, `ecs_iam`, `ecs_service` (Fargate `awsvpc` com `app` + sidecar `postgres`) e `infra/bootstrap` (estado S3 sem DynamoDB, OIDC GitHub e Budgets de US$ 1), e validado o ciclo completo de 28 recursos no AWS Emulator (`infra test`), `infra validate` nos três roots e `scan` (94 checks Terraform e 294 Dockerfile no Checkov). Cognito (Fase 7, após spike OIDC/HTTPS), CloudWatch Alarms/Prometheus/Grafana (Fase 8) e execução real na AWS (Fase 5) permanecem pendentes.

### Fase 5 — Walking skeleton AWS

- Provisionar aplicação mínima.
- Publicar imagem no ECR.
- Validar ECS e health check real.
- Executar smoke test.
- Destruir e verificar o ambiente.

### Fase 6 — Catálogo público

- Implementar listagem, busca, filtros, paginação e detalhes.
- Completar testes funcionais e end-to-end.

**Situação em 2026-12-28:** antecipada localmente antes da AWS real por decisão do usuário e implementada na `specs/006-catalogo-publico/` (`feat/catalogo-publico`) com camada de domínio/serviço, migration `0002_add_product_images`, repositório sem N+1, seed expandido (4 categorias, 15 produtos ativos + 1 inativo + 16 imagens SVG locais), API REST (`/api/v1/categories`, `/api/v1/products`, `/api/v1/products/{slug}`), interface Jinja2 + HTMX 2.0.4 offline (SHA-256 verificado), métrica `catalog_product_searches_total` e aceite completo em containers (`test all`, `lint`, `typecheck`, `scan` e `infra fmt`/`validate`).

### Fase 7 — Administração

- Implementar autenticação após a decisão do spike OIDC/TLS.
- Implementar CRUD de produtos e categorias.
- Implementar estoque e imagens no S3.
- Testar autorização na AWS real quando aplicável.

### Fase 8 — Observabilidade e hardening

- Completar dashboards, métricas e alertas.
- Revisar segurança, scans e permissões.
- Validar rollback e comportamento de deploy.

### Fase 9 — Aceite final e destruição

- Provisionar a plataforma completa.
- Executar todos os smoke tests reais.
- Executar `destroy-all`.
- Verificar recursos remanescentes.
- Revisar Billing/Cost Explorer nas 24–48 horas seguintes.

## 15. Operações de ciclo de vida

### 15.1 `destroy-app`

Remove o ambiente da aplicação e pode preservar apenas o backend/bootstrap necessário para novas execuções.

### 15.2 `destroy-all`

Remove também backend e bootstrap. O objetivo é não deixar nenhum recurso com custo recorrente.

### 15.3 Verificação pós-destruição

- Consultar recursos por tags.
- Verificar ECS, ECR, S3, CloudWatch, Cognito, IAM e rede.
- Esvaziar objetos e versões de buckets quando necessário.
- Remover imagens ECR antes da exclusão dos repositórios.
- Registrar qualquer recurso que exija ação manual.
- Conferir cobranças posteriores, pois o faturamento pode ser atrasado.

## 16. Controle de custos

- Custo absolutamente zero enquanto o ambiente real estiver ativo não é garantido.
- Fargate, IPv4 público, S3, ECR e CloudWatch podem gerar pequenos valores durante o teste.
- O requisito financeiro é custo mínimo durante o teste e zero custo recorrente após `destroy-all`.
- AWS Budgets com alerta inicial planejado de US$ 1.
- Infracost antes do apply real.
- Nenhum backup ou snapshot automático.
- Tempo de retenção de logs mínimo.
- Ambiente real executado somente quando necessário.

Alertas de orçamento não bloqueiam gastos. O controle principal é o destroy completo, verificável e executado mesmo em caso de falha.

## 17. Critérios globais de aceite

1. Uma máquina limpa com Docker e Compose executa o projeto sem instalações adicionais.
2. Todo o ambiente local inicia a partir de um checkout limpo.
3. Nenhum teste local utiliza credenciais ou endpoints AWS reais.
4. As funcionalidades atendem às especificações e cenários de aceite.
5. Testes, lint, typecheck e scans executam em containers.
6. A infraestrutura pode ser provisionada por Terraform sem etapas manuais ocultas.
7. O pipeline publica a imagem e realiza deploy no ECS.
8. A aplicação e a observabilidade passam pelos smoke tests reais.
9. O teardown executa mesmo após falhas.
10. `destroy-all` não deixa recursos com custo recorrente.
11. A verificação final não encontra recursos remanescentes do projeto.
12. O faturamento posterior é revisado para detectar qualquer custo inesperado.

## 18. Próxima sessão

1. Ler `AGENTS.md` e este plano.
2. Publicar a fatia `feat/catalogo-publico` (Spec 006) por commit, push e PR para `development` após autorização explícita, acompanhando os sete jobs do CI.
3. Continuar a evolução local do produto (**Fase 7 — Administração**, incluindo spike OIDC/callback/HTTPS e resolução da limitação de SAN do AWS Emulator antes dos contratos S3 da aplicação) ou avançar para a **Fase 5 — Walking skeleton AWS** quando o usuário optar por iniciar os testes reais efêmeros na AWS.

Nenhum recurso AWS real foi provisionado até o momento.
