# Especificação 001 — Base de containers e comandos canônicos

- **Status:** fundação, walking skeleton e `infra test` restrito concluídos localmente; execução do novo job `infra` no Actions pendente de push autorizado
- **Fase:** 2 — Base de containers
- **Referências:** `docs/plano-mestre.md`, `AGENTS.md`, `specs/002-aws-emulator/spec.md`
- **Última revisão:** 2026-12-21

## 1. Objetivo

Definir uma base reproduzível para desenvolvimento, testes, qualidade estática, segurança e validação de infraestrutura. A stack continuará exigindo no host Docker Engine, Docker Compose v2 e um shell POSIX; o sandbox opcional do agente exigirá adicionalmente Podman rootless e Dev Container CLI. Todos os toolchains e testes do projeto executarão em containers, com as mesmas imagens e definições no ambiente local e no GitHub Actions.

Esta fatia especifica a interface operacional e os invariantes do ambiente. Ela não implementa o walking skeleton da aplicação nem provisiona recursos AWS reais.

## 2. Escopo

- Imagem multi-stage da aplicação Python, com usuário não-root e gerenciamento por `uv`.
- Imagem do AWS Emulator oficial construída pelo projeto, em versão fixada e com assinatura verificada.
- Containers de PostgreSQL, AWS CLI, Terraform, Playwright, Prometheus, Grafana e scanners.
- Docker Compose com perfis `dev`, `test`, `aws-local`, `observability` e `infra-local`.
- Dev Container em `.devcontainer/devcontainer.json` para isolar o agente em sandbox não privilegiado com Podman rootless.
- Redes, volumes, health checks, limites e regras de isolamento.
- Interface canônica `./scripts/catalog`, implementada em shell POSIX e delegando o toolchain aos containers.
- Comandos para preparação, execução, testes, lint, typecheck, migrations, seeds, Terraform, build, scan e limpeza.
- Reutilização das mesmas definições no GitHub Actions.
- Estratégia de limpeza local e destruição do estado emulado.

## 3. Fora do escopo

- Implementação de páginas, API de produtos, autenticação ou regras de negócio.
- Definição completa do modelo de dados, migrations e seeds de domínio.
- Deploy ou destroy de recursos AWS reais.
- Node.js, SPA, Testcontainers, LocalStack ou containers privilegiados.
- Montagem de sockets Docker/Podman ou de `~/.aws` no sandbox e nos containers de teste.
- Execução de scanners, Python, `uv`, Terraform, AWS CLI ou Playwright diretamente no host.
- Dashboards e alertas definitivos de observabilidade.

## 4. Decisões de arquitetura local

### 4.1 Componentes

| Componente | Decisão | Perfil |
|---|---|---|
| Aplicação | Python 3.12, FastAPI, Uvicorn, imagem multi-stage e execução não-root | `dev`, `test` |
| Dependências Python | `uv sync --frozen`, lock versionado e cache em volume de build | `dev`, `test` |
| PostgreSQL | PostgreSQL 17, patch e digest fixados; sem porta publicada por padrão | `dev`, `test` |
| AWS Emulator | `v1.0.1111`, pacote RPM por arquitetura, assinatura GPG verificada | `aws-local`, `test` |
| AWS CLI | Imagem e versão fixadas; sem credenciais do host | `aws-local`, `test` |
| Terraform | Imagem e versão fixadas; backend e endpoints somente por configuração | `infra-local`, `test` |
| Playwright | Browsers e dependências dentro da imagem; sem download durante os testes | `test` |
| Prometheus/Grafana | Imagens fixadas; configuração versionada; sem serviços gerenciados | `observability` |
| Scanners | `pip-audit`, Bandit e scanners de imagem/IaC em containers | `test` |

As versões exatas e os digests estão em `containers/versions.env`; a identidade do pacote do emulador está em `containers/aws-emulator/versions.env`. Tags mutáveis como `latest` são proibidas.

#### Baseline de imagens — T003

Baseline verificada nos registros oficiais em 2026-12-16. Os digests abaixo identificam os índices multiarquitetura, não manifests específicos de uma arquitetura. Todas as imagens suportam `linux/amd64` e `linux/arm64`.

