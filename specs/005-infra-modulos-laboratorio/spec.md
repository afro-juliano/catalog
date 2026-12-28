# Especificação 005 — Módulos de infraestrutura do laboratório e bootstrap

- **Status:** implementada e verificada localmente em containers (aguardando commit/PR na `development`)
- **Fase:** 4 (complemento) — Preparação de infraestrutura para a Fase 5 (Walking skeleton AWS)
- **Referências:** `docs/plano-mestre.md`, `AGENTS.md`, `specs/001-base-containers/spec.md`, `specs/002-aws-emulator/spec.md`, `specs/004-infra-local-inicial/spec.md`
- **Última revisão:** 2026-12-22

## 1. Objetivo

Completar as matrizes pendentes do AWS Emulator e implementar os módulos Terraform reutilizáveis de rede, IAM de tarefas ECS, serviço ECS Fargate (walking skeleton com `app` + sidecar `postgres`) e a fundação `infra/bootstrap` (estado remoto S3 com lock nativo, OIDC do GitHub Actions e AWS Budgets de US$ 1), validando sintaxe, segurança estática e ciclo de vida suportado no emulador antes da Fase 5 na AWS real.

## 2. Escopo

- Estender `specs/002-aws-emulator/spec.md` e `tests/contract/aws_emulator_matrix.json` com as matrizes e evidências publicadas de EC2/VPC, IAM, ECS Terraform, Bootstrap/Backend S3, AWS Budgets e Resource Groups Tagging API na baseline `v1.0.1111` / provider `hashicorp/aws` `6.22.0`.
- Implementar os módulos reutilizáveis em `infra/modules/`:
  - `network`: VPC, restrição do default security group, 1 subnet pública (`map_public_ip_on_launch = false`), Internet Gateway, tabela de rotas pública, rota padrão e security group da aplicação restrito ao CIDR do operador.
  - `ecs_iam`: `ecsTaskExecutionRole` e `ecsTaskRole` com políticas gerenciadas próprias de escopo mínimo (ECR/Logs para execução; S3 do bucket de imagens para runtime).
  - `ecs_service`: cluster ECS, task definition Fargate (`awsvpc`, `app` + sidecar `postgres` comunicando em `127.0.0.1:5432`, log driver `awslogs`) e serviço ECS com `desired_count = 1` e `assign_public_ip = true`.
- Implementar a composição separada `infra/bootstrap/` (removendo `infra/bootstrap/.gitkeep`) com:
  - bucket S3 privado de estado remoto (sem DynamoDB; preparado para lock nativo S3 `use_lockfile = true`);
  - provedor OIDC do GitHub Actions (`https://token.actions.githubusercontent.com`) e role IAM de deploy/destroy restrita ao repositório e subjects configurados;
  - orçamento mensal AWS Budgets de US$ 1 com notificações opcionais por e-mail.
- Compor os novos módulos (`network`, `ecs_iam`, `ecs_service`) em `infra/envs/local/` e `infra/envs/aws/`, mantendo `infra/envs/aws/` preparado para backend remoto S3 (configurado por `-backend-config` na Fase 5) sem alterar a validação offline (`-backend=false`).
- Estender `./scripts/catalog infra validate` para validar também `infra/bootstrap/`.
- Estender `./scripts/catalog infra test` e `scripts/lib/infra-verify-absent.sh` para exercitar apply, refresh/plan sem drift, destroy e verificação de ausência dos módulos suportados no AWS Emulator local.
- Adicionar testes estruturais e de scripts em `tests/unit/` verificando módulos, invariantes de custo/segurança, locks sincronizados, matriz JSON e ausência de credenciais ou recursos excluídos.

## 3. Fora do escopo

