#!/bin/sh

catalog_migrate() {
    if [ "$#" -ne 0 ]; then
        catalog_die "Uso: ./scripts/catalog migrate" 64
    fi
    catalog_compose --profile dev up --detach --wait postgres
    catalog_compose --profile dev run --rm --no-deps app alembic upgrade head
}

catalog_seed() {
    if [ "$#" -ne 0 ]; then
        catalog_die "Uso: ./scripts/catalog seed" 64
    fi
    catalog_compose --profile dev up --detach --wait postgres
    catalog_compose --profile dev run --rm --no-deps app python -m catalog.db.seed
}
