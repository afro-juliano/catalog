#!/bin/sh

catalog_infra_build() {
    catalog_compose_test --profile test --profile infra-local build terraform
}

catalog_infra_fmt() {
    catalog_test_init infra-fmt
    catalog_infra_build
    catalog_compose_test --profile test --profile infra-local run --rm --no-deps \
        terraform fmt -check -recursive /workspace/infra
}

catalog_infra_validate_dir() {
    target_dir=$1
    catalog_compose_test --profile test --profile infra-local run --rm --no-deps \
        --entrypoint /bin/sh -e TF_DATA_DIR=/tmp/catalog-terraform terraform -c \
        "terraform -chdir=/workspace/infra/$target_dir init -backend=false -input=false -no-color && terraform -chdir=/workspace/infra/$target_dir validate -no-color"
}

catalog_infra_validate() {
    catalog_test_init infra-validate
    catalog_infra_build
    catalog_infra_validate_dir envs/local
    catalog_infra_validate_dir envs/aws
    catalog_infra_validate_dir bootstrap
}

catalog_infra_test() {
    catalog_test_init infra-test
    catalog_load_versions
    catalog_compose_test --profile test --profile infra-local build terraform aws-emulator
    catalog_aws_check
    catalog_compose_test --profile test --profile infra-local run --rm --no-deps terraform-test
    catalog_compose_test --profile test run --rm --no-deps \
        --entrypoint /bin/sh aws-cli /usr/local/bin/infra-verify-absent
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
        test) catalog_infra_test ;;
        *) catalog_die "Uso: ./scripts/catalog infra <fmt|validate|test>" 64 ;;
    esac
}
