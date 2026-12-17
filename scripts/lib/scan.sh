#!/bin/sh

catalog_scan_export_rootfs() {
    image=$1
    archive=$2
    docker image inspect "$image" >/dev/null
    container_id=$(docker create --network none "$image")
    status=0
    docker export "$container_id" | docker run --rm -i --network none \
        --cap-drop ALL --security-opt no-new-privileges \
        -v "${COMPOSE_PROJECT_NAME}_scan-artifacts:/scan" \
        --entrypoint /bin/sh "$AWS_CLI_IMAGE" -c "dd of=/scan/$archive.tar status=none" || status=$?
    docker rm --force "$container_id" >/dev/null
    if [ "$status" -ne 0 ]; then
        return "$status"
    fi
    docker run --rm --network none \
        --cap-drop ALL --security-opt no-new-privileges \
        --pids-limit 512 --memory 1g \
        -v "${COMPOSE_PROJECT_NAME}_scan-artifacts:/scan" \
        --entrypoint /bin/sh "$AWS_CLI_IMAGE" \
        -c "mkdir -p /scan/$archive && tar -xf /scan/$archive.tar -C /scan/$archive"
}

catalog_scan_image() {
    archive=$1
    catalog_compose_test --profile test run --rm --no-deps trivy rootfs \
        "/scan/$archive" \
        --scanners vuln,secret,misconfig \
        --severity HIGH,CRITICAL \
        --ignore-unfixed \
        --skip-db-update \
        --skip-java-db-update \
        --exit-code 1
}

catalog_scan() {
    catalog_test_init scan
    catalog_load_versions
    catalog_build
    catalog_compose_test --profile test run --rm --no-deps trivy --version
    docker run --rm --network none \
        --cap-drop ALL --security-opt no-new-privileges \
        catalog-app:development python -m bandit -r app tests -lll
    docker run --rm \
        --cap-drop ALL --security-opt no-new-privileges \
        --pids-limit 512 --memory 512m \
        catalog-app:development python -m pip_audit --local --progress-spinner off
    docker run --rm \
        --cap-drop ALL --security-opt no-new-privileges \
        --pids-limit 512 --memory 1g \
        -v "${COMPOSE_PROJECT_NAME}_scan-cache:/root/.cache/trivy" \
        "$TRIVY_IMAGE" image --download-db-only
    catalog_scan_export_rootfs catalog-app:development app-development
    catalog_scan_export_rootfs catalog-app:runtime app-runtime
    catalog_scan_export_rootfs catalog-aws-emulator:1.0.1111 aws-emulator
    catalog_scan_export_rootfs catalog-playwright:development playwright
    catalog_scan_image app-development
    catalog_scan_image app-runtime
    catalog_scan_image aws-emulator
    catalog_scan_image playwright
    catalog_compose_test --profile test run --rm --no-deps checkov \
        --directory /workspace/infra --framework terraform --check HIGH,CRITICAL --compact
    catalog_compose_test --profile test run --rm --no-deps checkov \
        --directory /workspace/containers --framework dockerfile --check HIGH,CRITICAL --compact
}
