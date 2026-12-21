#!/bin/sh

catalog_quality_build() {
    catalog_compose_test --profile dev --profile test build app
}

catalog_lint() {
    catalog_test_init lint
    catalog_quality_build
    catalog_compose_test --profile dev --profile test run --rm --no-deps app \
        python -m ruff check app tests
    catalog_compose_test --profile test run --rm --no-deps shellcheck \
        -e SC1091 scripts/catalog scripts/lib/*.sh
    catalog_compose_test --profile test run --rm --no-deps hadolint \
        containers/app/Dockerfile containers/aws-emulator/Dockerfile \
        containers/playwright/Dockerfile containers/terraform/Dockerfile
}

catalog_typecheck() {
    catalog_test_init typecheck
    catalog_quality_build
    catalog_compose_test --profile dev --profile test run --rm --no-deps app \
        python -m mypy
}