- Qualquer `plan`, `apply`, `push` ECR, deploy ou `destroy` na AWS real (pertencem à Fase 5, sob aprovação explícita).
- Workflows GitHub Actions com OIDC/AWS real (`deploy`, `destroy-app`, `destroy-all`), que pertencem à Fase 5.
- Amazon Cognito e autenticação administrativa (dependem do spike OIDC/callback/HTTPS antes da Fase 7).
- CloudWatch Metrics/Alarms e sidecars Prometheus/Grafana no ECS (pertencem à Fase 8 — Observabilidade e hardening).
- NAT Gateway, ALB/NLB, RDS, EFS, Route 53, CloudFront, CodeDeploy, DynamoDB de lock, chaves KMS de custo fixo, backups/snapshots automáticos ou serviços gerenciados de observabilidade.
- Resolução da limitação de SAN do certificado do emulador para contratos Boto3 da aplicação em containers separados.

## 4. Regras de negócio e desenho dos módulos

### 4.1 Módulo `network`

- `aws_vpc` com CIDR configurável (padrão `10.42.0.0/16`), `enable_dns_support = true` e `enable_dns_hostnames = true`.
- `aws_default_security_group` adotado sem regras de ingress ou egress para neutralizar o SG padrão da VPC.
- `aws_subnet` pública única (`10.42.1.0/24` padrão) com `map_public_ip_on_launch = false` (o IP público temporário é atribuído exclusivamente à ENI da tarefa Fargate).
- `aws_internet_gateway`, `aws_route_table` e rota `0.0.0.0/0` -> IGW associada à subnet pública.
- `aws_security_group` da aplicação com regras explícitas (`aws_vpc_security_group_ingress_rule` e `aws_vpc_security_group_egress_rule`):
  - **Ingress:** TCP na porta da aplicação (`8000` padrão) exclusivamente a partir de `var.operator_cidr`, com validação que rejeita `0.0.0.0/0` e CIDRs inválidos.
  - **Egress:** TCP 443 para `0.0.0.0/0` (pull ECR, Docker Hub/registry do Postgres, S3 e CloudWatch Logs via HTTPS) e UDP/TCP 53 restritos ao resolver DNS da VPC (`cidrhost(var.vpc_cidr, 2)/32`), evitando egress irrestrito `all traffic`.
- Tags obrigatórias (`Project`, `Environment`, `Owner`, `ManagedBy`) validadas não vazias e outputs `vpc_id`, `public_subnet_id`, `internet_gateway_id`, `route_table_id` e `security_group_id`.

### 4.2 Módulo `ecs_iam`

- `aws_iam_role.execution` e `aws_iam_role.task` com trust policy restrita ao principal de serviço `ecs-tasks.amazonaws.com`.
- Política gerenciada própria para execução (`aws_iam_policy.execution`) restrita a:
  - `ecr:GetAuthorizationToken` em `*` (exigência da API ECR);
  - `ecr:BatchCheckLayerAvailability`, `ecr:GetDownloadUrlForLayer` e `ecr:BatchGetImage` em `var.ecr_repository_arn`;
  - `logs:CreateLogStream` e `logs:PutLogEvents` em `${var.log_group_arn}:*`.
- Política gerenciada própria para runtime (`aws_iam_policy.task`) restrita a:
  - `s3:ListBucket` em `var.image_bucket_arn`;
  - `s3:GetObject`, `s3:PutObject` e `s3:DeleteObject` em `${var.image_bucket_arn}/*`.
- Nenhuma política usa `*:*`, `AdministratorAccess` ou políticas gerenciadas amplas com wildcard de recurso em logs/S3.
- Tags obrigatórias validadas e outputs `execution_role_arn`, `execution_role_name`, `task_role_arn`, `task_role_name`, `execution_policy_arn` e `task_policy_arn`.

### 4.3 Módulo `ecs_service`

- `aws_ecs_cluster` com `containerInsights` desabilitado (`disabled`) para evitar cobrança de métricas customizadas no laboratório.
- `aws_ecs_task_definition` com `network_mode = "awsvpc"`, `requires_compatibilities = ["FARGATE"]`, `cpu = "512"`, `memory = "1024"`, `execution_role_arn` e `task_role_arn`.
- Dois containers essenciais na mesma tarefa (`awsvpc`, comunicação local via `127.0.0.1:5432`, sem RDS e sem EFS):
  1. `postgres`: imagem fixada por digest (alinhada a `containers/versions.env`), `user = "999:999"`, porta `5432/tcp`, health check `pg_isready`, logs via driver `awslogs` com prefixo `postgres`, dados descartáveis no armazenamento efêmero da tarefa.
  2. `app`: imagem informada por variável (URL do repositório ECR + tag imutável na AWS real), `readonlyRootFilesystem = true`, porta `8000/tcp`, `dependsOn` aguardando `postgres` `HEALTHY`, health check HTTP em `http://127.0.0.1:8000/health/live`, logs via driver `awslogs` com prefixo `app`.
