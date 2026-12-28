# Especificação 002 — AWS Emulator e matriz de cobertura

- **Status:** em implementação; preflight, contrato local de STS e ciclo Terraform local dos seis módulos de aplicação (S3, ECR, Logs, EC2/VPC, IAM e ECS) concluídos no emulador; matrizes de Bootstrap, Budgets e Tagging API inventariadas
- **Fase:** 1 — Especificações de fundação
- **Referências:** `docs/plano-mestre.md`, `AGENTS.md`, `specs/001-base-containers/spec.md`, `specs/004-infra-local-inicial/spec.md`, `specs/005-infra-modulos-laboratorio/spec.md`
- **Baseline do emulador:** `v1.0.1111`
- **Baseline do provider Terraform AWS:** `6.22.0`
- **Última revisão:** 2026-12-22

## 1. Objetivo

Definir como o projeto inventaria operações AWS, verifica cobertura no AWS Emulator oficial e registra os limites de cada validação. A matriz cobre STS, S3, ECR, ECS, CloudWatch Logs, Cognito Identity Provider, EC2/VPC, IAM, AWS Budgets, Resource Groups Tagging API e Bootstrap/Backend S3, separando evidência publicada pela AWS, contrato local do projeto e validação na AWS real.

## 2. Escopo

- Fixar a baseline do emulador e as fontes de fidelidade consultadas.
- Inventariar as operações atualmente previstas para aplicação, deploy e testes.
- Registrar presença por operação no manifesto da suíte de fidelidade.
- Registrar scores agregados apenas como contexto, nunca como prova de fluxo.
- Definir testes locais positivos e negativos para os fluxos suportados.
- Explicitar comportamentos que exigem AWS real, aprovação e teardown.
- Estabelecer o processo obrigatório de atualização da matriz antes de novas integrações ou upgrades.

## 3. Fora do escopo

- Execução de testes de contrato nesta etapa documental.
- Provisionamento, alteração ou destruição de recursos AWS reais.
- Uso de LocalStack ou substituição do emulador oficial.
- Certificação de segurança IAM, resource policies ou isolamento.
- Execução de workload ECS/Fargate no emulador.
- Fechamento das operações de CloudWatch Metrics/Alarms; elas serão adicionadas antes da Fase 8 (Observabilidade e hardening).
- Spike OIDC/Cognito com callback real, que permanece pré-requisito da autenticação administrativa.

## 4. Baseline e fontes auditáveis

| Item | Valor |
|---|---|
| Release do emulador | `v1.0.1111`, publicada em 2026-12-07T13:55:06Z |
| Commit do emulador | `7d0260587a02c6a9e6674cc59cf5a1d07cc170dc` |
| Pacote | `aws-emulator-1.0.1111-1-x86_64.rpm` ou `aws-emulator-1.0.1111-1-aarch64.rpm` |
| Scores da release | `scores.json.gz`, calculados em 2026-12-07T12:19:01Z |
| Manifesto consultado | `aws-emulator-evaluation-suite`, commit `5861b9208a1a9c5665cd634c68f00fb562bc7088` |
| Data do manifesto | 2026-11-30T08:48:06Z |

Fontes oficiais:

- Release: <https://github.com/aws/aws-emulator/releases/tag/v1.0.1111>
- Guia de verificação de projetos: <https://docs.aws.amazon.com/emulator/latest/userguide/check-project.html>
- Suíte e manifesto: <https://github.com/aws/aws-emulator-evaluation-suite>
- Manifesto no commit consultado: <https://raw.githubusercontent.com/aws/aws-emulator-evaluation-suite/5861b9208a1a9c5665cd634c68f00fb562bc7088/manifest.jsonl>
- Versionamento: <https://docs.aws.amazon.com/emulator/latest/userguide/versioning.html>
- Docker: <https://docs.aws.amazon.com/emulator/latest/userguide/getting-started-docker.html>
- Verificação de pacote: <https://docs.aws.amazon.com/emulator/latest/userguide/getting-started-linux.html>

O manifesto e o arquivo de scores possuem identificadores próprios. Antes de usar um resultado individual como evidência, a tarefa de validação deverá confirmar que o identificador do teste existe em ambos e registrar o resultado correspondente. Não se presume que todo o manifesto consultado tenha sido executado na release apenas porque as datas são próximas.

## 5. Semântica obrigatória da matriz

| Coluna | Significado |
|---|---|
| **M — Manifesto** | A operação aparece no campo `operations` de pelo menos um teste no manifesto consultado. Isso inclui possíveis chamadas de setup/teardown e não prova que a operação seja o comportamento principal do teste. |
| **C — Contrato local** | Um teste do projeto executou o fluxo relevante contra a baseline fixada, incluindo cenários negativos. Atualmente apenas STS está **aprovado**; as demais integrações estão **pendentes**. |
| **R — AWS real** | O comportamento relevante foi validado em AWS real efêmera, com aprovação e teardown. Atualmente nenhuma validação foi executada. |

Classificações adicionais permitidas durante atualizações:

- `ausente`: operação não encontrada no manifesto; exige contrato próprio e comparação com AWS real antes de confiar no fluxo.
- `falha publicada`: teste diretamente relacionado apresenta divergência na release; o fluxo fica bloqueado até análise específica.
- `não aplicável`: comportamento fora da capacidade do emulador, com validação real obrigatória.

A presença `M=sim` não autoriza sozinha apply/destroy Terraform. O teste precisa exercitar os atributos e o ciclo de vida usados pelo projeto.

## 6. Contexto dos scores publicados

Os números abaixo agrupam unidades que referenciam cada serviço, inclusive testes multisserviço. Eles não são taxa de sucesso das operações da matriz nem garantia de compatibilidade.

