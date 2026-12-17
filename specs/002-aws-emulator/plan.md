# Plano técnico 002 — AWS Emulator e matriz de cobertura

## 1. Estratégia

Transformar a matriz em um gate de engenharia, sem gerar falsa confiança a partir de scores agregados. A especificação Markdown é a fonte normativa; uma representação legível por testes poderá ser derivada durante a implementação para impedir operações não inventariadas.

A sequência será:

1. Manter baseline, fontes e inventário por operação.
2. Automatizar a consulta de manifesto e scores em container.
3. Implementar preflight e isolamento.
4. Criar contratos por integração, somente quando a respectiva fatia for especificada.
5. Validar na AWS real apenas comportamentos exigidos e com aprovação explícita.
6. Repetir a análise em todo upgrade.

## 2. Representação e rastreabilidade

Na implementação, criar uma representação estruturada em `tests/contract/`, associada a esta spec, com:

- serviço e nome exato da operação usados pelo Boto3/manifesto;
- finalidade e fatia consumidora;
- identificadores e caminhos dos testes de fidelidade relevantes;
- indicação se a operação aparece em setup, tarefa ou teardown, quando disponível;
- resultado da release para o teste específico, sem inferir resultado por serviço;
- contratos locais e cenários negativos associados;
- evidência AWS real separada, contendo data, conta, região e teardown;
- limitações e decisão de desbloqueio.

A representação não duplicará segredos nem conterá credenciais. Divergência entre código e matriz bloqueará o pipeline de contrato.

## 3. Consulta de fidelidade

Uma ferramenta executada em container deverá:

1. Baixar o manifesto em commit fixado.
2. Selecionar cada operação por correspondência exata, inclusive em testes multisserviço.
3. Listar os testes que a referenciam e inspecionar seu papel no fluxo.
4. Baixar `scores.json.gz` da mesma baseline do emulador.
5. Relacionar `check_id`/`fixture_id` a `unitId` quando houver resultado correspondente.
6. Para testes wire, examinar os steps e não somente o resultado final.
7. Informar operações ausentes, resultados divergentes e ausência de evidência direta.

A saída será um relatório de análise, não um veredito automático de compatibilidade. Revisão humana continuará necessária para atributos Terraform e fluxos compostos.

## 4. Contratos locais por serviço

### STS

- Validar health HTTPS, CA e assinatura SigV4.
- Exigir conta e ARN do emulador.
- Testar credencial inválida/ausente sem desabilitar autenticação.

### S3

- Exercitar ciclo de bucket e objetos com os mesmos atributos do módulo Terraform.
- Testar upload/leitura por SDK e por URL pré-assinada HTTPS.
- Testar bucket/objeto inexistente, expiração/assinatura inválida e listagem vazia.
- Testar esvaziamento antes de `DeleteBucket` e versões somente se versionamento for introduzido.
- Não usar `PutPublicAccessBlock` ou resposta `AccessDenied` como prova de segurança IAM.

### ECR

- Exercitar repositório, tags, manifesto e remoção de imagens com operações suportadas.
- Testar repositório/imagem inexistente e conflitos de criação.
- Tratar token de autorização como segredo.
- Separar contrato da API de teste de Docker Registry; push/pull completo exigirá evidência específica e, inicialmente, AWS real.

### ECS

- Exercitar somente control plane: cluster, task definition, service e tags.
- Testar recursos inexistentes, transições inválidas e ordem de teardown.
- Não aguardar saúde de aplicação nem declarar estabilização Fargate com base no emulador.

### CloudWatch Logs

- Exercitar grupo, retenção, stream, ingestão, leitura e filtro.
- Testar grupo/stream inexistente, conflito de criação e paginação quando usada.
- Não concluir que o driver `awslogs` do ECS funciona a partir de `PutLogEvents` via SDK.

### Cognito IdP

- Exercitar pool, cliente, domínio, usuário e grupo somente após a fatia de autenticação definir os atributos.
- Testar recursos inexistentes, duplicidade e parâmetros inválidos relevantes.
- Manter senhas e tokens fora de logs e artefatos.
- Executar spike OIDC real antes de implementar callback; endpoints HTTP não serão inferidos do contrato SDK.

## 5. Terraform

Para cada módulo, registrar as operações efetivamente chamadas pelo provider e os atributos lidos/criados/atualizados/destruídos. O teste local executará apply, refresh/plan e destroy em estado limpo somente quando essas operações e atributos tiverem cobertura específica ou contrato próprio suficiente.

Um apply bem-sucedido no emulador não será evidência de segurança, comportamento de rede, execução de tarefa ou compatibilidade integral do provider.

## 6. AWS real

A matriz separará os seguintes smoke tests, todos dependentes de aprovação prévia:

- ECR: autenticação, push por SHA, pull pelo ECS e limpeza de imagens.
- ECS/Fargate: tarefa real, `awsvpc`, IP público, security group, health, rolling e logs.
- IAM: task role e permissões mínimas por testes positivos e negativos.
- S3: URLs pré-assinadas e bloqueio de acesso indevido.
- Cognito: discovery, authorize, callback, token, JWKS e logout, incluindo decisão HTTPS.
- CloudWatch: entrega de logs, retenção, métricas e alarmes.
- Teardown: destroy garantido e busca de remanescentes por tags e serviços.

Cada execução identificará conta, região, escopo, estimativa de custo e caminho de teardown antes do apply.

## 7. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| Operação presente apenas em setup | Inspecionar teste e steps; criar contrato direto. |
| Teste geral falha por operação não relacionada | Analisar detalhe/step antes de classificar a operação. |
| Manifesto e scores de snapshots diferentes | Registrar commits e relacionar IDs; não presumir equivalência. |
| Upgrade altera comportamento esperado | Fixar versão, revisar notas e repetir contratos antes da adoção. |
| Teste local chama AWS real | Rede sem egress, endpoint obrigatório, credenciais removidas e preflight STS. |
| Falsa evidência de segurança | Marcar IAM/resource policies como validáveis somente na AWS real. |
| Teardown esquecido após falha | Cleanup garantido localmente e workflow real separado com execução sempre. |

## 8. Rollback

Não há estado duradouro no emulador. Reverter baseline exige reconstruir a imagem e repetir preflight/contratos. Qualquer rollback em AWS real pertence à fatia de infraestrutura e exige aprovação, sem presumir que destroy local produz efeito remoto.
