#!/bin/sh

catalog_test_cleanup() {
    status=$?
    trap - EXIT
    if ! catalog_compose_test --profile test down --volumes --remove-orphans; then
        if [ "$status" -eq 0 ]; then
            status=1
        fi
    fi
    exit "$status"
}

catalog_test_init() {
    COMPOSE_PROJECT_NAME=${COMPOSE_PROJECT_NAME:-catalog-test-$1-$$}
    CATALOG_TEST_MODE=true
    export COMPOSE_PROJECT_NAME CATALOG_TEST_MODE
    trap catalog_test_cleanup EXIT
    trap 'exit 129' HUP
    trap 'exit 130' INT
    trap 'exit 143' TERM
}

catalog_test_unit() {
    catalog_test_init unit
    catalog_compose_test --profile test build unit
    catalog_compose_test --profile test run --rm --no-deps unit
}

catalog_test_integration() {
    catalog_test_init integration
    catalog_compose_test --profile dev --profile test build app
    catalog_compose_test --profile test up --detach --wait postgres
    catalog_compose_test --profile dev --profile test run --rm --no-deps app alembic upgrade head
    catalog_compose_test --profile test run --rm --no-deps integration
}

catalog_test_contract() {
    catalog_test_init contract
    catalog_load_versions
    catalog_compose_test --profile dev --profile test build app aws-emulator
    catalog_aws_check
    catalog_compose_test --profile test run --rm --no-deps contract
}

catalog_test_e2e() {
    catalog_test_init e2e
    catalog_compose_test --profile dev --profile test build app playwright
    catalog_compose_test --profile test up --detach --wait postgres
    catalog_compose_test --profile dev --profile test run --rm --no-deps app alembic upgrade head
    catalog_compose_test --profile dev --profile test run --rm --no-deps app python -m catalog.db.seed
    catalog_compose_test --profile test up --detach --wait --no-deps app
    catalog_compose_test --profile test run --rm --no-deps playwright
}

catalog_test_all() {
    for level in unit integration contract e2e; do
        "$PROJECT_ROOT/scripts/catalog" test "$level" || return "$?"
    done
}

catalog_test() {
    level=${1:-}
    if [ "$#" -gt 0 ]; then
        shift
    fi
    if [ "$#" -ne 0 ]; then
        catalog_die "Uso: ./scripts/catalog test <unit|integration|contract|e2e|all>" 64
    fi
    case "$level" in
        unit) catalog_test_unit ;;
        integration) catalog_test_integration ;;
        contract) catalog_test_contract ;;
        e2e) catalog_test_e2e ;;
        all) catalog_test_all ;;
        *)
            catalog_die "Uso: ./scripts/catalog test <unit|integration|contract|e2e|all>" 64
            ;;
    esac
}
