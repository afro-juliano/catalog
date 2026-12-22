# Especificação 004 — Infraestrutura Terraform inicial local

- **Status:** implementada, verificada localmente e no GitHub Actions e mergeada na `main` pelo PR #1
- **Fase:** 4 — Infraestrutura e pipeline local
- **Referências:** `docs/plano-mestre.md`, `specs/001-base-containers/spec.md`, `specs/002-aws-emulator/spec.md`
- **Última revisão:** 2026-12-21

## 1. Objetivo

Criar a primeira composição Terraform reutilizável do catálogo e validar localmente seu ciclo de vida no AWS Emulator oficial. O incremento cobre bucket privado para imagens, repositório ECR da aplicação e grupo de CloudWatch Logs, com configuração compartilhada entre os ambientes `local` e `aws`, mas sem provisionar recursos reais.

## 2. Escopo

- Provider `hashicorp/aws` `6.22.0`, fixado em todos os ambientes e em lock files versionados.
- Imagem local de ferramenta Terraform com mirror do provider preparado no build para que init e testes usem rede interna.
- Módulos `image_bucket`, `app_repository` e `app_log_group` em `infra/modules/`.
- Composição dos três módulos em `infra/envs/local/` e `infra/envs/aws/`.
- Tags obrigatórias `Project`, `Environment`, `Owner` e `ManagedBy` em todos os recursos etiquetáveis.
- `./scripts/catalog infra test` com preflight STS, init, validate, apply, refresh/plan idempotente, destroy garantido e verificação de ausência de recursos.
- Testes estruturais da matriz, dos módulos, do isolamento e do dispatcher.
- Job `infra` no workflow local, usando somente o comando canônico, sem OIDC nem credenciais AWS.

## 3. Fora do escopo

- Apply, plan ou destroy na AWS real.
- Backend remoto, bootstrap, OIDC do GitHub, IAM, VPC/EC2, ECS, Cognito, métricas, alarmes e Budgets.
- Objetos, imagens de containers ou eventos de logs; somente os recursos de infraestrutura serão criados.
- Versionamento, replicação, access logging ou chaves KMS com custo fixo.
- Resolução da limitação de SAN para a aplicação; o compartilhamento do namespace de rede vale somente para clientes de infraestrutura/preflight.
- Alteração do significado de `test all`, que continua cobrindo unit, integration, contract e e2e.

## 4. Configuração dos módulos

### 4.1 Bucket de imagens

- `aws_s3_bucket` sem `force_destroy` no padrão.
- `aws_s3_bucket_ownership_controls` com `BucketOwnerEnforced`.
- `aws_s3_bucket_public_access_block` com os quatro bloqueios habilitados.
- `aws_s3_bucket_server_side_encryption_configuration` com `AES256` e bloqueio explícito de SSE-C, evitando drift entre o valor padrão e o refresh.
- Tags obrigatórias e outputs de nome e ARN.
- O teste cria um bucket vazio. Esvaziamento de objetos/versões pertence à futura integração de imagens e ao teardown real.

### 4.2 Repositório da aplicação

- `aws_ecr_repository` com tags imutáveis, scan on push e criptografia `AES256`.
- `aws_ecr_lifecycle_policy` retendo no máximo dez imagens, para limitar armazenamento do laboratório.
- Tags obrigatórias e outputs de nome, ARN e URL.
- Push/pull Docker e autenticação de registry permanecem fora do teste local.

### 4.3 Grupo de logs

- `aws_cloudwatch_log_group` com retenção de um dia e tags obrigatórias.
- Sem chave KMS neste laboratório.
- Outputs de nome e ARN.
- Ingestão pelo driver ECS e autorização de task role exigem AWS real.

## 5. Ambientes e isolamento

