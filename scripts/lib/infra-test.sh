#!/bin/sh
set -eu

if [ "${AWS_ENDPOINT_URL:-}" != "https://127.0.0.1:9297" ]; then
    printf 'Erro: endpoint deve ser o AWS Emulator local em loopback.\n' >&2
    exit 1
fi

for file in "$AWS_CA_BUNDLE" "$AWS_CONFIG_FILE" "$AWS_SHARED_CREDENTIALS_FILE"; do
    if [ ! -s "$file" ]; then
        printf 'Erro: configuração AWS temporária ausente ou vazia.\n' >&2
        exit 1
    fi
done

infra_root=/tmp/catalog-infra
environment_dir=$infra_root/envs/local
export TF_DATA_DIR=/tmp/catalog-terraform-data

cleanup() {
    status=$?
    trap - EXIT
    if [ -d "$environment_dir" ]; then
        if ! terraform -chdir="$environment_dir" destroy -auto-approve -input=false -no-color; then
            if [ "$status" -eq 0 ]; then
                status=1
            fi
        fi
    fi
    rm -rf "$infra_root" "$TF_DATA_DIR"
    if [ "$status" -eq 0 ]; then
        printf 'Terraform apply, refresh/plan e destroy concluídos.\n'
    fi
    exit "$status"
}

trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM

cp -R /workspace/infra "$infra_root"
terraform -chdir="$environment_dir" init -backend=false -input=false -no-color
terraform -chdir="$environment_dir" validate -no-color
terraform -chdir="$environment_dir" apply -auto-approve -input=false -no-color
terraform -chdir="$environment_dir" plan -refresh=true -detailed-exitcode -input=false -no-color