- Variáveis sensíveis de laboratório (`postgres_password`) marcadas `sensitive = true`, sem valor padrão fixo em código de produção/módulo e sem dados reais ou sensíveis.
- `aws_ecs_service` com `launch_type = "FARGATE"`, `desired_count = 1` (validado `0` ou `1`), `deployment_minimum_healthy_percent = 0`, `deployment_maximum_percent = 100`, `enable_execute_command = false`, `wait_for_steady_state = false` e `network_configuration` com `assign_public_ip = true` na subnet pública e security group do módulo `network`.
- Tags obrigatórias validadas e outputs `cluster_name`, `cluster_arn`, `task_definition_arn`, `service_name` e `service_arn`.

### 4.4 Composição `infra/bootstrap`

- Raiz Terraform independente (mesmo `required_version = "1.17.3"`, `hashicorp/aws = "6.22.0"` e `.terraform.lock.hcl` idêntico ao mirror offline) para permitir `destroy-app` sem apagar o backend e `destroy-all` completo ao final.
- **Bucket de estado remoto:** bucket S3 privado com `BucketOwnerEnforced`, quatro bloqueios de acesso público, criptografia `AES256` com bloqueio de `SSE-C` e sem DynamoDB (lock nativo `use_lockfile = true` no backend S3 do Terraform 1.17.3).
- **OIDC do GitHub Actions:** `aws_iam_openid_connect_provider` para `https://token.actions.githubusercontent.com` (`sts.amazonaws.com`) + role IAM `aws_iam_role.github_actions` cuja trust policy exige `aud = "sts.amazonaws.com"` e `sub` explicitamente restrito aos subjects permitidos do repositório (padrão `["repo:afro-juliano/catalog:environment:aws-lab"]`, rejeitando wildcard amplo como `*` ou `repo:*`).
- **Política de deploy/destroy:** ações escopadas ao estado S3, recursos do laboratório (S3, ECR, Logs, EC2/VPC, ECS, IAM com prefixo do laboratório e `iam:PassRole` condicionado a `ecs-tasks.amazonaws.com`) e `tag:GetResources` para auditoria pós-teardown.
- **AWS Budgets:** `aws_budgets_budget` mensal do tipo `COST`, limite padrão `1` USD, com bloco dinâmico de notificações quando `budget_alert_emails` for fornecido. Registra explicitamente que orçamento não bloqueia gastos.

### 4.5 Ambientes e ciclo emulado

- `infra/envs/local/` compõe os seis módulos de aplicação (`image_bucket`, `app_repository`, `app_log_group`, `network`, `ecs_iam`, `ecs_service`) contra `https://127.0.0.1:9297` com endpoints explícitos para `ec2`, `ecr`, `ecs`, `iam`, `logs`, `s3` e `sts`, `operator_cidr = "192.0.2.1/32"` (RFC 5737 TEST-NET-1) e dados fictícios locais.
- `infra/envs/aws/` compõe os mesmos seis módulos sem endpoints de emulador, com bloco `backend "s3" { use_lockfile = true }` parametrizável por `-backend-config` na Fase 5 e variável `operator_cidr` obrigatória (sem default aberto).
- `./scripts/catalog infra validate` valida `infra/envs/local`, `infra/envs/aws` e `infra/bootstrap` usando exclusivamente o filesystem mirror offline.
- `./scripts/catalog infra test` executa preflight STS, `init`, `validate`, `apply`, `plan -refresh=true -detailed-exitcode` (obrigatório código 0), `destroy` garantido em trap e verificação de ausência em S3, ECR, CloudWatch Logs, EC2/VPC, IAM e ECS via AWS CLI no namespace do emulador.
- `infra/bootstrap/` não é aplicado na AWS real nesta fatia; sua validação nesta fatia cobre `fmt`, `validate` offline, Checkov e testes estruturais, além de validação emulada se o provider/emulador suportar o ciclo completo sem desvios ou com limites documentados.