| Serviço | Pass | Fail | Skipped | Total |
|---|---:|---:|---:|---:|
| STS | 293 | 39 | 0 | 332 |
| S3 | 3.393 | 404 | 11 | 3.808 |
| ECR | 447 | 46 | 18 | 511 |
| ECS | 929 | 102 | 32 | 1.063 |
| CloudWatch Logs | 1.566 | 203 | 19 | 1.788 |
| Cognito IdP | 1.414 | 152 | 0 | 1.566 |
| EC2 | 2.172 | 550 | 3 | 2.725 |
| IAM | 1.343 | 197 | 0 | 1.540 |
| AWS Budgets | 42 | 3 | 0 | 45 |
| Resource Groups Tagging API | 77 | 5 | 0 | 82 |

Como existem falhas publicadas em todos os serviços, nenhum fluxo será considerado validado por score agregado.

## 7. Matriz inicial por operação

Todas as operações abaixo foram encontradas no manifesto no commit consultado. Somente `sts:GetCallerIdentity` possui `C=sim`; as demais operações continuam com `C=pendente`. Todas permanecem `R=pendente`. As finalidades representam uso previsto, não código já implementado.

### 7.1 STS

| Operação | Finalidade prevista | M | C | R |
|---|---|---|---|---|
| `sts:GetCallerIdentity` | Preflight obrigatório e confirmação da conta `000000000000`. | sim | sim | pendente |

**Evidência local:** `tests/contract/test_sts.py` executou cenário positivo e rejeição de credenciais inválidas na baseline `1.0.1111`; `test contract` também executou o preflight e limpou o estado. Isso não valida autorização IAM na AWS real.

### 7.2 S3

| Operação | Finalidade prevista | M |
|---|---|---|
| `s3:CreateBucket` | Criar bucket privado de imagens no ambiente emulado. | sim |
| `s3:HeadBucket` | Verificar existência/acesso técnico ao bucket, sem validar política IAM. | sim |
| `s3:DeleteBucket` | Teardown após remoção dos objetos. | sim |
| `s3:PutBucketEncryption` | Configurar criptografia do bucket. | sim |
| `s3:PutPublicAccessBlock` | Bloquear acesso público; não é teste de segurança da policy. | sim |
| `s3:PutBucketOwnershipControls` | Configurar propriedade de objetos quando exigido pelo módulo. | sim |
| `s3:PutBucketTagging` | Aplicar tags obrigatórias. | sim |
| `s3:GetBucketTagging` | Conferir tags no fluxo de infraestrutura. | sim |
| `s3:PutObject` | Upload de imagem e base de URL pré-assinada de escrita. | sim |
| `s3:GetObject` | Leitura de imagem e base de URL pré-assinada de leitura. | sim |
| `s3:HeadObject` | Consultar metadados e existência da imagem. | sim |
| `s3:DeleteObject` | Remover imagem individual. | sim |
| `s3:DeleteObjects` | Esvaziar lote de objetos no teardown. | sim |
| `s3:ListObjectsV2` | Listar imagens e localizar remanescentes. | sim |
| `s3:ListObjectVersions` | Detectar versões remanescentes caso versionamento seja introduzido. | sim |

`generate_presigned_url` é um método local do Boto3, não uma operação AWS separada. Os contratos deverão usar a URL gerada em uma requisição HTTPS real contra o emulador e verificar método, assinatura, expiração, path-style, CA e erros. A validação de segurança e autorização das URLs na AWS real permanece obrigatória.

### 7.3 ECR

| Operação | Finalidade prevista | M |
|---|---|---|
| `ecr:CreateRepository` | Criar repositório privado da aplicação. | sim |
| `ecr:DescribeRepositories` | Consultar configuração e existência. | sim |
| `ecr:DeleteRepository` | Teardown depois de remover imagens. | sim |
| `ecr:GetAuthorizationToken` | Autenticar cliente de registry; token nunca será registrado em logs. | sim |
| `ecr:PutImage` | Publicar manifesto da imagem identificada pelo SHA. | sim |
| `ecr:BatchGetImage` | Verificar manifesto/imagem publicada. | sim |
| `ecr:BatchDeleteImage` | Remover imagens antes do teardown do repositório. | sim |
| `ecr:DescribeImages` | Inspecionar imagens e tags. | sim |
| `ecr:ListImages` | Inventariar remanescentes. | sim |
| `ecr:InitiateLayerUpload` | Iniciar upload de camada pelo fluxo de registry. | sim |
| `ecr:UploadLayerPart` | Enviar camada pelo fluxo de registry. | sim |
| `ecr:CompleteLayerUpload` | Concluir upload de camada. | sim |
| `ecr:PutImageTagMutability` | Configurar imutabilidade de tags quando adotada. | sim |
| `ecr:PutLifecyclePolicy` | Configurar retenção mínima de imagens se aprovada na fatia de infraestrutura. | sim |
| `ecr:GetLifecyclePolicy` | Conferir política de retenção. | sim |
| `ecr:DeleteLifecyclePolicy` | Remover política no ciclo de destruição quando aplicável. | sim |
| `ecr:TagResource` | Aplicar tags obrigatórias. | sim |
| `ecr:UntagResource` | Atualizar tags durante o ciclo de vida. | sim |
| `ecr:ListTagsForResource` | Conferir tags e apoiar inventário. | sim |

A presença das operações de upload no manifesto não comprova compatibilidade do Docker CLI, do protocolo Registry v2 ou de um push completo. Build/push/pull real em ECR e deploy por SHA exigem smoke test na AWS.

### 7.4 ECS