| Componente | Versão/tag | Digest do índice |
|---|---|---|
| Devcontainer | `ubuntu-24.04` | `sha256:d94c97dd9cacf183d0a6fd12a8e87b526e9e928307674ae9c94139139c0c6eae` |
| Python | `3.12.16-slim-bookworm` | `sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64` |
| PostgreSQL | `17.12-bookworm` | `sha256:d37cf83f425854e3332fe14def56d7f1562ee512fe7b7888b9754e3b62d32a85` |
| Amazon Linux Minimal | `2023.12.20261209.0-minimal` | `sha256:9cddb4769c6ef84fc913e64b14bc1986b92e9bf2854d9bdcd18b6015b2cdf8fb` |
| AWS Emulator | `1.0.1111`, commit `7d0260587a02c6a9e6674cc59cf5a1d07cc170dc` | imagem construída na T007 |
| AWS CLI | `2.44.1` | `sha256:376715c9991e3370ee6580edaf4eaf488a4d9a04274b35bd9db76771f9e0d959` |
| uv | `0.13.16` | `sha256:492bbd8e3e2c99944a4c1d7b27710e89394d969552b744997797029223094c09` |
| uv + Python para locks | `0.13.16-python3.12-trixie-slim` | `sha256:800b0e35c89139d0bcc60289a709a4a0c0377fee2420f54f6ed6d1ec769783e2` |
| Terraform | `1.17.3` | `sha256:6d6999dfef9c3b8c2e2b34bd13cd8c5f856b17565933d505c62add4893891a0f` |
| Playwright Python | `v1.65.3-noble` | `sha256:480ed4660a817474a498c4d4f8cd58871a6d4354e57aa048d8ed53c3f2cc17f6` |
| Prometheus | `v3.17.0` | `sha256:a6f2ddb4d32d78318cb4b13444db5bc15121785be19b74599ae1067a9a20761c` |
| Grafana | `13.4.0` | `sha256:0dcf4655bb133fe9f477dadc16c89b28d3da234b4598221ea693c391ac0d68b2` |
| Trivy | `0.77.0` | `sha256:6c905f47039ccead7e05e9c452b9a880e02d5a410d7eb6b70fa71fd9f7f54a36` |
| Checkov | `3.4.15` | `sha256:acd111fb24e3d81856817aa2fbd113f39f0d40fcc895fb7670e5421731a053bc` |
| ShellCheck | `v0.12.0` | `sha256:58f379f5dc85dd049c9795f66706745f7cf9c8638f5149f4a5b87c0d42de4149` |
| Hadolint | `v2.16.1` | `sha256:e34c5043282e5d76212d5aff8e0cf002fb9348d6ccf19bd487b4a4675a16ff6d` |

Política de imagens e atualização:

1. Toda imagem externa usa tag completa e digest no formato `nome:tag@sha256:...`; o digest é a referência normativa e a tag preserva legibilidade.
2. Builds multiarquitetura usam o digest do índice. A aplicação e o emulador suportam `linux/amd64` e `linux/arm64`; os pacotes RPM correspondem a `x86_64` e `aarch64`, respectivamente.
3. `latest`, tags flutuantes sem versão e referências somente por tag são proibidas. Tags de família já fixadas por digest, como `ubuntu-24.04`, só permanecem até a próxima revisão deliberada da imagem.
4. Nenhum processo automático atualiza versões ou resolve a release mais recente durante build, setup ou teste.
5. Upgrades são explícitos e atualizam juntos os arquivos de versão, esta baseline, locks e testes. O emulador também exige revisão da matriz da spec 002.
6. As dependências Python, incluindo Ruff, Mypy, pip-audit e Bandit, serão fixadas no `uv.lock` na T004; não haverá uma segunda fonte independente de versões.
7. Trivy e Checkov são as imagens iniciais de scanners de imagem/filesystem e IaC. ShellCheck e Hadolint validam scripts e Dockerfiles.