## 5. Critérios de aceite

| ID | Critério | Verificação |
|---|---|---|
| CA-INFRA2-001 | Matrizes completas | Spec 002 e `tests/contract/aws_emulator_matrix.json` registram todas as operações usadas por `network`, `ecs_iam`, `ecs_service`, `bootstrap`, Budgets e Tagging API, mantendo `C` e `R` separados. |
| CA-INFRA2-002 | Topologia sem recursos excluídos | Módulos e bootstrap não contêm NAT Gateway, ALB/NLB, RDS, EFS, Route 53, CloudFront, DynamoDB ou KMS. |
| CA-INFRA2-003 | Rede restrita ao operador | `network` rejeita `0.0.0.0/0` no ingress, neutraliza o default SG, mantém `map_public_ip_on_launch = false` e restringe egress a HTTPS/DNS VPC. |
| CA-INFRA2-004 | IAM mínimo e OIDC restrito | `ecs_iam` e `infra/bootstrap` não usam `*:*`, `AdministratorAccess` ou `repo:*`; `PassRole` limita serviço a `ecs-tasks.amazonaws.com`. |
| CA-INFRA2-005 | Walking skeleton Fargate | `ecs_service` define `awsvpc`, `FARGATE`, `app` (`readonlyRootFilesystem = true`) + sidecar `postgres` com health checks e `awslogs`, `desired_count <= 1`. |
| CA-INFRA2-006 | Bootstrap separável | `infra/bootstrap` usa lock file idêntico (`6.22.0`), bucket S3 privado sem DynamoDB, OIDC GitHub e orçamento de US$ 1; `.gitkeep` removido. |
| CA-INFRA2-007 | Paridade de ambientes | `infra/envs/local` e `infra/envs/aws` compõem os mesmos seis módulos; somente `local` define endpoints loopback. |
| CA-INFRA2-008 | Validação offline completa | `./scripts/catalog infra fmt` e `./scripts/catalog infra validate` aprovam `local`, `aws` e `bootstrap` via mirror offline. |
| CA-INFRA2-009 | Ciclo emulado completo | `./scripts/catalog infra test` executa apply, plan sem drift (`No changes`), destroy e verificação de ausência em S3, ECR, Logs, EC2/VPC, IAM e ECS. |
| CA-INFRA2-010 | Qualidade e segurança | `test unit`, `test contract`, `lint`, `typecheck` e `scan` passam em containers sem novas exceções silenciosas de CVE ou Checkov. |
| CA-INFRA2-011 | Limites preservados | Documentação e matriz mantêm `R=pendente` e deixam explícito que o emulador não comprova autorização IAM, OIDC real, Fargate runtime, rede real ou cobrança Budgets. |

## 6. Impactos

### API e dados

Nenhuma alteração em endpoints HTTP, código Python da aplicação ou migrations Alembic.

### Segurança

- Security group da aplicação aceita ingress apenas do CIDR do operador (`var.operator_cidr`, validado diferente de `0.0.0.0/0`).
- Trust policy OIDC do GitHub restringe audiência e `sub` ao repositório/ambiente do laboratório.
- Políticas IAM de execução, tarefa e deploy adotam privilégio mínimo com escopo explícito de recursos.
- Nenhuma credencial AWS real, segredo ou senha de produção é versionada.
- Em 2026-12-22, o usuário aprovou explicitamente as exceções de scan estritamente ligadas ao perfil de laboratório descartável desta fatia:
  - **Checkov (`scripts/lib/scan.sh`):** `CKV_AWS_65` (Container Insights desabilitado por custo), `CKV_AWS_333` (`assign_public_ip = true` no serviço Fargate sem NAT/ALB), `CKV2_AWS_11` (VPC Flow Logs excluídos por custo) e `CKV2_AWS_5` (falso positivo cross-module do grafo Checkov para `module.network.aws_security_group.app`, efetivamente anexado ao `aws_ecs_service.this`).
  - **Trivy (`containers/trivy/.trivyignore` e `containers/trivy/terraform.trivyignore`):** `AVD-AWS-0104` (egress restrito à porta TCP 443 para pull ECR/Postgres, S3 e Logs sem VPC Endpoints pagos) e `AVD-AWS-0036` (`POSTGRES_PASSWORD` descartável do sidecar PostgreSQL sem dados reais).
  - Todas as exceções são validadas por testes unitários em `tests/unit/test_infra_structure.py` e não se estendem a CVEs ou outros recursos.

