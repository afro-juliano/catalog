# Plano técnico 005 — Módulos de infraestrutura do laboratório e bootstrap

## 1. Incrementos verticais

1. **Matrizes e baseline:** estender `specs/002-aws-emulator/spec.md` com as submatrizes EC2/VPC, IAM, ECS Terraform, Bootstrap/Backend S3, AWS Budgets e Resource Groups Tagging API, respaldadas pelo manifesto `5861b920` e `scores.json.gz` da release `v1.0.1111`.
2. **Módulos reutilizáveis de aplicação (`infra/modules/`):**
   - `network`: VPC, default SG restrito, subnet pública, IGW, route table/rota/associação e SG da aplicação com ingress do operador e egress HTTPS + DNS VPC.
   - `ecs_iam`: roles `execution` e `task` com políticas gerenciadas próprias de escopo mínimo.
   - `ecs_service`: cluster ECS, task definition Fargate (`awsvpc`, `app` + `postgres` sidecar) e service ECS com 1 tarefa e `assign_public_ip = true`.
3. **Fundação `infra/bootstrap/`:** remover `.gitkeep`, sincronizar `.terraform.lock.hcl` (`6.22.0`) e implementar bucket S3 de estado remoto (sem DynamoDB), provedor OIDC GitHub + role de deploy/destroy com política escopada e orçamento AWS Budgets de US$ 1.
4. **Composição dos ambientes e automação:**
   - Ligar `network`, `ecs_iam` e `ecs_service` em `infra/envs/local/` e `infra/envs/aws/` (adicionando `backend "s3" { use_lockfile = true }` em `infra/envs/aws/`).
   - Estender `scripts/lib/infra.sh` (`infra validate` cobrindo `local`, `aws` e `bootstrap`), `scripts/lib/infra-verify-absent.sh` (verificando também VPC/SG, roles/policies IAM e cluster/service ECS) e `tests/contract/aws_emulator_matrix.json`.
5. **Verificação em containers e aceite:**
   - Atualizar e ampliar `tests/unit/test_infra_structure.py` e `tests/unit/test_infra_scripts.py`.
   - Executar `infra fmt`, `infra validate`, `infra test`, `test unit`, `test contract`, `lint`, `typecheck` e `scan` em containers.
   - Se `scan` (Checkov) ou `infra test` (emulador) revelarem algum check incompatível com o perfil de laboratório ou quirk do emulador, registrar exatamente a causa e alinhar qualquer exceção antes de encerrar.

## 2. Decisões técnicas

- **Sem novos providers:** todos os recursos usam apenas `hashicorp/aws` `6.22.0`, já presente no filesystem mirror offline da imagem `catalog-terraform:development`.
- **Restrição do default SG e regras separadas:** usar `aws_default_security_group` sem regras e `aws_vpc_security_group_ingress_rule` / `aws_vpc_security_group_egress_rule` com descrições explícitas evita drift de inline rules e atende boas práticas de segurança.
- **Sidecar PostgreSQL descartável:** `postgres` e `app` compartilham o namespace de rede `awsvpc` da tarefa Fargate (`127.0.0.1:5432`); `app` declara `dependsOn` `HEALTHY` sobre `postgres` e usa `readonlyRootFilesystem = true`.
- **Variáveis sensíveis sem segredo hardcoded:** a senha descartável do PostgreSQL no laboratório entra por variável `sensitive = true` no módulo `ecs_service`; em `infra/envs/local` usa valor fictício de teste local e em `infra/envs/aws` é variável obrigatória fornecida somente na execução efêmera.
- **Bootstrap desacoplado:** `infra/bootstrap/` possui composição e outputs próprios (`state_bucket_name`, `github_actions_role_arn`, `budget_name`) e não depende dos recursos de `infra/envs/aws/`.

## 3. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| `aws_default_security_group` ou `aws_vpc_security_group_*_rule` causar drift no refresh do emulador `1.0.1111` | Testar diretamente com `infra test` (`plan -refresh=true -detailed-exitcode`); ajustar atributo/recurso apenas mantendo a mesma postura de segurança e atualizando a spec se necessário. |
| `aws_ecs_service` demorar ou falhar no destroy no emulador quando `desired_count = 1` | Configurar `wait_for_steady_state = false` e `force_new_deployment = false`; validar o ciclo completo `apply -> plan (No changes) -> destroy -> verify-absent` no emulador real. |
| Checkov sinalizar regras de produção incompatíveis com laboratório descartável (ex.: VPC Flow Logs, Container Insights, `CKV_AWS_97` para env vars do sidecar) | Projetar os módulos para passar o máximo de checks nativamente; caso algum check seja estritamente incompatível com o perfil descartável aprovado no `plano-mestre.md`, apresentar e obter aprovação antes de adicionar qualquer skip explícito. |
| Provider `6.22.0` invocar operação não listada na matriz | Inspecionar a execução local no emulador e garantir que toda operação efetivamente usada esteja inventariada na Spec 002 e na matriz JSON. |
| Confundir validação emulada de IAM/ECS/Rede com prova na AWS real | Manter `real = "pendente"` em toda a matriz JSON e documentar limites em todas as evidências. |

## 4. Verificação final prevista

```sh
./scripts/catalog infra fmt
./scripts/catalog infra validate
./scripts/catalog infra test
./scripts/catalog test unit
./scripts/catalog test contract
./scripts/catalog lint
./scripts/catalog typecheck
./scripts/catalog scan
```
