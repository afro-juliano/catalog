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

vpcs=$(aws ec2 describe-vpcs \
    --filters Name=tag:Name,Values=catalog-local-vpc \
    --query "Vpcs[].VpcId" \
    --output text)
case "$vpcs" in
    ""|None) ;;
    *)
        printf 'Erro: VPC local permanece após o destroy.\n' >&2
        exit 1
        ;;
esac

security_groups=$(aws ec2 describe-security-groups \
    --filters Name=group-name,Values=catalog-local-app-sg \
    --query "SecurityGroups[].GroupId" \
    --output text)
case "$security_groups" in
    ""|None) ;;
    *)
        printf 'Erro: security group local permanece após o destroy.\n' >&2
        exit 1
        ;;
esac

for role_name in catalog-local-ecs-execution-role catalog-local-ecs-task-role; do
    if aws iam get-role --role-name "$role_name" >/dev/null 2>&1; then
        printf 'Erro: role IAM local %s permanece após o destroy.\n' "$role_name" >&2
        exit 1
    else
        role_status=$?
    fi
    if [ "$role_status" -ne 254 ]; then
        printf 'Erro: falha ao verificar ausência da role IAM %s (status %s).\n' "$role_name" "$role_status" >&2
        exit 1
    fi
done

active_clusters=$(aws ecs describe-clusters \
    --clusters catalog-local-cluster \
    --query "clusters[?status=='ACTIVE'].clusterName" \
    --output text)
case "$active_clusters" in
    ""|None) ;;
    *)
        printf 'Erro: cluster ECS local permanece ativo após o destroy.\n' >&2
        exit 1
        ;;
esac

printf 'S3, ECR, CloudWatch Logs, EC2/VPC, IAM e ECS sem recursos remanescentes do teste.\n'