### Observabilidade

- Os containers `app` e `postgres` emitem logs para o grupo `/…/app` via driver `awslogs` com retenção de 1 dia.
- Métricas/alarmes CloudWatch e sidecars Prometheus/Grafana ficam para a Fase 8.

### Custo e teardown

- Nenhum recurso AWS real é criado nesta fatia (custo zero).
- Na Fase 5, `destroy-app` destruirá `infra/envs/aws` (incluindo esvaziamento prévio de S3 e imagens ECR) preservando `infra/bootstrap`; `destroy-all` destruirá também `infra/bootstrap` (após esvaziar o bucket de estado) e verificará remanescentes via `resourcegroupstaggingapi:GetResources` e consultas diretas por serviço.
- AWS Budgets com alerta de US$ 1 atua como aviso, nunca como trava de faturamento.

## 7. Rollback

Reverter a branch `feat/infra-modulos-fase5` (ou descartá-la antes do merge na `development`) e executar `./scripts/catalog clean --yes`. Como nenhum recurso AWS real é provisionado nesta fatia, não há estado remoto nem migração a desfazer.

## 8. Evidências de aceite local

Em 2026-12-22, todas as verificações canônicas foram executadas em containers na branch `feat/infra-modulos-fase5`:

- `./scripts/catalog infra fmt`: código zero em todo `/workspace/infra`;
- `./scripts/catalog infra validate`: aprovado nos três roots (`infra/envs/local`, `infra/envs/aws` e `infra/bootstrap`) usando exclusivamente o filesystem mirror offline (`hashicorp/aws 6.22.0`);
- `./scripts/catalog infra test`: STS `000000000000` com SigV4, **28 recursos criados** nos seis módulos (`image_bucket`, `app_repository`, `app_log_group`, `network`, `ecs_iam`, `ecs_service`), `plan -refresh=true -detailed-exitcode` sem drift (`No changes`), **28 recursos destruídos** e verificação de ausência aprovada em S3, ECR, CloudWatch Logs, EC2/VPC, IAM e ECS;
- `./scripts/catalog test unit`: **102 testes aprovados**, incluindo validação da matriz JSON expandida (35 evidências de fidelidade), lock files sincronizados, invariantes de segurança/custo, remoção de `.gitkeep`, exceções aprovadas de Trivy/Checkov e scripts de verificação de ausência;
- `./scripts/catalog test contract`: **2 contratos STS** (positivo e negativo) aprovados;
- `./scripts/catalog lint`: Ruff, ShellCheck e Hadolint aprovados sem avisos;
- `./scripts/catalog typecheck`: Mypy sem problemas em 27 arquivos;
- `./scripts/catalog scan`: código zero — Bandit e `pip-audit` limpos, cinco filesystems de imagem verificados pelo Trivy sem vulnerabilidades ou misconfigurações bloqueantes e Checkov aprovado com **94 checks Terraform** e **294 checks Dockerfile** sem falhas (com as exceções explicitamente aprovadas pelo usuário em 2026-12-22).

**Limites preservados:** nenhum recurso AWS real foi provisionado (`R=pendente` em toda a matriz). O emulador não valida execução de containers Fargate, rede `awsvpc`/IP público real, envio real de logs `awslogs`, eficácia de políticas IAM/OIDC, lock nativo no bucket S3 real ou faturamento AWS Budgets. Todos esses comportamentos seguem para validação controlada na Fase 5 (Walking skeleton AWS).