Fontes oficiais da baseline: [Python](https://hub.docker.com/_/python), [PostgreSQL](https://hub.docker.com/_/postgres), [Amazon Linux](https://gallery.ecr.aws/amazonlinux/amazonlinux), [AWS Emulator](https://github.com/aws/aws-emulator/releases/tag/v1.0.1111), [AWS CLI](https://hub.docker.com/r/amazon/aws-cli), [uv](https://github.com/astral-sh/uv/releases/tag/0.13.16), [Terraform](https://github.com/hashicorp/terraform/releases/tag/v1.17.3), [Playwright Python](https://github.com/microsoft/playwright-python/releases/tag/v1.65.3), [Prometheus](https://github.com/prometheus/prometheus/releases/tag/v3.17.0), [Grafana](https://github.com/grafana/grafana/releases/tag/v13.4.0), [Trivy](https://github.com/aquasecurity/trivy/releases/tag/v0.77.0), [Checkov](https://github.com/bridgecrewio/checkov/releases/tag/3.4.15), [ShellCheck](https://github.com/koalaman/shellcheck/releases/tag/v0.12.0) e [Hadolint](https://github.com/hadolint/hadolint/releases/tag/v2.16.1).

### 4.2 Arquivos previstos

```text
.devcontainer/devcontainer.json
compose.yaml
compose.test.yaml
containers/versions.env
containers/app/Dockerfile
containers/aws-emulator/Dockerfile
containers/aws-emulator/versions.env
containers/playwright/Dockerfile
scripts/catalog
scripts/lib/
```

Arquivos adicionais de configuração poderão ser criados quando exigidos por Playwright, Prometheus, Grafana ou scanners. Overrides locais contendo segredos não serão versionados.

### 4.3 Sandbox do agente

- `.devcontainer/devcontainer.json` definirá o ambiente isolado de trabalho do agente, usando `mcr.microsoft.com/devcontainers/base:ubuntu-24.04` fixado pelo digest multiarquitetura `sha256:d94c97dd9cacf183d0a6fd12a8e87b526e9e928307674ae9c94139139c0c6eae`.
- A Dev Container CLI usará o executável Podman por `--docker-path podman`, sem exigir socket. A stack de aplicação/testes continuará usando Docker Compose, com imagens, redes, volumes e cleanup independentes.
- No modo Podman, a CLI adicionará `--userns=keep-id`, preservando o UID/GID do operador no workspace. `updateRemoteUserUID` será `false` para evitar remapeamento redundante. O agente executará como usuário Linux `vscode` — apenas um identificador já existente na imagem, sem instalar ou exigir VS Code — e sem privilégios no host.
- Somente o checkout será montado, em `/workspaces/catalog`, com escrita necessária para edição. Não haverá mounts adicionais do home, `~/.aws`, sockets ou outros diretórios do host.
- O sandbox terá modo não privilegiado, todas as capabilities removidas, `no-new-privileges`, limite de 512 PIDs e 4 GiB de memória.
- Não haverá portas encaminhadas, Features, lifecycle scripts de instalação ou propagação de variáveis AWS do host. Credenciais AWS serão esvaziadas e metadata EC2 será desabilitado no container.
- Sem sockets ou daemon interno, comandos Docker/Podman ficarão indisponíveis dentro do sandbox. A CLI no host poderá gerenciar somente o devcontainer Podman; o agente não controlará a stack Docker.
- Docker-in-Docker ou Podman-in-Podman privilegiado é proibido. Uma futura execução da stack pelo agente exigirá solução rootless ou remota isolada, previamente especificada e aprovada; nenhum fallback instalará toolchain no host.

Comandos validados para o sandbox, executados no host a partir da raiz do projeto:

```sh
devcontainer up --docker-path podman --workspace-folder .
devcontainer exec --docker-path podman --workspace-folder . <comando>
```

A CLI `0.92.0` adiciona `label=disable` automaticamente no modo Podman. No host validado, seccomp permaneceu ativo e todas as capabilities efetivas ficaram zeradas. Em hosts com SELinux, essa opção deverá ser revista antes do uso; o aceite atual não comprova confinamento SELinux.

### 4.4 Execução e isolamento

- O projeto usará um nome Compose explícito para desenvolvimento e nomes isolados por execução de teste.
- Testes de integração, contrato e e2e usarão estado novo e redes exclusivas.
- As redes de teste serão internas e sem egress após a preparação das imagens. Downloads ocorrerão somente em build/setup.
- Somente aplicação, AWS Emulator, Prometheus e Grafana poderão publicar portas, sempre em `127.0.0.1`.
- PostgreSQL e demais dependências serão acessíveis apenas pela rede Compose.
- O AWS Emulator usará `EMULATOR_BIND_ADDRESS=0.0.0.0` dentro do container e publicação local `127.0.0.1:9297:9297`.
- O AWS Emulator terá limite de memória de 2 GiB, sem swap adicional, alinhado à orientação oficial.
- Containers terão `no-new-privileges`, capabilities removidas por padrão e usuário não-root quando a imagem suportar.
- Nenhum container terá acesso a `/var/run/docker.sock`, credenciais do host ou diretórios sensíveis fora do checkout.
- Bind mounts de código serão permitidos somente no perfil de desenvolvimento. Testes usarão conteúdo copiado para a imagem ou mounts somente leitura explicitamente necessários.
- Volumes de credenciais e CA do emulador serão próprios, temporários e compartilhados somente com os containers que precisam deles.
- O preflight `aws-cli` compartilhará o namespace de rede do emulador e usará `https://127.0.0.1:9297`, cujo nome está no certificado gerado. Esse modo é restrito ao preflight: não compartilha credenciais além do volume temporário nem resolve o acesso da aplicação ou do PostgreSQL em outra rede.
- A versão `1.0.1111` gera o certificado somente para `localhost`, `127.0.0.1` e `::1`, sem opção documentada de SAN personalizada. A futura integração da aplicação deverá resolver essa limitação antes dos contratos, sem desativar verificação TLS ou autenticação SigV4.
- Cada execução de teste preservará seu código de saída e removerá containers, redes e volumes temporários, inclusive após falha ou interrupção.

## 5. Interface canônica

Os comandos abaixo são o contrato da interface. Os comandos dependentes do walking skeleton ou de módulos Terraform ainda não estão disponíveis e informam essa condição explicitamente. Nenhum comando realizará chamadas à AWS real.

| Comando | Resultado obrigatório |
|---|---|
| `./scripts/catalog setup` | Constrói/baixa imagens fixadas e prepara caches sem instalar nada no host. |
| `./scripts/catalog up` | Inicia o ambiente local saudável, incluindo aplicação, PostgreSQL, AWS Emulator e observabilidade. |
| `./scripts/catalog down` | Encerra containers e redes do ambiente de desenvolvimento, preservando volumes nomeados. |
| `./scripts/catalog ps` | Mostra o estado dos serviços do projeto. |
| `./scripts/catalog logs [serviço]` | Exibe logs sem incluir arquivos de credenciais ou segredos. |
| `./scripts/catalog aws-check` | Verifica health, SigV4 e STS com conta `000000000000`. |
| `./scripts/catalog test unit` | Executa testes unitários sem PostgreSQL ou AWS Emulator. |
| `./scripts/catalog test integration` | Executa PostgreSQL novo, migrations e testes de integração. |
| `./scripts/catalog test contract` | Executa emulador novo, preflight e testes positivos e negativos de contrato. |
| `./scripts/catalog test e2e` | Executa aplicação e dependências novas com Playwright em container. |
| `./scripts/catalog test all` | Executa os quatro níveis locais na ordem unit, integration, contract e e2e. |
| `./scripts/catalog lint` | Executa Ruff e demais linters definidos pelo projeto. |
| `./scripts/catalog typecheck` | Executa Mypy no código e testes configurados. |
| `./scripts/catalog migrate` | Aplica migrations Alembic no banco do ambiente local. |
| `./scripts/catalog seed` | Recria os dados iniciais de forma idempotente no ambiente local. |
| `./scripts/catalog infra fmt` | Executa `terraform fmt -check -recursive` em container. |
| `./scripts/catalog infra validate` | Executa init apropriado e `terraform validate`, sem credenciais reais. |
| `./scripts/catalog infra test` | Executa somente fluxos apply/destroy cuja cobertura esteja comprovada na spec 002. |
| `./scripts/catalog build` | Constrói as imagens versionadas da aplicação e do emulador. |
| `./scripts/catalog scan` | Executa scans de dependências, código, IaC e imagens em containers. |
| `./scripts/catalog clean` | Remove recursos Docker locais do projeto e volumes descartáveis. |

Regras da interface:

1. `test all` significa exclusivamente testes locais e nunca inclui AWS real.
2. `infra test` deverá destruir o estado emulado mesmo quando uma etapa falhar.
3. `clean` listará o escopo e pedirá confirmação em terminal interativo; automação usará `clean --yes`.
4. `down` não apagará o banco de desenvolvimento; `clean` removerá somente volumes identificados como pertencentes ao projeto.
5. `migrate` e `seed` não apagarão dados implicitamente. Reset destrutivo, se necessário, exigirá comando e especificação próprios.
6. Falhas de build, preflight, teste ou cleanup produzirão saída não-zero; falha de cleanup será reportada sem ocultar a falha original.
7. O CI chamará os mesmos entry points ou os mesmos comandos Compose encapsulados por eles, sem toolchain paralelo instalado no runner.
8. A seção de comandos canônicos do `AGENTS.md` somente será atualizada depois que cada comando existir e tiver sido verificado.
9. Os jobs locais do GitHub Actions terão somente `contents: read`, sem `id-token` nem credenciais AWS, e esvaziarão variáveis de credenciais herdadas. Cada job usará projeto Compose próprio e executará `clean --yes` com `if: always()`; ações externas serão fixadas por commit.

## 6. Requisitos de configuração

- `.env.example` conterá somente valores locais não sensíveis e não será usado como fonte de credenciais reais.
- A aplicação receberá endpoint, CA e credenciais temporárias por ambiente, sem ramificações de negócio para emulador.
- A configuração local definirá `AWS_ENDPOINT_URL`, `AWS_SHARED_CREDENTIALS_FILE`, `AWS_CONFIG_FILE`, `AWS_CA_BUNDLE`, `AWS_EC2_METADATA_DISABLED=true`, região e `AWS_DISABLE_HOST_PREFIX_INJECTION=true`.
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` e `AWS_PROFILE` do ambiente externo não serão propagados aos containers locais.
- O ambiente real não definirá `AWS_DISABLE_HOST_PREFIX_INJECTION=true`.
- Credenciais, tokens, senhas e conteúdo dos arquivos temporários do emulador não aparecerão em logs.
- A configuração será validada na inicialização; endpoint AWS ausente nos testes de contrato será falha bloqueante.

## 7. Critérios de aceite

| ID | Cenário | Verificação automatizada |
|---|---|---|
| CA-001 | Checkout limpo em host com Docker e Compose | `setup` conclui sem Python, `uv`, Terraform, AWS CLI ou browsers no host. |
| CA-002 | Build reproduzível | Dois builds com os mesmos arquivos usam versões/digests fixados e não resolvem `latest`. |
| CA-003 | Ambiente local | Após o walking skeleton, `up` disponibiliza aplicação e observabilidade apenas em loopback e todos os health checks ficam saudáveis. |
| CA-004 | Isolamento de credenciais | Inspeção dos containers confirma ausência de `~/.aws`, Docker socket e variáveis AWS reais herdadas. |
| CA-005 | Emulador autenticado | `aws-check` valida CA, SigV4 e `GetCallerIdentity` com conta `000000000000`. |
| CA-006 | Testes unitários isolados | `test unit` passa sem serviços PostgreSQL ou AWS Emulator ativos. |
| CA-007 | Integração limpa | Duas execuções de `test integration` partem de banco novo, aplicam migrations e produzem o mesmo resultado. |
| CA-008 | Contratos positivos e negativos | `test contract` usa emulador novo e verifica respostas e erros das operações previstas na spec 002. |
| CA-009 | E2E em container | `test e2e` executa Playwright sem browser ou Node.js instalado no host. |
| CA-010 | Qualidade estática | `lint` e `typecheck` passam nos mesmos containers usados pelo CI. |
| CA-011 | Terraform local | `infra fmt` e `infra validate` não exigem credenciais AWS reais; fluxos emulados obedecem à matriz. |
| CA-012 | Rede de teste | Após setup, os testes locais concluem com rede interna e sem acesso à internet ou endpoints AWS reais. |
| CA-013 | Cleanup após falha | Um teste induzido a falhar retorna não-zero e não deixa containers, redes ou volumes temporários da execução. |
| CA-014 | Cleanup após sucesso | `down` preserva volumes nomeados; `clean --yes` remove somente recursos locais identificados do projeto. |
| CA-015 | Segurança dos containers | Inspeção confirma usuário não-root onde aplicável, ausência de modo privilegiado e capabilities desnecessárias. |
| CA-016 | Paridade com CI | As definições de imagem e Compose usadas localmente são referenciadas pelos workflows, sem comandos de toolchain divergentes. |
| CA-017 | Scans | `scan` executa dependências, código, IaC e imagens e falha conforme política de severidade versionada. |
| CA-018 | Sem Node.js | O frontend e os testes não introduzem build Node.js; Playwright usa sua distribuição Python em container. |
| CA-019 | Sandbox do agente | A Dev Container CLI abre o devcontainer via Podman rootless com imagem fixada, `keep-id`, usuário não-root, escrita no workspace, somente o checkout montado, nenhuma credencial AWS ou socket, nenhum modo privilegiado e capabilities removidas. |
| CA-020 | Limite e separação do sandbox | Dentro do sandbox não há daemon ou socket Docker/Podman; a stack permanece em Docker Compose e nenhum fallback instala toolchain no host ou ativa containers aninhados privilegiados. |

CA-003, CA-007, CA-009 e partes de `migrate`/`seed` dependem do walking skeleton e serão marcados como bloqueados, não como aprovados, até que essa fatia exista.

## 8. Impactos por camada

### API e dados

- Nenhum endpoint ou modelo de domínio é introduzido nesta fatia.
- PostgreSQL será inicializado por migrations; dados locais são descartáveis.
- Toda futura alteração de schema exigirá migration Alembic.

### Segurança

- Imagens e dependências fixadas, verificação da assinatura do emulador e scans automatizados.
- Nenhuma credencial permanente ou real no ambiente local.
- `scan` falhará em vulnerabilidades `HIGH` ou `CRITICAL`; o Trivy ignorará achados sem correção disponível e somente as exceções temporárias do binário Terraform explicitamente listadas abaixo. `pip-audit` reportará qualquer vulnerabilidade conhecida e Bandit usará severidade alta.
- O Checkov executará todas as regras locais de Terraform e Dockerfile, sem o filtro `HIGH,CRITICAL`: na versão fixada, esse filtro exige API key e, sem ela, seleciona zero regras mesmo com rede. `CKV_DOCKER_2` e `CKV_DOCKER_7` são ignoradas porque a primeira não distingue imagens de jobs nem os health checks de serviços definidos no Compose, e a segunda não resolve os `ARG` cujas referências completas, tags e digests já são obrigatórios e testados estruturalmente. Para a composição inicial da spec 004, o usuário aprovou em 2026-12-21 exceções estritas a `CKV_AWS_158`, `CKV_AWS_338`, `CKV_AWS_136`, `CKV_AWS_18`, `CKV2_AWS_61`, `CKV_AWS_21`, `CKV2_AWS_62`, `CKV_AWS_144` e `CKV_AWS_145`: elas exigiriam KMS com custo fixo, retenção anual incompatível com o laboratório ou recursos explicitamente fora do escopo. O Trivy poderá ignorar somente `AVD-AWS-0132`, equivalente à exigência de KMS no bucket já coberta por `CKV_AWS_145`. Todas as exceções serão explícitas no comando canônico; o `ignorefile` dedicado do Trivy conterá somente esse ID, sem supressão global implícita. Qualquer outro achado falhará o scan e nenhuma exceção se aplica a CVEs.
- O SBOM interno do `pip` 26.x declara `setuptools 70.3.0`, mas a distribuição não contém esse código. O build removerá somente esse componente inexistente do SBOM de terceiro, preservando todos os demais componentes e o `pip` atualizado exigido pelo `pip-audit`. Na imagem Playwright, a correção abrange os SBOMs do ambiente virtual e do pip global; o cache herdado `/root/.cache/virtualenv`, desnecessário aos testes, será removido. As rodas íntegras de `setuptools` usadas pelo virtualenv permanecem intactas. A correção reflete o filesystem final; não haverá exclusão do CVE, arquivo `.trivyignore` ou downgrade vulnerável.
- A imagem Playwright aplicará as atualizações de segurança disponíveis para seus pacotes de sistema durante o build e removerá os índices do APT. Esse passo corrigirá pacotes presentes no filesystem, sem suprimir seus CVEs.
- A imagem Terraform aplicará as atualizações de segurança disponíveis para os pacotes Alpine durante o build. O binário oficial permanecerá na versão `1.17.3`; vulnerabilidades nele embutidas não serão consideradas corrigidas pelo upgrade do sistema. Como não há release upstream posterior corrigida, o usuário aprovou em 2026-12-21 exceções temporárias para `CVE-2026-97044`, `CVE-2026-97048`, `CVE-2026-97049` e `CVE-2026-97053`. Elas ficarão em um ignorefile exclusivo de `catalog-terraform:development`, não se aplicam a outras imagens e serão revistas a cada mudança de imagem ou release e removidas quando o upstream incorporar as correções.
- Bases públicas de vulnerabilidades poderão ser atualizadas somente na fase online dedicada do scan, em containers sem ambiente AWS ou mounts do checkout. Os scans subsequentes usarão cache e rede interna/sem rede.
- O sistema de arquivos final de cada imagem será exportado pelo Docker e transmitido diretamente ao extrator, sem arquivo tar intermediário, em volumes temporários analisados com `trivy rootfs`. Cada rootfs será removido antes da exportação da próxima imagem e o `scan` construirá e analisará as imagens em etapas (removendo somente as imagens locais já escaneadas quando `CI=true`, sem usar `prune`) para limitar o consumo de disco em runners efêmeros. A extração ignora somente os device nodes em `dev/*` (como `dev/null`, `dev/zero`, `dev/random` e `dev/urandom` presentes em exportações rootful) para não conceder `CAP_MKNOD` ao extrator. Essa análise evita reportar arquivos removidos em camadas anteriores e não exclui pacotes presentes no artefato final; nenhum scanner receberá socket Docker/Podman. O extrator, o scanner e o removedor sem rede externa usarão somente a capability `DAC_OVERRIDE`, necessária para manipular e ler arquivos originalmente protegidos ou diretórios somente leitura no Docker rootless, sem modo privilegiado e sem alterar a imagem analisada. O scanner receberá o rootfs somente leitura.
- SigV4 permanece habilitado; `--auth off` é proibido.
- Nenhum bucket, porta ou recurso será exposto publicamente.

### Observabilidade

- Health checks e logs estruturados serão requisitos dos serviços implementados.
- Logs locais não incluirão credenciais temporárias, tokens ou dados sensíveis.
- Prometheus e Grafana locais não implicam custo AWS nem substituem CloudWatch no laboratório real.

### Custo e teardown

- Nenhum recurso AWS real é criado; esta fatia não gera custo AWS.
- `down`, cleanup por execução e `clean` cobrem os recursos Docker da stack; remoção do devcontainer e de seus recursos Podman é independente.
- A existência dos comandos não será tratada como evidência de `destroy-app` ou `destroy-all` na AWS.

## 9. Operações AWS e cobertura

A única operação obrigatória da base local é `sts:GetCallerIdentity`, usada no preflight. As operações de cada integração e seus limites estão em `specs/002-aws-emulator/spec.md`.

O emulador não validará segurança IAM, resource policies, rede `awsvpc`, execução Fargate, task roles, logs de containers nem substituição real de tarefas.

## 10. Estratégia de testes

- Testes estruturais do devcontainer, Compose e scripts: validação de JSON/`read-configuration`, abertura pela CLI com Podman rootless, escrita no workspace, inspeção de mounts, redes, usuários, capabilities e portas.
- Testes unitários: container Python isolado, sem serviços externos.
- Testes de integração: PostgreSQL gerenciado pelo Compose e banco novo por execução.
- Testes de contrato: emulador novo, SigV4, CA e cenários negativos.
- Testes e2e: Playwright Python contra aplicação em containers.
- Infraestrutura: formatação e validação sempre; apply/destroy somente com cobertura específica comprovada.
- Evidências: logs e códigos de saída dos comandos canônicos, sem segredos, anexados ao CI quando houver falha.

## 11. Rollback e destruição

- Rollback da fatia consiste em parar/remover o devcontainer, executar `clean`, remover as definições locais alteradas e reconstruir a partir da revisão anterior.
- Upgrade do emulador ou de imagens exigirá nova revisão de lock/digests e execução completa dos testes locais.
- Nenhuma operação desta fatia toca backend Terraform ou recursos AWS reais.
