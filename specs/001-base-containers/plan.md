# Plano técnico 001 — Base de containers e comandos canônicos

## 1. Estratégia de implementação

Implementar em incrementos verticais, começando por um ambiente mínimo verificável e adicionando ferramentas sem contornar as regras de isolamento. Nenhum incremento instalará dependências do projeto no host.

1. Criar o devcontainer isolado do agente e fixar sua imagem por digest.
2. Fixar versões, digests e política de configuração.
3. Construir a base Python e a imagem do AWS Emulator com assinatura verificada.
4. Criar o Compose de desenvolvimento e os mecanismos de segurança.
5. Criar o wrapper POSIX e os comandos de ciclo de vida.
6. Adicionar perfis isolados para cada nível de teste.
7. Adicionar qualidade, Terraform e scanners.
8. Reutilizar as definições no CI e registrar somente comandos verificados.

## 2. Desenho dos containers

### 2.1 Aplicação Python

A imagem terá estágios de dependências, desenvolvimento/teste e runtime. O lock `uv.lock` será a fonte única de versões Python. O estágio de runtime conterá somente pacotes e arquivos necessários, usuário não-root, diretório de trabalho explícito e entrypoint exec-form.

O estágio de desenvolvimento poderá usar bind mount e reload; o runtime não dependerá do checkout. Playwright ficará em imagem separada para não aumentar a imagem de produção.

### 2.2 AWS Emulator

O Dockerfile seguirá o modelo oficial baseado em Amazon Linux 2023 Minimal, com estas alterações obrigatórias:

- baixar `aws-emulator-1.0.1111-1-<arquitetura>.rpm` e o respectivo `.sig`, sem usar o caminho `latest`;
- suportar `x86_64` e `aarch64` por build argument;
- importar a chave pública AWS e exigir fingerprint `98BC F336 A3BE 53B7 34E9 67C5 2E5B F49B D940 F624` antes da verificação;
- executar `gpg --verify` antes da instalação e falhar o build em qualquer divergência;
- confirmar `aws-emulator -v` com versão e commit esperados;
- executar como UID não-root, com `HOME` próprio;
- definir `EMULATOR_BIND_ADDRESS=0.0.0.0` e `EMULATOR_TELEMETRY=off`;
- manter SigV4 habilitado e nunca usar `--auth off`.

A verificação de segurança da imagem não substituirá a atualização deliberada do emulador, pois a AWS publica correções de segurança somente na release mais recente.

### 2.3 Devcontainer do agente

O arquivo `.devcontainer/devcontainer.json` usará diretamente a imagem base Ubuntu 24.04 fixada por digest multiarquitetura, sem Dockerfile ou Features adicionais neste incremento. O workspace será o único bind mount, localizado em `/workspaces/catalog`.

A Dev Container CLI `0.92.0` usará `--docker-path podman` para executar diretamente o Podman rootless `4.9.3`, sem exigir Docker CLI ou socket. Ao detectar Podman e usuário não-root, a própria CLI adicionará `--userns=keep-id`; portanto, esse argumento não será duplicado em `runArgs`.

Os processos remotos usarão o usuário Linux `vscode`, que é somente um identificador da imagem e não implica uso do VS Code. `updateRemoteUserUID=false` evitará remapeamento redundante, pois `keep-id` preservará UID/GID do operador e permitirá escrita no bind mount como não-root. `privileged=false`, `no-new-privileges`, `--cap-drop=ALL`, limites de PIDs/memória e `shutdownAction=stopContainer` reduzirão o impacto sobre o host. `containerEnv` esvaziará variáveis de credenciais AWS e desabilitará metadata EC2, sem ler `${localEnv:...}` para segredos.

No modo Podman, a CLI também injeta `label=disable`. A validação no host atual confirmou seccomp ativo e capabilities efetivas zeradas, mas não constitui aceite SELinux. Essa opção deverá ser revista em hosts com SELinux antes de adotar o sandbox.

Não serão configurados `initializeCommand`, mounts extras, forwarding de portas ou instalação de toolchain. O devcontainer deliberadamente não terá acesso a sockets ou daemons. A stack de aplicação/testes permanecerá em Docker Compose, com estado e cleanup separados do Podman. Não se utilizará container aninhado privilegiado; execução da stack pelo agente dependerá de decisão técnica separada.

### 2.4 Serviços de apoio

PostgreSQL, AWS CLI, Terraform, Prometheus e Grafana usarão versões e digests explícitos. Scanners e Playwright terão dependências bloqueadas e não baixarão ferramentas durante a execução dos testes. A imagem oficial do Playwright contém os browsers, mas a versão fixada não inclui o pacote Python; `containers/playwright/Dockerfile` instalará o ambiente Python a partir do `uv.lock` durante o build, removerá `uv` da imagem final e executará como UID/GID `10001`.

