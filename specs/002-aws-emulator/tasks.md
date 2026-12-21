# Tarefas 002 — AWS Emulator e matriz de cobertura

A pesquisa documental inicial, o contrato local de STS e o ciclo Terraform dos recursos S3, ECR e CloudWatch Logs da spec 004 estão concluídos. Nenhum teste em AWS real foi executado; os contratos desses serviços pela aplicação e os demais contratos continuam pendentes.

## 1. Baseline e automação da matriz

- [x] **T001 — Fixar baseline e fontes.** Registrar release `v1.0.1111`, commit do emulador, commit do manifesto e fontes oficiais. **Evidência:** seção 4 de `spec.md`.
- [x] **T002 — Inventariar operações iniciais.** Confirmar presença no manifesto para STS, S3, ECR, ECS, Logs e Cognito e registrar scores somente como contexto. **Evidência:** seções 6 e 7 de `spec.md`; todos os contratos continuam pendentes.
- [ ] **T003 — Criar consultor de fidelidade em container.** Automatizar correspondência exata de operações, IDs, testes, steps e resultados por release, sem toolchain no host. **Verificação:** casos de operação presente, ausente, multisserviço, teste com falha e ID sem score.
- [x] **T004 — Criar representação estruturada da matriz.** Derivar dados consumíveis pelos testes sem perder vínculo com esta spec. **Evidência:** `tests/contract/aws_emulator_matrix.json` registra baseline, módulos, operações, propósito, evidências publicadas e estados local/real separados para STS e para os recursos S3, ECR e Logs da spec 004. Testes estruturais rejeitam baseline divergente, resultado local inválido, finalidade ausente e módulo fora da allowlist.
- [ ] **T005 — Completar matrizes de infraestrutura.** Antes dos módulos correspondentes, inventariar EC2/VPC, IAM, CloudWatch Metrics/Alarms, Budgets, Resource Groups Tagging API e backend/bootstrap. **Verificação:** nenhuma operação do provider fica fora da matriz.

## 2. Execução isolada

- [x] **T006 — Implementar preflight.** Validar versão/commit, health HTTPS, CA, SigV4 e `sts:GetCallerIdentity` na conta `000000000000`. **Evidência:** CA-AWS-001/002 aprovados em duas execuções reais da spec 001 T014; autenticação inválida foi rejeitada e o certificado foi verificado via CA temporária. A limitação de SAN e o uso de loopback exclusivamente no preflight estão registrados na seção 9; nenhum contrato da aplicação foi antecipado.
- [x] **T007 — Bloquear AWS real nos testes locais.** Aplicar allowlist de ambiente, endpoint obrigatório, rede interna e remoção de credenciais externas. **Evidência:** teste de endpoint externo falha antes de executar `curl` ou `aws`, inclusive sob `--network none`; testes automatizados confirmam que nenhuma ferramenta é chamada. A rede de teste é interna e a configuração não propaga credenciais externas, conforme spec 001 T009/T013/T014. Nenhum segredo apareceu nos logs.
- [x] **T008 — Garantir estado limpo e teardown.** Criar emulador e volumes novos por execução, com cleanup após sucesso, falha e interrupção. **Evidência:** `test contract` usa projeto e volumes novos, com traps de saída e sinais. O contrato STS passou e falhas reais de permissão/asserção exercitaram cleanup; inspeções não encontraram containers, redes ou volumes da execução. CA-AWS-011 aprovado para o fluxo de contrato implementado.

## 3. Contratos por integração

- [ ] **T009 — Implementar contratos S3.** Cobrir ciclo de bucket/objetos, URLs pré-assinadas e erros relevantes usando atributos da futura fatia de imagens. **Verificação:** CA-AWS-005/010; nenhuma afirmação de segurança IAM.
- [ ] **T010 — Implementar contratos ECR.** Cobrir repositório, tags e imagens usados pelo projeto, mantendo Docker push/pull real como validação separada. **Verificação:** CA-AWS-006/010 e ausência de tokens nos logs.
- [ ] **T011 — Implementar contratos ECS de control plane.** Cobrir cluster, task definitions, services, tags e ordem de teardown. **Verificação:** CA-AWS-007/010; relatório explicita que runtime Fargate não foi validado.
- [ ] **T012 — Implementar contratos CloudWatch Logs.** Cobrir grupo, retenção, streams, ingestão, leitura, filtros e erros. **Verificação:** CA-AWS-008/010; nenhuma inferência sobre o driver ECS.
- [ ] **T013 — Implementar contratos Cognito IdP.** Depois da especificação de autenticação, cobrir pool, cliente, domínio, usuários, grupos e erros. **Verificação:** parte local de CA-AWS-009/010, sem marcar callback OIDC como validado.
- [ ] **T014 — Executar spike OIDC/Cognito real.** Após aprovação explícita, validar discovery, authorize, callback, token e JWKS no endpoint temporário; apresentar trade-off se HTTPS exigir recursos adicionais. **Verificação:** decisão registrada e teardown completo antes da implementação da autenticação.

## 4. Terraform, CI e atualização

- [x] **T015 — Vincular módulos Terraform à matriz.** Registrar operações e atributos do provider e habilitar apply/destroy local somente para fluxos comprovados. **Evidência:** a spec 004 e `tests/contract/aws_emulator_matrix.json` classificam as operações dos módulos `image_bucket`, `app_repository` e `app_log_group`. Em 2026-12-21, `infra test` concluiu STS na conta `000000000000`, apply de sete recursos, refresh/plan com `No changes`, destroy dos sete recursos e consultas sem remanescentes em S3, ECR e Logs. O runner rejeita endpoints externos, mantém estado fora do checkout e executa destroy em trap. Push/pull ECR, objetos S3, ingestão de logs, IAM e ECS continuam fora dessa evidência; todos os estados reais permanecem `pendente`.
- [ ] **T016 — Integrar contratos ao CI local.** Usar as imagens e os comandos da spec 001, sem OIDC ou credenciais AWS. **Verificação:** pipeline reproduz preflight, contratos e cleanup; nenhuma chamada real.
- [ ] **T017 — Criar rotina de upgrade.** Atualizar versão, commit, manifesto, scores e matriz; revisar release notes e repetir contratos. **Verificação:** CA-AWS-013 e risco de segurança de versões antigas registrado.
- [ ] **T018 — Planejar smoke tests reais e teardown.** Derivar cenários exclusivos de ECR, ECS/Fargate, IAM, S3, Cognito, Logs, rede e remanescentes nas specs correspondentes. **Verificação:** CA-AWS-014 somente após execução aprovada; até lá todos permanecem `R=pendente`.

## 5. Aceite documental desta etapa

- [x] **T019 — Preservar limites e evidências.** Não converter presença no manifesto ou score agregado em aprovação de fluxo, segurança ou runtime. **Evidência:** seções 5, 6, 7, 9 e 10 de `spec.md`.
- [ ] **T020 — Revisar a matriz antes do walking skeleton AWS.** Confirmar que todas as operações necessárias à infraestrutura inicial foram adicionadas e classificadas. **Revisão parcial concluída:** a spec 004 e a representação estruturada cobrem todas as operações usadas pelos módulos S3, ECR e CloudWatch Logs implementados, com refresh e destroy locais verificados. T005 e as matrizes de IAM, rede, ECS, Cognito, métricas, alarmes, Budgets e backend/bootstrap continuam pendentes antes do walking skeleton AWS; nenhum estado real deixou de ser `pendente`.
