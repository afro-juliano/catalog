# Plano técnico 004 — Infraestrutura Terraform inicial local

## 1. Incrementos

1. Fixar provider e preparar a imagem Terraform com mirror local.
2. Criar módulos pequenos com variáveis, validações e outputs explícitos.
3. Compor ambientes local e AWS sem duplicar recursos.
4. Representar e validar a allowlist de operações da spec 002.
5. Implementar runner temporário de apply/plan/destroy e verificação por AWS CLI.
6. Integrar build, clean, lint, scan e workflow ao novo componente.
7. Executar o ciclo real no emulador e registrar evidências e limites.

## 2. Provider e builds

`containers/terraform/Dockerfile` usará a imagem já fixada em `containers/versions.env` e aplicará os upgrades de segurança Alpine disponíveis no build. Um config mínimo com `hashicorp/aws = 6.22.0` e seu lock alimentarão `terraform providers mirror /opt/terraform/providers` durante o build. Esse é o único momento com acesso ao registry e aos repositórios de pacotes.

Os comandos de validação e teste usarão `TF_CLI_CONFIG_FILE` com `filesystem_mirror` e exclusão da instalação direta para esse provider. A imagem será incluída em `setup`, `build`, `clean`, Hadolint e no escopo de scans aplicável.

## 3. Módulos

Cada módulo terá `main.tf`, `variables.tf` e `outputs.tf`. Variáveis de tags usarão validação dos quatro campos obrigatórios. Nomes serão fornecidos pelo ambiente, evitando descoberta implícita ou fontes externas.

O ambiente local usará nomes determinísticos porque cada execução recebe emulador novo:

- bucket `catalog-local-images`;
- repositório `catalog-local/app`;
- grupo `/catalog/local/app`.

O ambiente AWS receberá prefixo e tags por variáveis, mas não terá backend nem comando de execução nesta fatia.

## 4. Runner e estado

`scripts/lib/infra-test.sh` será executado dentro do container Terraform. Ele copiará todo `infra/` para `/tmp`, preservando referências relativas aos módulos. Um trap de `EXIT` executará destroy e preservará o código original; traps de sinais encerrarão com os códigos usados pelo restante do projeto.

O fluxo principal termina após o plan idempotente, delegando destroy ao trap. Assim, erros de init/validate/apply/plan passam pelo mesmo caminho de destruição. O diretório temporário será removido ao final.

`scripts/lib/infra-verify-absent.sh` será executado pelo container AWS CLI no namespace do emulador. Erros de serviço esperados terão status distinguido de falhas de transporte; Logs será consultado por nome e deverá retornar vazio.

## 5. Testes estruturais

- Verificar versões, locks, mirror e ausência de endpoints reais no ambiente local.
- Verificar módulos, atributos, tags, retenção, imutabilidade e composição dos dois ambientes.
- Validar a matriz JSON contra baseline e módulos permitidos.
- Testar ordem do dispatcher, mirror offline, destroy em trap e ausência de estado no checkout.
- Induzir falha no runner e no Compose para verificar preservação de status e cleanup.
- Confirmar rejeição de endpoint externo antes de invocar Terraform.

## 6. CI e documentação

Um job `infra` executará `./scripts/catalog infra test` com projeto Compose próprio e `clean --yes` em `always()`. Não haverá OIDC, permissões extras ou credenciais AWS.

Após evidência local, atualizar spec 001/T023, spec 002/T015 e T020 para os recursos cobertos, comandos canônicos e README. Outras operações e recursos permanecerão pendentes.

## 7. Riscos

| Risco | Mitigação |
|---|---|
| Provider tenta baixar plugins na rede interna | Mirror no build e `TF_CLI_CONFIG_FILE` com `filesystem_mirror` e exclusão da instalação direta. |
| Certificado sem SAN do serviço | Namespace de rede compartilhado somente no cliente Terraform e endpoint loopback com CA. |
| Destroy não executa após falha | Trap no runner e cleanup Compose independente. |
| Arquivos de estado sujam o checkout | Workspace somente leitura e cópia temporária. |
| Provider chama operação fora da matriz | Revisar trace temporário sem publicá-lo, ampliar a spec antes de prosseguir ou remover o atributo que a origina. |
| Falsa evidência de AWS real | Manter R=pendente e documentar limites de IAM, registry e ECS. |

## 8. Verificação final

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

A execução deverá terminar sem recursos Compose temporários, arquivos Terraform gerados no checkout ou recursos AWS reais.
