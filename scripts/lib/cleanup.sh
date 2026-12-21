#!/bin/sh

catalog_clean() {
    project_name=${COMPOSE_PROJECT_NAME:-catalog}
    confirmed=false
    case "$#" in
        0) ;;
        1)
            if [ "$1" = "--yes" ]; then
                confirmed=true
            else
                catalog_die "Uso: ./scripts/catalog clean [--yes]" 64
            fi
            ;;
        *) catalog_die "Uso: ./scripts/catalog clean [--yes]" 64 ;;
    esac

    printf 'Serão removidos containers, redes e volumes do projeto Compose "%s".\n' "$project_name"
    printf 'As imagens locais catalog-app, catalog-aws-emulator, catalog-playwright e catalog-terraform também serão removidas.\n'
    if [ "$confirmed" = false ]; then
        if [ ! -t 0 ]; then
            catalog_die "Confirmação interativa indisponível; revise o escopo e use clean --yes."
        fi
        printf 'Digite o nome do projeto para confirmar: '
        IFS= read -r response
        if [ "$response" != "$project_name" ]; then
            printf 'Limpeza cancelada; nenhum recurso foi alterado.\n'
            return 0
        fi
    fi

    if [ "${CATALOG_TEST_MODE:-false}" = true ]; then
        catalog_compose_test --profile dev --profile test down --volumes --remove-orphans
    else
        catalog_compose --profile dev down --volumes --remove-orphans
    fi
    for image in \
        catalog-app:development \
        catalog-app:runtime \
        catalog-aws-emulator:1.0.1111 \
        catalog-playwright:development \
        catalog-terraform:development
    do
        if docker image inspect "$image" >/dev/null 2>&1; then
            docker image rm "$image"
        fi
    done
}