| Operação | Finalidade prevista | M |
|---|---|---|
| `ecs:CreateCluster` | Criar cluster do laboratório. | sim |
| `ecs:DeleteCluster` | Destruir cluster após serviços e tarefas. | sim |
| `ecs:DescribeClusters` | Verificar estado do control plane. | sim |
| `ecs:RegisterTaskDefinition` | Registrar definição da tarefa de laboratório. | sim |
| `ecs:DeregisterTaskDefinition` | Desregistrar revisões no teardown. | sim |
| `ecs:DescribeTaskDefinition` | Conferir revisão e configuração. | sim |
| `ecs:CreateService` | Criar serviço de uma tarefa. | sim |
| `ecs:UpdateService` | Simular atualização rolling no control plane. | sim |
| `ecs:DeleteService` | Remover serviço antes do cluster. | sim |
| `ecs:DescribeServices` | Observar estado desejado do serviço. | sim |
| `ecs:ListTasks` | Inventariar tarefas do control plane. | sim |
| `ecs:DescribeTasks` | Consultar metadados das tarefas. | sim |
| `ecs:StopTask` | Encerrar tarefa emulada no fluxo de teardown. | sim |
| `ecs:TagResource` | Aplicar tags obrigatórias. | sim |
| `ecs:UntagResource` | Atualizar tags durante o ciclo de vida. | sim |
| `ecs:DeleteTaskDefinitions` | Excluir revisões quando essa operação for adotada pelo teardown. | sim |

Mesmo com contratos locais aprovados, o emulador não executa o workload dos containers. Não validará health check da aplicação no Fargate, rede `awsvpc`, IP público, security group real, task role no processo, logs do container, estabilização real ou substituição de tarefas. Esses cenários são `não aplicável` para o emulador e exigem AWS real.

### 7.5 CloudWatch Logs

| Operação | Finalidade prevista | M |
|---|---|---|
| `logs:CreateLogGroup` | Criar grupo de logs da aplicação. | sim |
| `logs:DeleteLogGroup` | Remover grupo no teardown. | sim |
| `logs:DescribeLogGroups` | Consultar retenção, tags e existência. | sim |
| `logs:PutRetentionPolicy` | Configurar retenção mínima, inicialmente um dia. | sim |
| `logs:TagResource` | Aplicar tags obrigatórias. | sim |
| `logs:UntagResource` | Atualizar tags durante o ciclo de vida. | sim |
| `logs:CreateLogStream` | Criar stream em contratos de ingestão. | sim |
| `logs:PutLogEvents` | Enviar eventos em contrato local; não prova funcionamento do driver ECS. | sim |
| `logs:DescribeLogStreams` | Inventariar streams. | sim |
| `logs:GetLogEvents` | Ler eventos no contrato local. | sim |
| `logs:FilterLogEvents` | Consultar eventos por padrão no contrato local. | sim |

Somente a AWS real poderá validar emissão pelo container, configuração do driver `awslogs`, task role e retenção efetiva no laboratório.

### 7.6 Cognito Identity Provider

| Operação | Finalidade prevista | M |
|---|---|---|
| `cognito-idp:CreateUserPool` | Criar user pool administrativo. | sim |
| `cognito-idp:DescribeUserPool` | Consultar configuração do pool. | sim |
| `cognito-idp:UpdateUserPool` | Ajustar configuração prevista na fatia de autenticação. | sim |
| `cognito-idp:DeleteUserPool` | Destruir pool e recursos associados na ordem correta. | sim |
| `cognito-idp:CreateUserPoolClient` | Criar cliente OIDC da aplicação. | sim |
| `cognito-idp:DescribeUserPoolClient` | Conferir callback, fluxos e configuração do cliente. | sim |
| `cognito-idp:UpdateUserPoolClient` | Atualizar cliente após decisão do spike. | sim |
| `cognito-idp:DeleteUserPoolClient` | Remover cliente no teardown. | sim |
| `cognito-idp:CreateUserPoolDomain` | Criar domínio do Hosted UI se essa opção for aprovada. | sim |
| `cognito-idp:DescribeUserPoolDomain` | Consultar domínio do Hosted UI. | sim |
| `cognito-idp:DeleteUserPoolDomain` | Remover domínio antes do pool. | sim |
| `cognito-idp:AdminCreateUser` | Criar usuário administrativo descartável. | sim |
| `cognito-idp:AdminSetUserPassword` | Definir senha temporária/descartável sem registrá-la em logs. | sim |
| `cognito-idp:AdminGetUser` | Consultar usuário de teste. | sim |
| `cognito-idp:AdminDeleteUser` | Remover usuário no teardown. | sim |
| `cognito-idp:CreateGroup` | Criar grupo administrativo previsto. | sim |
| `cognito-idp:AdminAddUserToGroup` | Associar usuário ao grupo administrativo. | sim |
| `cognito-idp:ListUsersInGroup` | Verificar associação administrativa. | sim |
| `cognito-idp:GetSigningCertificate` | Consultar certificado de assinatura quando usado pelo cliente SDK. | sim |

Discovery OIDC, `authorize`, `token`, `userInfo`, JWKS, redirect do Hosted UI e validação de ID token são fluxos HTTP, não ficam demonstrados pela presença das operações SDK acima. Antes da autenticação, um spike na AWS real deverá validar callback com o endpoint temporário e requisitos HTTPS. ALB, domínio ou outros recursos não serão adicionados sem nova decisão e aprovação.

### 7.7 Terraform inicial — S3, ECR e CloudWatch Logs

