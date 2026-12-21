#!/bin/sh
set -eu

if [ "${AWS_ENDPOINT_URL:-}" != "https://127.0.0.1:9297" ]; then
    printf 'Erro: endpoint deve ser o AWS Emulator local em loopback.\n' >&2
    exit 1
fi

if aws s3api head-bucket --bucket catalog-local-images >/dev/null 2>&1; then
    printf 'Erro: bucket local permanece após o destroy.\n' >&2
    exit 1
else
    bucket_status=$?
fi
if [ "$bucket_status" -ne 254 ]; then
    printf 'Erro: falha ao verificar ausência do bucket local (status %s).\n' "$bucket_status" >&2
    exit 1
fi

if aws ecr describe-repositories --repository-names catalog-local/app >/dev/null 2>&1; then
    printf 'Erro: repositório ECR local permanece após o destroy.\n' >&2
    exit 1
else
    repository_status=$?
fi
if [ "$repository_status" -ne 254 ]; then
    printf 'Erro: falha ao verificar ausência do repositório local (status %s).\n' "$repository_status" >&2
    exit 1
fi

log_groups=$(aws logs describe-log-groups \
    --log-group-name-prefix /catalog/local/app \
    --query "logGroups[?logGroupName=='/catalog/local/app'].logGroupName" \
    --output text)
case "$log_groups" in
    ""|None) ;;
    *)
        printf 'Erro: grupo de logs local permanece após o destroy.\n' >&2
        exit 1
        ;;
esac

printf 'S3, ECR e CloudWatch Logs sem recursos remanescentes do teste.\n'
