#!/bin/sh
set -eu

if [ "${AWS_ENDPOINT_URL:-}" != "https://127.0.0.1:9297" ]; then
    printf 'Preflight recusado: endpoint deve ser o AWS Emulator local.\n' >&2
    exit 1
fi

for required_file in "$AWS_CA_BUNDLE" "$AWS_CONFIG_FILE" "$AWS_SHARED_CREDENTIALS_FILE"; do
    if [ ! -s "$required_file" ]; then
        printf 'Preflight recusado: arquivo temporário ausente ou vazio.\n' >&2
        exit 1
    fi
done

curl --silent --show-error --fail \
    --cacert "$AWS_CA_BUNDLE" \
    --connect-timeout 2 \
    --max-time 10 \
    "$AWS_ENDPOINT_URL/__admin/health" >/dev/null

if AWS_ACCESS_KEY_ID=invalid \
    AWS_SECRET_ACCESS_KEY=invalid \
    AWS_SESSION_TOKEN='' \
    AWS_CONFIG_FILE=/dev/null \
    AWS_SHARED_CREDENTIALS_FILE=/dev/null \
    aws sts get-caller-identity --output text >/dev/null 2>&1; then
    printf 'Preflight recusado: o endpoint aceitou credenciais inválidas.\n' >&2
    exit 1
fi

account=$(aws sts get-caller-identity --query Account --output text)
if [ "$account" != "000000000000" ]; then
    printf 'Preflight recusado: conta STS inesperada.\n' >&2
    exit 1
fi

printf 'AWS Emulator saudável; SigV4 ativo; STS conta %s.\n' "$account"