- `infra/envs/local` configura endpoints S3, ECR, Logs e STS para `https://127.0.0.1:9297`, CA e credenciais temporárias, região `us-east-1` e S3 path-style.
- O container `terraform-test` compartilha o namespace de rede do emulador para que o nome loopback do certificado seja validado. TLS e SigV4 permanecem habilitados.
- `skip_region_validation=true` somente no ambiente local evita uma chamada EC2 fora da matriz; validação de credenciais por STS permanece ativa.
- `infra/envs/aws` reutiliza os módulos sem endpoints de emulador ou `AWS_DISABLE_HOST_PREFIX_INJECTION`; nenhum comando local executa seu plan/apply.
- O checkout será montado somente leitura no teste. O runner copiará `infra/` para diretório temporário, mantendo `.terraform`, estado e lock transientes fora do repositório.
- A imagem `catalog-terraform:development` conterá um filesystem mirror local do provider exato. `terraform init` usará configuração CLI que restringe esse provider ao mirror e não consultará o registry durante validação ou teste.
- Redes de teste permanecem internas, sem mounts de `~/.aws` ou sockets e sem propagação de credenciais externas.

## 6. Comando `infra test`

Sequência obrigatória:

1. Criar projeto Compose e volumes novos e instalar traps de cleanup.
2. Construir as imagens locais necessárias.
3. Executar `aws-check`, incluindo HTTPS, SigV4, versão/commit e STS `000000000000`.
4. Rejeitar endpoint diferente de `https://127.0.0.1:9297` antes de chamar Terraform.
5. Executar init com mirror local e validate.
6. Executar apply sem aprovação interativa.
7. Executar plan com refresh e `-detailed-exitcode`; código zero é obrigatório.
8. Executar destroy em trap mesmo após falha de apply/plan ou sinal.
9. Consultar S3, ECR e Logs pelo AWS CLI e exigir ausência dos recursos nomeados.
10. Remover containers, redes e volumes temporários, preservando o primeiro erro e reportando falha de cleanup.

Argumentos adicionais ou cenários fora da matriz serão rejeitados com código 64. O comando nunca aceitará endpoint AWS externo.

## 7. Matriz e evidências de fidelidade

A fonte normativa das operações é a seção 7.7 da spec 002. A baseline permanece AWS Emulator `1.0.1111`, commit `7d0260587a02c6a9e6674cc59cf5a1d07cc170dc`, manifesto `5861b9208a1a9c5665cd634c68f00fb562bc7088` e scores da mesma release.

Evidências publicadas diretamente relevantes, todas com resultado `pass` na baseline:

- `ecr.create-describe-delete-repository`;
- `ecr.lifecycle-policy-round-trip`;
- `ecr.tag-resource-and-untag`;
- `logs.create-log-group-visible-in-describe`;
- `logs.tag-resource-arn-then-list`;
- `s3.bucket-encryption-config-lifecycle`;
- `s3.public-access-block`;
- `cloudwatch__dynamodb__ecr__events__iam__logs__s3__secretsmanager__sns__sqs__ssm.provider-refresh-discipline-23-resource-types`.