Esta submatriz cobre a composição definida em `specs/004-infra-local-inicial/spec.md`, com provider `hashicorp/aws` `6.22.0`. As operações abaixo foram encontradas no manifesto fixado (`M=sim`), exceto `s3:GetBucketReplicationConfiguration`, explicitamente marcada `M=ausente`. O contrato Terraform local está `C=sim` para o ciclo implementado em 2026-12-21, incluindo apply, refresh/plan, destroy e verificação de ausência; a operação ausente tem somente esse contrato próprio e não valida replicação. Todas permanecem `R=pendente`.

| Operação | Finalidade no provider/módulo |
|---|---|
| `sts:GetCallerIdentity` | Validação das credenciais temporárias e da conta pelo provider. |
| `s3:CreateBucket` | Criar o bucket de imagens. |
| `s3:HeadBucket` | Ler existência do bucket no refresh. |
| `s3:GetBucketLocation` | Ler a região do bucket no refresh. |
| `s3:GetBucketPolicy` | Ler policy ausente/configurada no refresh do recurso de bucket. |
| `s3:GetBucketCors` | Ler CORS ausente/configurado no refresh. |
| `s3:GetBucketWebsite` | Ler configuração de website ausente/configurada no refresh. |
| `s3:GetBucketAccelerateConfiguration` | Ler aceleração ausente/configurada no refresh. |
| `s3:GetBucketRequestPayment` | Ler pagamento pelo solicitante no refresh. |
| `s3:GetBucketLogging` | Ler logging ausente/configurado no refresh. |
| `s3:GetBucketLifecycleConfiguration` | Ler lifecycle ausente/configurado no refresh. |
| `s3:GetBucketReplicationConfiguration` (`M=ausente`) | Ler replicação ausente/configurada; o contrato local cobre somente a resposta aceita pelo provider, sem validar replicação real. |
| `s3:GetObjectLockConfiguration` | Ler object lock ausente/configurado no refresh. |
| `s3:GetBucketAcl` | Ler o estado de ACL do recurso de bucket quando acionado pelo provider. |
| `s3:GetBucketVersioning` | Ler o estado de versionamento no refresh, sem habilitá-lo nesta fatia. |
| `s3:DeleteBucket` | Destruir o bucket vazio. |
| `s3:PutBucketEncryption` | Configurar SSE-S3 `AES256`. |
| `s3:GetBucketEncryption` | Ler a criptografia no refresh. |
| `s3:DeleteBucketEncryption` | Remover a configuração explícita antes do bucket. |
| `s3:PutPublicAccessBlock` | Configurar os quatro bloqueios de acesso público. |
| `s3:GetPublicAccessBlock` | Ler os bloqueios no refresh. |
| `s3:DeletePublicAccessBlock` | Remover a configuração antes do bucket. |
| `s3:PutBucketOwnershipControls` | Configurar `BucketOwnerEnforced`. |
| `s3:GetBucketOwnershipControls` | Ler ownership controls no refresh. |
| `s3:DeleteBucketOwnershipControls` | Remover a configuração antes do bucket. |
| `s3:PutBucketTagging` | Aplicar as tags obrigatórias. |
| `s3:GetBucketTagging` | Ler as tags no refresh. |
| `ecr:CreateRepository` | Criar repositório privado, scan on push, criptografia e imutabilidade. |
| `ecr:DescribeRepositories` | Ler os atributos do repositório no refresh. |
| `ecr:DeleteRepository` | Destruir o repositório vazio. |
| `ecr:PutImageTagMutability` | Aplicar ou atualizar imutabilidade quando exigido pelo provider. |
| `ecr:PutLifecyclePolicy` | Configurar retenção máxima de dez imagens. |
| `ecr:GetLifecyclePolicy` | Ler a política no refresh. |
| `ecr:DeleteLifecyclePolicy` | Remover a política antes do repositório. |
| `ecr:TagResource` | Aplicar tags obrigatórias quando não enviadas na criação. |
| `ecr:UntagResource` | Remover tags em atualizações. |
| `ecr:ListTagsForResource` | Ler tags no refresh. |
| `logs:CreateLogGroup` | Criar o grupo de logs. |
| `logs:DescribeLogGroups` | Ler grupo e retenção no refresh. |
| `logs:DeleteLogGroup` | Destruir o grupo. |
| `logs:PutRetentionPolicy` | Configurar retenção de um dia. |
| `logs:TagResource` | Aplicar tags obrigatórias quando não enviadas na criação. |
| `logs:UntagResource` | Remover tags em atualizações. |
| `logs:ListTagsForResource` | Ler tags pelo ARN no provider atual. |
| `logs:ListTagsLogGroup` | Ler tags pelo nome em caminhos de compatibilidade do provider. |

Evidências publicadas diretamente relevantes na baseline, com resultado individual `pass`:

- `cloudwatch__dynamodb__ecr__events__iam__logs__s3__secretsmanager__sns__sqs__ssm.provider-refresh-discipline-23-resource-types`;
- `ecr.create-describe-delete-repository`, `ecr.lifecycle-policy-round-trip` e `ecr.tag-resource-and-untag`;
- `logs.create-log-group-visible-in-describe` e `logs.tag-resource-arn-then-list`;
- `s3.bucket-encryption-config-lifecycle` e `s3.public-access-block`.

A ausência de versionamento configurado não impede a leitura `GetBucketVersioning` pelo provider. As operações de objetos, imagens e eventos não integram este fluxo. Um trace usado para conferir operações adicionais do provider deverá permanecer temporário e não poderá expor credenciais; qualquer nova operação deverá ser adicionada a esta submatriz antes da alteração do módulo.

### 7.8 Terraform — Rede do laboratório (`network`, EC2/VPC)

