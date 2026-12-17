#!/bin/sh

catalog_infra_fmt() {
    catalog_test_init infra-fmt
    catalog_compose_test --profile test --profile infra-local run --rm --no-deps \
        terraform fmt -check -recursive /workspace/infra
}

catalog_infra_validate_env() {
    environment=$1
    catalog_compose_test --profile test --profile infra-local run --rm --no-deps \
        --entrypoint /bin/sh -e TF_DATA_DIR=/tmp/catalog-terraform terraform -c \
        "terraform -chdir=/workspace/infra/envs/$environment init -backend=false -input=false -no-color && terraform -chdir=/workspace/infra/envs/$environment validate -no-color"
}

catalog_infra_validate() {
    catalog_test_init infra-validate
    catalog_infra_validate_env local
    catalog_infra_validate_env aws
}

catalog_infra() {
    operation=${1:-}
    if [ "$#" -gt 0 ]; then
        shift
    fi
    if [ "$#" -ne 0 ]; then
        catalog_die "Uso: ./scripts/catalog infra <fmt|validate|test>" 64
    fi
    case "$operation" in
        fmt) catalog_infra_fmt ;;
        validate) catalog_infra_validate ;;
        test) catalog_die "Infra test ainda não implementado." 2 ;;
        *) catalog_die "Uso: ./scripts/catalog infra <fmt|validate|test>" 64 ;;
    esac
}