Esses resultados não substituem o teste do módulo nem provam compatibilidade integral do provider. A versão `6.22.0` é a última anterior à mudança de tags do `aws_s3_bucket` para S3 Control em `6.23.0`; essa mudança injeta a conta no hostname e é incompatível com o certificado loopback da baseline ([aws/aws-emulator#56](https://github.com/aws/aws-emulator/issues/56)). Upgrades do provider ficam bloqueados para este fluxo até existir solução que preserve TLS, SigV4 e a matriz. A representação estruturada local deverá rejeitar operação sem finalidade, baseline divergente, resultado local inválido ou módulo fora da allowlist.

## 8. Critérios de aceite

| ID | Critério | Verificação |
|---|---|---|
| CA-INFRA-001 | Provider reprodutível | Ambientes e mirror usam exatamente `6.22.0`; locks existem e init ocorre na rede interna. |
| CA-INFRA-002 | Módulos consistentes | Local e AWS referenciam os mesmos três módulos, com tags e atributos especificados. |
| CA-INFRA-003 | Ciclo emulado | `infra test` conclui preflight, apply, refresh/plan sem drift e destroy. |
| CA-INFRA-004 | Ausência de remanescentes | Após destroy, S3/ECR não respondem como existentes e a consulta de Logs retorna lista vazia para o nome criado. |
| CA-INFRA-005 | Cleanup após falha | Falha induzida preserva código não-zero, aciona destroy e remove recursos Docker temporários. |
| CA-INFRA-006 | Bloqueio de AWS real | Endpoint externo é rejeitado antes do Terraform; ambiente e rede não propagam credenciais reais. |
| CA-INFRA-007 | Rastreabilidade | Toda operação usada pelos módulos está na spec 002 e na representação estruturada; C e R permanecem separados. |
| CA-INFRA-008 | Estado do checkout | Nenhum `.terraform`, `.tfstate` ou arquivo temporário é deixado no repositório pelo teste. |
| CA-INFRA-009 | Qualidade e segurança | fmt, validate, lint, typecheck, testes relevantes e scan passam em containers. |
| CA-INFRA-010 | Limites preservados | Relatórios não afirmam IAM, segurança S3, push/pull ECR, logs ECS ou comportamento AWS real. |

## 9. Impactos

### API e dados

Nenhuma mudança de aplicação, API ou schema PostgreSQL.

### Segurança

Bucket sem acesso público e com criptografia SSE-S3, ECR privado com tags imutáveis e logs com retenção mínima. Credenciais temporárias não serão impressas. A resposta do emulador não será usada como prova de autorização ou eficácia de resource policy.

O scan manterá todas as regras exceto as exceções específicas aprovadas pelo usuário em 2026-12-21 para as decisões deste laboratório: `CKV_AWS_158`, `CKV_AWS_338`, `CKV_AWS_136`, `CKV_AWS_18`, `CKV2_AWS_61`, `CKV_AWS_21`, `CKV2_AWS_62`, `CKV_AWS_144`, `CKV_AWS_145` no Checkov e `AVD-AWS-0132` no Trivy. Elas correspondem a KMS, retenção anual, access logging, lifecycle, versionamento, eventos e replicação, todos fora desta composição. As exceções serão explícitas no comando e não se estendem a outros recursos, regras ou vulnerabilidades.

O usuário também aprovou em 2026-12-21 exceções temporárias para `CVE-2026-97044`, `CVE-2026-97048`, `CVE-2026-97049` e `CVE-2026-97053`, presentes no binário oficial Terraform `1.17.3` sem release upstream corrigida. Um ignorefile exclusivo da imagem `catalog-terraform:development` conterá esses quatro IDs além de `AVD-AWS-0132`; os demais scans não herdarão as exceções de CVE. Os riscos permanecem registrados, as exceções serão revistas a cada mudança da imagem ou release e removidas quando o binário upstream contiver as correções.

### Observabilidade

O grupo de logs é criado com retenção de um dia. O teste reporta etapas do ciclo sem despejar estado, credenciais ou arquivos temporários.

### Custo e teardown

Nenhum custo AWS é gerado nesta fatia. Não são adicionados KMS, NAT, ALB, RDS, backups ou replicação. A futura execução real deverá esvaziar objetos e imagens antes do destroy e verificar remanescentes.

## 10. Rollback

Remover os módulos e a imagem local de Terraform, executar `clean --yes` e reconstruir a revisão anterior. Como o estado do teste é temporário e o emulador é destruído, não há estado funcional a migrar.

## 11. Evidências de aceite local e CI

Em 2026-12-21, as verificações foram executadas pelos comandos canônicos em containers:

- `infra fmt` e `infra validate`: aprovados nos ambientes `local` e `aws`, com provider `6.22.0` instalado pelo mirror;
- `infra test`: STS `000000000000` com SigV4, sete recursos criados, plan com `No changes`, sete recursos destruídos e nenhum remanescente em S3, ECR ou CloudWatch Logs;
- `test unit`: 91 testes aprovados, incluindo estrutura, matriz, falhas de cleanup e workflow;
- `test contract`: 2 contratos STS positivo/negativo aprovados;
- `lint`: Ruff, ShellCheck e Hadolint aprovados;
- `typecheck`: Mypy sem problemas em 27 arquivos;
- `scan`: código zero, com cinco filesystems de imagem verificados e Checkov sem falhas (15 checks Terraform e 294 Dockerfile).

No GitHub Actions, o run `50919015216` do PR #1 aprovou os sete jobs (`unit`, `integration`, `contract`, `e2e`, `infra`, `quality` e `scan`), incluindo a primeira execução remota de `infra`. O PR foi mergeado na `main` em 2026-12-21; a proteção da branch exigiu os checks e foi satisfeita.

O scan utiliza as exceções temporárias de CVE descritas na seção Segurança. Nenhum recurso AWS real foi acessado. IAM, segurança de políticas, objetos S3, push/pull ECR, ingestão de logs pelo ECS e comportamento Fargate continuam pendentes de implementação ou validação apropriada.