Esta submatriz cobre o módulo `network` definido em `specs/005-infra-modulos-laboratorio/spec.md`, com provider `hashicorp/aws` `6.22.0`. NAT Gateway, ALB/NLB, VPC Endpoints pagos e Route 53 permanecem excluídos. Todas as operações abaixo constam no manifesto fixado (`M=sim`); o ciclo Terraform local (apply, refresh/plan sem drift, destroy e verificação de ausência) foi concluído com sucesso em 2026-12-22 (`C=sim` para as operações exercitadas em `tests/contract/aws_emulator_matrix.json`), e `R=pendente`.

| Operação | Finalidade no provider/módulo | M |
|---|---|---|
| `ec2:CreateVpc` | Criar a VPC isolada do laboratório. | sim |
| `ec2:DescribeVpcs` | Ler atributos da VPC no refresh e verificação de ausência. | sim |
| `ec2:DescribeVpcAttribute` | Ler `enableDnsSupport` e `enableDnsHostnames` no refresh. | sim |
| `ec2:ModifyVpcAttribute` | Habilitar suporte e hostnames DNS na VPC. | sim |
| `ec2:DeleteVpc` | Destruir a VPC no teardown. | sim |
| `ec2:CreateSubnet` | Criar a subnet pública única do laboratório. | sim |
| `ec2:DescribeSubnets` | Ler atributos da subnet no refresh e verificação de ausência. | sim |
| `ec2:ModifySubnetAttribute` | Confirmar `map_public_ip_on_launch = false` quando acionado. | sim |
| `ec2:DeleteSubnet` | Destruir a subnet no teardown. | sim |
| `ec2:CreateInternetGateway` | Criar o Internet Gateway do laboratório. | sim |
| `ec2:DescribeInternetGateways` | Ler estado e associação do IGW no refresh. | sim |
| `ec2:AttachInternetGateway` | Anexar o IGW à VPC do laboratório. | sim |
| `ec2:DetachInternetGateway` | Desanexar o IGW antes da destruição. | sim |
| `ec2:DeleteInternetGateway` | Destruir o IGW no teardown. | sim |
| `ec2:CreateRouteTable` | Criar a tabela de rotas pública. | sim |
| `ec2:DescribeRouteTables` | Ler tabela, rotas e associações no refresh. | sim |
| `ec2:CreateRoute` | Criar rota padrão `0.0.0.0/0` para o IGW. | sim |
| `ec2:DeleteRoute` | Remover rota padrão no teardown. | sim |
| `ec2:AssociateRouteTable` | Associar a subnet pública à tabela de rotas. | sim |
| `ec2:DisassociateRouteTable` | Desassociar a subnet pública no teardown. | sim |
| `ec2:DeleteRouteTable` | Destruir a tabela de rotas no teardown. | sim |
| `ec2:CreateSecurityGroup` | Criar o security group da aplicação restrito ao CIDR do operador. | sim |
| `ec2:DescribeSecurityGroups` | Ler security groups (incluindo default SG) no refresh. | sim |
| `ec2:DescribeSecurityGroupRules` | Ler regras ingress/egress no refresh. | sim |
| `ec2:AuthorizeSecurityGroupIngress` | Autorizar TCP na porta da aplicação exclusivamente para o CIDR do operador. | sim |
| `ec2:RevokeSecurityGroupIngress` | Revogar ingress no teardown ou restrição do default SG. | sim |
| `ec2:AuthorizeSecurityGroupEgress` | Autorizar egress restrito (HTTPS 443 e DNS VPC 53). | sim |
| `ec2:RevokeSecurityGroupEgress` | Revogar egress no teardown ou restrição do default SG. | sim |
| `ec2:ModifySecurityGroupRules` | Atualizar descrição ou atributos de regra quando acionado. | sim |
| `ec2:DeleteSecurityGroup` | Destruir o security group da aplicação no teardown. | sim |
| `ec2:CreateTags` | Aplicar tags obrigatórias e `Name` nos recursos EC2/VPC. | sim |
| `ec2:DeleteTags` | Remover tags em atualizações. | sim |
| `ec2:DescribeTags` | Consultar tags quando acionado pelo provider. | sim |
| `ec2:DescribeNetworkInterfaces` | Verificar ausência de ENIs presas no teardown real. | sim |

Evidências publicadas relevantes na baseline (presentes no manifesto e com `outcome=pass` em `scores.json.gz`):

- `ec2.delete-vpc-with-attached-igw-dependency-violation-rejected`;
- `ec2.delete-vpc-with-subnet-fails-dependency-violation`;
- `ec2.route-table-routes-read-back-with-origin-and-state-beside-the-local-routes`;
- `ec2.deleted-security-group-rejects-every-rule-mutation`;
- `ec2.asgssh-subnet-map-public-ip-on-launch-defaults-false-and-round-trips`;
- `ec2.delete-tags-removes-tag`.

Ressalva publicada: `ec2.op-contract-create-vpc` falha na baseline `1.0.1111`; o ciclo real dos recursos da VPC será verificado pelo teste Terraform local, e roteamento/firewall reais exigem AWS real.

### 7.9 Terraform — IAM das tarefas ECS (`ecs_iam`)

Esta submatriz cobre o módulo `ecs_iam` definido em `specs/005-infra-modulos-laboratorio/spec.md`. O emulador testa **somente forma e ciclo de vida Terraform**; nunca valida eficácia de permissões, `PassRole` ou isolamento de segurança. Todas as operações abaixo constam no manifesto (`M=sim`); o ciclo Terraform local foi concluído com sucesso em 2026-12-22 (`C=sim` para as operações exercitadas em `tests/contract/aws_emulator_matrix.json`), e `R=pendente`.

