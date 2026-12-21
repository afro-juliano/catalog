# Tarefas 004 — Infraestrutura Terraform inicial local

A implementação seguiu a ordem abaixo e recebeu evidências de execução real em containers em 2026-12-21.

- [x] **T001 — Fixar provider e mirror offline.** Imagem Terraform com AWS provider `6.22.0`, locks versionados e mirror local. **Evidência:** build e `infra validate` instalaram o provider pelo filesystem mirror nos dois ambientes, sem egress durante init/validate.
- [x] **T002 — Criar módulos iniciais.** Bucket de imagens, repositório ECR e grupo de logs com tags, atributos e outputs da spec. **Evidência:** fmt, validate e testes estruturais aprovados.
- [x] **T003 — Compor ambientes local e AWS.** Os mesmos três módulos são reutilizados sem backend real; endpoints e credenciais temporárias existem somente no local. **Evidência:** endpoint loopback validado no runner e credenciais externas removidas do ambiente de teste.
- [x] **T004 — Estruturar e validar a matriz.** `tests/contract/aws_emulator_matrix.json` registra baseline, operações, finalidades, evidências publicadas e estados local/real separados. **Evidência:** testes rejeitam divergências, resultado local inválido e módulos fora da allowlist.
- [x] **T005 — Implementar `infra test`.** Preflight, init, validate, apply, plan sem drift, destroy em trap e verificação de ausência. **Evidência:** sete recursos aplicados, `No changes`, sete destruídos e nenhum remanescente S3/ECR/Logs; testes induzem falhas e verificam cleanup e preservação de status.
- [x] **T006 — Integrar automação.** Setup/build/clean/lint/scan incluem a imagem Terraform; o workflow possui job local `infra`. **Evidência:** 91 testes unitários aprovados, incluindo dispatcher, scan e workflow.
- [x] **T007 — Executar aceite local.** `infra fmt`, `infra validate`, `infra test`, 91 testes unitários, 2 contratos STS, lint, typecheck e scan passaram em containers. **Evidência:** Mypy aprovou 27 arquivos; scan terminou com código zero e Checkov reportou 15 checks Terraform e 294 Dockerfile sem falhas. Nenhum comportamento AWS real foi afirmado.
- [x] **T008 — Atualizar documentação e evidências.** Comandos, módulos, resultados e limites registrados em AGENTS, README, plano mestre e specs 001/002/004. **Evidência:** T023 concluída no escopo suportado; demais matrizes e validações reais continuam pendentes.