## 3. Compose, redes e estado

`compose.yaml` definirá os serviços compartilhados e os perfis de desenvolvimento. `compose.test.yaml` adicionará somente os comportamentos de teste: mounts somente leitura quando possível, redes internas, estado descartável e comandos one-shot.

Haverá separação entre:

- estado nomeado de desenvolvimento, preservado por `down`;
- estado temporário de testes, sempre recriado e removido;
- caches de build, que não serão usados como estado funcional;
- volume temporário do emulador, restrito aos clientes AWS da execução.

Health checks aguardarão dependências por condição de saúde, não por sleeps fixos. O emulador será verificado por HTTPS com sua CA e depois por STS.

## 4. Wrapper `./scripts/catalog`

O wrapper será shell POSIX, com `set -eu`, tratamento de `INT`/`TERM`/`EXIT` e funções pequenas em `scripts/lib/`. Ele somente orquestrará Docker/Compose; não conterá lógica de negócio nem instalará ferramentas.

Cada comando de teste criará um identificador de projeto Compose único e exportará a configuração AWS exclusivamente dentro dos containers. Um trap fará cleanup e preservará o status original. O wrapper não imprimirá variáveis, arquivos de credenciais ou comandos contendo segredos.

O script validará disponibilidade de Docker Engine e Compose v2 e falhará com mensagem objetiva antes de alterar o ambiente quando esses requisitos não existirem.

## 5. Configuração AWS local

Um entrypoint de preflight aguardará os arquivos temporários e o health HTTPS do emulador, configurará os clientes e executará `sts get-caller-identity`. A conta diferente de `000000000000`, endpoint ausente ou variável de credencial externa propagada bloqueará os testes.

Os containers de aplicação e testes receberão endpoint e caminhos de CA/credenciais por ambiente. Não haverá `if emulator` no código de domínio. O volume não será montado a partir de `~/.aws` do host.

## 6. Testes e verificações

- **Estruturais:** Compose config, shell syntax, Hadolint ou equivalente, ausência de mounts proibidos e tags mutáveis.
- **Build:** assinatura, arquitetura, usuário, entrypoint e versão do emulador.
- **Unit:** sem rede externa e sem serviços.
- **Integration:** PostgreSQL limpo, health, migrations e repositórios quando existirem.
- **Contract:** preflight, operações da matriz e erros negativos.
- **E2E:** browsers na imagem Playwright, sem download em runtime.
- **Infra:** fmt/validate; apply/destroy apenas para casos habilitados pela matriz.
- **Segurança:** dependências, código Python, IaC e imagens, com políticas de severidade explícitas.

Até o walking skeleton existir, testes dependentes da aplicação serão identificados como bloqueados. Não serão substituídos por stubs que afirmem comportamento ainda inexistente.

## 7. CI

Os workflows usarão os mesmos Dockerfiles, lockfiles, Compose e entry points. Jobs locais não receberão permissão OIDC nem credenciais AWS. A preparação de imagens poderá usar rede; a etapa de testes usará a mesma rede interna definida localmente.

O cleanup será executado com condição de sempre no CI. Recursos AWS reais, deploy e teardown pertencem a workflows futuros e separados.

## 8. Riscos e mitigações

| Risco | Mitigação |
|---|---|
| Arquitetura do pacote divergente | Build argument explícito e teste de `aws-emulator -v`. |
| CA/credenciais geradas após clientes iniciarem | Health e preflight antes dos testes; nenhum segredo fixo. |
| Vazamento de credenciais do host | Allowlist de variáveis e inspeção automatizada de mounts/ambiente. |
| Estado residual entre testes | Projeto Compose único e volumes temporários com cleanup em trap. |
| Score agregado interpretado como compatibilidade | Consumo obrigatório da matriz da spec 002 e contratos do próprio projeto. |
| Comandos documentados antes de existirem | Atualizar `AGENTS.md` somente após verificação de cada comando. |
| Build reproduzível impedir correção de segurança | Upgrades explícitos, revisão de release notes e nova validação completa. |
| Agente escapa do sandbox por socket ou privilégios | Nenhum socket/mount sensível no sandbox, Podman rootless, usuário não-root com `keep-id`, capabilities removidas e testes de inspeção. |
| Agente não consegue executar Compose sem daemon | Manter stack Docker separada e especificar alternativa rootless/remota antes de ampliar o acesso; nunca usar fallback privilegiado. |
| UID do bind mount diverge em Docker/Podman rootless | Usar Podman `--userns=keep-id` e validar escrita sem alterar ownership do checkout. |

## 9. Rollback

Cada incremento será revertível por revisão de arquivos e reconstrução das imagens. `clean` remove os recursos Docker locais. Não há estado ou recurso AWS real a reverter nesta fatia.