| Operação | Finalidade no provider/módulo | M |
|---|---|---|
| `iam:CreateRole` | Criar `ecsTaskExecutionRole` e `ecsTaskRole`. | sim |
| `iam:GetRole` | Ler roles e trust policies no refresh e verificação de ausência. | sim |
| `iam:UpdateRole` | Atualizar descrição ou atributos da role quando alterado. | sim |
| `iam:UpdateAssumeRolePolicy` | Atualizar trust policy da role quando alterado. | sim |
| `iam:DeleteRole` | Destruir roles no teardown. | sim |
| `iam:TagRole` | Aplicar tags obrigatórias às roles. | sim |
| `iam:UntagRole` | Remover tags em atualizações. | sim |
| `iam:ListRoleTags` | Ler tags das roles no refresh. | sim |
| `iam:ListRolePolicies` | Consultar políticas inline no refresh/destroy do provider. | sim |
| `iam:ListAttachedRolePolicies` | Consultar políticas anexadas no refresh/destroy. | sim |
| `iam:ListInstanceProfilesForRole` | Consultar instance profiles no destroy do provider. | sim |
| `iam:CreatePolicy` | Criar políticas gerenciadas próprias de escopo mínimo (ECR/Logs e S3). | sim |
| `iam:GetPolicy` | Ler metadados da política no refresh. | sim |
| `iam:GetPolicyVersion` | Ler documento JSON da política no refresh. | sim |
| `iam:ListPolicyVersions` | Listar versões da política no refresh/destroy. | sim |
| `iam:DeletePolicy` | Destruir políticas no teardown. | sim |
| `iam:DeletePolicyVersion` | Remover versões não padrão em atualizações. | sim |
| `iam:TagPolicy` | Aplicar tags obrigatórias às políticas. | sim |
| `iam:UntagPolicy` | Remover tags de políticas em atualizações. | sim |
| `iam:ListPolicyTags` | Ler tags das políticas no refresh. | sim |
| `iam:AttachRolePolicy` | Anexar política de escopo mínimo à respectiva role. | sim |
| `iam:DetachRolePolicy` | Desanexar política antes da destruição da role/política. | sim |

Evidências publicadas relevantes na baseline (`manifest=1`, `outcome=pass`):

- `iam.create-get-role`, `iam.delete-role` e `iam.create-role-with-tags`;
- `iam.attach-list-role-policies`;
- `iam.create-get-policy`, `iam.delete-policy` e `iam.policy-tag-lifecycle`.

### 7.10 Terraform — Cluster, Task Definition e Service ECS (`ecs_service`)

Esta submatriz cobre o módulo `ecs_service` definido em `specs/005-infra-modulos-laboratorio/spec.md` (cluster ECS, task definition Fargate `awsvpc` com `app` + sidecar `postgres` e serviço com `desired_count = 1`). O emulador valida apenas o control plane; execução de containers, rede `awsvpc`, `dependsOn`, `awslogs` e estabilização Fargate são `não aplicável` no emulador e exigem AWS real. Todas as operações abaixo constam no manifesto (`M=sim`); o ciclo Terraform local de control plane foi concluído com sucesso em 2026-12-22 (`C=sim` para as operações exercitadas em `tests/contract/aws_emulator_matrix.json`), e `R=pendente`.

| Operação | Finalidade no provider/módulo | M |
|---|---|---|
| `ecs:CreateCluster` | Criar o cluster ECS do laboratório. | sim |
| `ecs:DescribeClusters` | Ler estado e configurações do cluster no refresh. | sim |
| `ecs:UpdateCluster` | Atualizar configurações do cluster quando alterado. | sim |
| `ecs:DeleteCluster` | Destruir o cluster após remoção do serviço. | sim |
| `ecs:RegisterTaskDefinition` | Registrar definição Fargate (`app` + `postgres` sidecar). | sim |
| `ecs:DescribeTaskDefinition` | Ler revisão e definição de containers no refresh. | sim |
| `ecs:DeregisterTaskDefinition` | Desregistrar revisão no teardown. | sim |
| `ecs:DeleteTaskDefinitions` | Remover revisões inativas quando suportado/habilitado. | sim |
| `ecs:CreateService` | Criar serviço Fargate com 1 tarefa e `assign_public_ip = true`. | sim |
| `ecs:DescribeServices` | Ler configuração e estado do serviço no refresh. | sim |
| `ecs:UpdateService` | Atualizar definição de tarefa ou `desired_count` no rolling update. | sim |
| `ecs:DeleteService` | Destruir o serviço antes do cluster. | sim |
| `ecs:ListTasks` | Inventariar tarefas no control plane e pós-teardown. | sim |
| `ecs:DescribeTasks` | Consultar metadados e IP público temporário na AWS real. | sim |
| `ecs:StopTask` | Encerrar tarefa durante teardown quando necessário. | sim |
| `ecs:TagResource` | Aplicar tags obrigatórias em cluster, task definition e serviço. | sim |
| `ecs:UntagResource` | Remover tags em atualizações. | sim |
| `ecs:ListTagsForResource` | Ler tags no refresh. | sim |

Evidências publicadas relevantes na baseline (`manifest=1`, `outcome=pass`):

- `ecs.cluster-lifecycle-active-to-deleted`;
- `ecs.register-taskdef-unicode-tags-round-trip`;
- `ecs.service-create-active-state` e `ecs.service-converges-running-count-to-desired`;
- `ecs.delete-task-definitions-batch-deletes-inactive-revisions-and-reports-the-active-one`.

Ressalva publicada: `ecs.op-contract-createCluster` falha na baseline `1.0.1111` (em cenário que inclui Service Connect / `servicediscovery`, recurso não utilizado por este projeto).

### 7.11 Bootstrap, Backend S3, OIDC do GitHub e AWS Budgets (`infra/bootstrap`)

