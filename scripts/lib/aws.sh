#!/bin/sh

catalog_aws_compose() {
    if [ "${CATALOG_TEST_MODE:-false}" = "true" ]; then
        catalog_compose_test --profile test "$@"
    else
        catalog_compose --profile aws-local "$@"
    fi
}

catalog_aws_check() {
    catalog_load_versions
    catalog_aws_compose up --detach aws-emulator aws-bootstrap
    bootstrap_id=$(catalog_aws_compose ps --all --quiet aws-bootstrap)
    if [ -z "$bootstrap_id" ]; then
        catalog_die "Container do bootstrap AWS não foi criado."
    fi
    bootstrap_status=$(docker wait "$bootstrap_id")
    if [ "$bootstrap_status" != "0" ]; then
        catalog_die "Bootstrap das credenciais temporárias falhou."
    fi
    version_output=$(catalog_aws_compose exec --no-tty aws-emulator aws-emulator -v)
    case "$version_output" in
        *"$AWS_EMULATOR_VERSION"*"$AWS_EMULATOR_COMMIT"*) ;;
        *) catalog_die "Versão ou commit do AWS Emulator divergente." ;;
    esac
    catalog_aws_compose run --rm --no-deps aws-cli
}
