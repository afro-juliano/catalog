#!/bin/sh

catalog_load_versions() {
    set -a
    . "$PROJECT_ROOT/containers/versions.env"
    . "$PROJECT_ROOT/containers/aws-emulator/versions.env"
    set +a
    case $(uname -m) in
        x86_64|amd64)
            AWS_EMULATOR_PACKAGE_ARCH=$AWS_EMULATOR_PACKAGE_ARCH_AMD64
            ;;
        aarch64|arm64)
            AWS_EMULATOR_PACKAGE_ARCH=$AWS_EMULATOR_PACKAGE_ARCH_ARM64
            ;;
        *)
            catalog_die "Arquitetura não suportada: $(uname -m)"
            ;;
    esac
    export AWS_EMULATOR_PACKAGE_ARCH
}

catalog_build() {
    catalog_load_versions
    catalog_compose --profile dev build app aws-emulator
    catalog_compose --profile dev --profile test build playwright
    catalog_compose --profile infra-local build terraform
    docker build \
        --target runtime \
        --tag catalog-app:runtime \
        --build-arg "PYTHON_IMAGE=$PYTHON_IMAGE" \
        --build-arg "UV_IMAGE=$UV_IMAGE" \
        --file "$PROJECT_ROOT/containers/app/Dockerfile" \
        "$PROJECT_ROOT"
}

catalog_setup() {
    catalog_compose \
        --profile dev \
        --profile test \
        --profile aws-local \
        --profile observability \
        --profile infra-local \
        pull --ignore-buildable
    catalog_build
}

catalog_up() {
    if [ "$#" -eq 0 ]; then
        catalog_compose --profile dev up --detach --wait postgres
        catalog_compose --profile dev run --rm --no-deps app alembic upgrade head
        catalog_compose --profile dev up --detach --wait
        return 0
    fi
    catalog_compose --profile dev up --detach --wait "$@"
}

catalog_down() {
    catalog_compose --profile dev down --remove-orphans
}

catalog_ps() {
    catalog_compose --profile dev ps --all "$@"
}

catalog_logs() {
    catalog_compose --profile dev logs --no-color "$@"
}