Esta submatriz cobre a composição `infra/bootstrap/` definida em `specs/005-infra-modulos-laboratorio/spec.md` (bucket S3 de estado remoto com lock nativo S3 sem DynamoDB, provider OIDC do GitHub + role de deploy/destroy com escopo mínimo e orçamento mensal AWS Budgets de US$ 1). Todas as operações abaixo constam no manifesto (`M=sim`); `C=pendente` e `R=pendente`.

| Operação | Finalidade no bootstrap/backend | M |
|---|---|---|
| `s3:CreateBucket` / `s3:HeadBucket` / `s3:DeleteBucket` | Ciclo de vida do bucket privado de estado Terraform. | sim |
| `s3:PutBucketEncryption` / `s3:GetBucketEncryption` / `s3:DeleteBucketEncryption` | Criptografia SSE-S3 `AES256` e bloqueio de SSE-C no bucket de estado. | sim |
| `s3:PutPublicAccessBlock` / `s3:GetPublicAccessBlock` / `s3:DeletePublicAccessBlock` | Quatro bloqueios de acesso público no bucket de estado. | sim |
| `s3:PutBucketOwnershipControls` / `s3:GetBucketOwnershipControls` / `s3:DeleteBucketOwnershipControls` | `BucketOwnerEnforced` no bucket de estado. | sim |
| `s3:PutBucketTagging` / `s3:GetBucketTagging` | Tags obrigatórias no bucket de estado. | sim |
| `s3:PutObject` / `s3:GetObject` / `s3:DeleteObject` / `s3:ListObjectsV2` | Leitura, gravação e lock nativo (`.tflock`) do backend S3 na AWS real. | sim |
| `iam:CreateOpenIDConnectProvider` | Criar o provedor OIDC `https://token.actions.githubusercontent.com`. | sim |
| `iam:GetOpenIDConnectProvider` | Ler o provedor OIDC no refresh e verificação de ausência. | sim |
| `iam:UpdateOpenIDConnectProviderThumbprint` | Atualizar thumbprints OIDC quando alterado. | sim |
| `iam:AddClientIDToOpenIDConnectProvider` / `iam:RemoveClientIDFromOpenIDConnectProvider` | Gerenciar audiência `sts.amazonaws.com` do provedor OIDC. | sim |
| `iam:TagOpenIDConnectProvider` / `iam:UntagOpenIDConnectProvider` / `iam:ListOpenIDConnectProviderTags` | Gerenciar tags obrigatórias do provedor OIDC. | sim |
| `iam:DeleteOpenIDConnectProvider` | Remover o provedor OIDC no `destroy-all`. | sim |
| `iam:CreateRole` / `iam:GetRole` / `iam:DeleteRole` / `iam:TagRole` / `iam:ListRoleTags` | Ciclo de vida da role OIDC do GitHub Actions. | sim |
| `iam:CreatePolicy` / `iam:GetPolicy` / `iam:GetPolicyVersion` / `iam:ListPolicyVersions` / `iam:DeletePolicy` / `iam:AttachRolePolicy` / `iam:DetachRolePolicy` | Política de escopo mínimo do deploy/destroy do laboratório. | sim |
| `budgets:CreateBudget` | Criar orçamento mensal de US$ 1 com notificações configuradas. | sim |
| `budgets:DescribeBudget` | Ler orçamento no refresh e verificação de ausência. | sim |
| `budgets:UpdateBudget` | Atualizar limite ou configuração do orçamento. | sim |
| `budgets:DeleteBudget` | Remover o orçamento no `destroy-all`. | sim |
| `budgets:DescribeNotificationsForBudget` / `budgets:DescribeSubscribersForNotification` | Ler notificações e assinantes no refresh do provider. | sim |
| `budgets:CreateNotification` / `budgets:DeleteNotification` | Gerenciar alertas de custo do orçamento. | sim |
| `budgets:TagResource` / `budgets:UntagResource` / `budgets:ListTagsForResource` | Gerenciar tags obrigatórias no recurso de orçamento. | sim |

Evidências publicadas relevantes na baseline (`manifest=1`, `outcome=pass`):

- `iam.e2e-oidc-client-id-federation-workflow`, `iam.oidc-provider-tag-lifecycle` e `iam.oidc-thumbprint-list-order-round-trip`;
- `budgets.create-describe-budget-fields-roundtrip`, `budgets.create-notification-and-subscriber-roundtrip`, `budgets.delete-budget-removes-resource` e `budgets.tag-resource-and-list-tags-roundtrip`.

Ressalva publicada: `iam.op-contract-create-openid-connect-provider` e `iam.get-open-id-connect-provider-contract` falham na baseline `1.0.1111`; além disso, a troca real de token JWT do GitHub OIDC (`sts:AssumeRoleWithWebIdentity`) e a eficácia da trust policy e permissões IAM exigem validação exclusivamente na AWS real. O orçamento AWS Budgets apenas envia alertas e não bloqueia gastos.

### 7.12 Resource Groups Tagging API (verificação pós-teardown)

Esta submatriz cobre a verificação de recursos remanescentes por tags (`Project=catalog`, `Environment=lab`) prevista em `docs/plano-mestre.md` §15.3. Todas as operações abaixo constam no manifesto (`M=sim`); `C=pendente` e `R=pendente`.

| Operação | Finalidade no teardown | M |
|---|---|---|
| `resourcegroupstaggingapi:GetResources` | Listar quaisquer recursos etiquetados do projeto após `destroy-app` ou `destroy-all`. | sim |
| `resourcegroupstaggingapi:GetTagKeys` | Conferir chaves de tags presentes na conta/região durante diagnóstico. | sim |
| `resourcegroupstaggingapi:GetTagValues` | Conferir valores da tag `Project` durante diagnóstico. | sim |

