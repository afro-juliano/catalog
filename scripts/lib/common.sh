#!/bin/sh

catalog_die() {
    message=$1
    status=${2:-1}
    printf 'Erro: %s\n' "$message" >&2
    exit "$status"
}

catalog_require_docker() {
    if ! command -v docker >/dev/null 2>&1; then
        catalog_die "Docker não encontrado. Instale Docker Engine e Docker Compose v2 no host."
    fi
    if ! docker info >/dev/null 2>&1; then
        catalog_die "Docker Engine indisponível. Verifique se o daemon está ativo e acessível."
    fi
    if ! docker compose version >/dev/null 2>&1; then
        catalog_die "Docker Compose v2 não encontrado ou indisponível."
    fi
}

catalog_compose() {
    docker compose \
        --project-name "${COMPOSE_PROJECT_NAME:-catalog}" \
        --env-file "$PROJECT_ROOT/containers/versions.env" \
        --env-file "$PROJECT_ROOT/containers/aws-emulator/versions.env" \
        --file "$PROJECT_ROOT/compose.yaml" \
        "$@"
}

catalog_compose_test() {
    docker compose \
        --project-name "${COMPOSE_PROJECT_NAME:?COMPOSE_PROJECT_NAME é obrigatório nos testes}" \
        --env-file "$PROJECT_ROOT/containers/versions.env" \
        --env-file "$PROJECT_ROOT/containers/aws-emulator/versions.env" \
        --file "$PROJECT_ROOT/compose.yaml" \
        --file "$PROJECT_ROOT/compose.test.yaml" \
        "$@"
}