Evidências publicadas relevantes na baseline (`manifest=1`, `outcome=pass`):

- `resourcegroupstaggingapi.tag-filter-finds-resources-across-two-services`;
- `resourcegroupstaggingapi.resource-type-filter-narrows-tag-query`.

## 8. Matrizes pendentes por fatia

Antes da implementação correspondente, esta especificação deverá ser estendida com operações e atributos de:

- **CloudWatch Metrics/Alarms:** métricas customizadas e alarmes efetivamente criados na Fase 8 (Observabilidade e hardening).

A matriz de Cognito (§7.6) já está inventariada, mas qualquer implementação de autenticação administrativa permanece bloqueada pelo spike OIDC/callback/HTTPS na AWS real. Uma fatia que use operação ainda não listada estará com a especificação incompleta e não deverá iniciar implementação.

## 9. Regras de contrato local

0. A versão fixada emite certificado apenas para `localhost`, `127.0.0.1` e `::1`, sem configuração documentada para SAN personalizada ([limitação acompanhada na issue aws/aws-emulator#23](https://github.com/aws/aws-emulator/issues/23)). O preflight pode compartilhar o namespace de rede do emulador e usar loopback; contratos da aplicação em containers separados continuam bloqueados até existir uma solução TLS explícita que preserve verificação e SigV4.
1. Cada execução usará emulador novo, estado em memória limpo, SigV4, CA e credenciais temporárias.
2. O preflight exigirá `sts:GetCallerIdentity` com conta `000000000000` antes de qualquer outro teste.
3. Variáveis capazes de fornecer credenciais reais serão removidas e endpoints AWS reais serão bloqueados pela rede de teste.
4. Todo fluxo terá cenários positivos e negativos, com erros esperados da AWS, não expectativas derivadas de bugs observados no emulador.
5. Chamadas de setup/teardown não serão apresentadas como prova de comportamento principal sem inspeção do teste de fidelidade.
6. Contratos do projeto registrarão versão do emulador, operação, cenário e resultado, sem tokens ou credenciais.
7. O teardown local removerá recursos criados e o emulador, mesmo após falha.
8. Testes locais não afirmarão compatibilidade Terraform, segurança IAM ou comportamento de runtime ECS sem evidência específica.

## 10. Critérios de aceite

| ID | Critério | Evidência exigida |
|---|---|---|
| CA-AWS-001 | Baseline reproduzível | Build reporta `1.0.1111` e commit esperado; assinatura válida conforme spec 001. |
| CA-AWS-002 | Preflight isolado | STS retorna `000000000000`, SigV4 está ativo e nenhuma credencial real está presente. |
| CA-AWS-003 | Rastreabilidade | Toda integração lista operação, finalidade, M, C e R antes da implementação. |
| CA-AWS-004 | Ausência de cobertura | Operação ausente é marcada e exige contrato próprio e comparação real aprovada; score agregado não a desbloqueia. |
| CA-AWS-005 | Contratos S3 | Upload, leitura, metadados, listagem, exclusão, URLs pré-assinadas e erros passam em emulador limpo. |
| CA-AWS-006 | Contratos ECR | Ciclo de repositório, tags e operações de imagem usadas pelo projeto passam; push Docker real permanece pendente de AWS. |
| CA-AWS-007 | Control plane ECS | Ciclo de cluster, definição e serviço passa sem declarar validação de Fargate/runtime. |
| CA-AWS-008 | Logs | Ciclo de grupo, retenção, ingestão e leitura passa sem declarar validação do driver ECS/IAM. |
| CA-AWS-009 | Cognito | Ciclo de pool/cliente/usuário/grupo passa; spike OIDC real e decisão HTTPS são registrados separadamente. |
| CA-AWS-010 | Erros negativos | Cada integração testa recursos inexistentes, entradas inválidas e falhas relevantes ao fluxo. |
| CA-AWS-011 | Cleanup | Falhas induzidas não deixam containers, volumes ou estado emulado da execução. |
| CA-AWS-012 | Limites preservados | Relatórios não marcam IAM, rede, Fargate, logs ECS ou OIDC real como validados pelo emulador. |
| CA-AWS-013 | Upgrade controlado | Mudança de versão atualiza fontes/matriz e repete contratos antes da adoção. |
| CA-AWS-014 | AWS real | Qualquer execução real registra aprovação, conta, região, custo estimado, resultado e teardown; nenhuma ocorreu nesta etapa. |

## 11. Segurança, observabilidade, custo e teardown

- **Segurança:** pacote assinado, SigV4 obrigatório, telemetria desabilitada, credenciais somente temporárias e nenhum token em logs. O emulador não é evidência de segurança.
- **Observabilidade:** resultados devem correlacionar operação e cenário por identificador de teste; segredos e dados sensíveis serão redigidos.
- **Custo:** o emulador não adiciona cobrança e esta etapa não cria recursos AWS. Não se afirma custo zero para futuras execuções reais.
- **Teardown local:** estado em memória desaparece ao encerrar; volumes temporários são removidos pelo comando canônico.
- **Teardown real:** toda futura validação terá destroy garantido e busca de remanescentes em ECS, ECR, S3, Logs, Cognito, IAM, rede e demais serviços usados.

## 12. Rollback e atualização

A reversão consiste em fixar novamente a baseline anterior e reconstruir a imagem, sem preservar estado emulado. Upgrade exigirá revisão das release notes, nova consulta ao manifesto/scores, atualização desta matriz e repetição dos contratos. Como correções de segurança são publicadas apenas na release mais recente, permanecer em versão antiga será decisão explícita e temporária, com risco registrado.
