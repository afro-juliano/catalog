#!/bin/sh

catalog_scan_export_rootfs() {
    image=$1
    archive=$2
    docker image inspect "$image" >/dev/null
    container_id=$(docker create --network none "$image")
    status=0
    docker export "$container_id" | docker run --rm -i --network none \
        --cap-drop ALL --cap-add DAC_OVERRIDE --security-opt no-new-privileges \
        --pids-limit 512 --memory 1g \
        -v "${COMPOSE_PROJECT_NAME}_scan-artifacts:/scan" \
        --entrypoint /bin/sh catalog-app:development \
        -c "mkdir -p /scan/$archive && tar --exclude='dev/*' --no-same-owner --no-same-permissions --delay-directory-restore -xf - -C /scan/$archive" || status=$?
    docker rm --force "$container_id" >/dev/null
    return "$status"
}

catalog_scan_remove_rootfs() {
    archive=$1
    docker run --rm --network none \
        --cap-drop ALL --cap-add DAC_OVERRIDE --security-opt no-new-privileges \
        --pids-limit 512 --memory 1g \
        -v "${COMPOSE_PROJECT_NAME}_scan-artifacts:/scan" \
        --entrypoint /bin/sh catalog-app:development \
        -c "rm -rf -- /scan/$archive"
}

catalog_scan_image() {
    archive=$1
    status=0
    cleanup_status=0
    ignorefile=/workspace/containers/trivy/.trivyignore
    if [ "$archive" = terraform ]; then
        ignorefile=/workspace/containers/trivy/terraform.trivyignore
    fi
    catalog_compose_test --profile test run --rm --no-deps trivy rootfs \
        "/scan/$archive" \
        --scanners vuln,secret,misconfig \
        --severity HIGH,CRITICAL \
        --ignore-unfixed \
        --ignorefile "$ignorefile" \
        --skip-db-update \
        --skip-java-db-update \
        --exit-code 1 || status=$?
    catalog_scan_remove_rootfs "$archive" || cleanup_status=$?
    if [ "$status" -eq 0 ] && [ "$cleanup_status" -ne 0 ]; then
        return "$cleanup_status"
    fi
    return "$status"
}

catalog_scan_build_app_images() {
    catalog_compose --profile dev build app
    docker build \
        --target runtime \
        --tag catalog-app:runtime \
        --build-arg "PYTHON_IMAGE=$PYTHON_IMAGE" \
        --build-arg "UV_IMAGE=$UV_IMAGE" \
        --file "$PROJECT_ROOT/containers/app/Dockerfile" \
        "$PROJECT_ROOT"
}

catalog_scan_maybe_remove_image() {
    image=$1
    if [ "${CI:-false}" = "true" ] && docker image inspect "$image" >/dev/null 2>&1; then
        docker image rm "$image" >/dev/null
    fi
}

catalog_scan() {
    catalog_test_init scan
    catalog_load_versions
    catalog_scan_build_app_images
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
    catalog_scan_image app-development
    catalog_scan_export_rootfs catalog-app:runtime app-runtime
    catalog_scan_image app-runtime
    catalog_scan_maybe_remove_image catalog-app:runtime
    catalog_compose --profile dev build aws-emulator
    catalog_scan_export_rootfs catalog-aws-emulator:1.0.1111 aws-emulator
    catalog_scan_image aws-emulator
    catalog_scan_maybe_remove_image catalog-aws-emulator:1.0.1111
    catalog_compose --profile dev --profile test build playwright
    catalog_scan_export_rootfs catalog-playwright:development playwright
    catalog_scan_image playwright
    catalog_scan_maybe_remove_image catalog-playwright:development
    catalog_compose --profile infra-local build terraform
    catalog_scan_export_rootfs catalog-terraform:development terraform
    catalog_scan_image terraform
    catalog_scan_maybe_remove_image catalog-terraform:development
    catalog_compose_test --profile test run --rm --no-deps checkov \
        --directory /workspace/infra --framework terraform \
        --skip-check CKV_DOCKER_2,CKV_DOCKER_7,CKV_AWS_158,CKV_AWS_338,CKV_AWS_136,CKV_AWS_18,CKV2_AWS_61,CKV_AWS_21,CKV2_AWS_62,CKV_AWS_144,CKV_AWS_145,CKV_AWS_65,CKV_AWS_333,CKV2_AWS_11,CKV2_AWS_5 \
        --compact
    catalog_compose_test --profile test run --rm --no-deps checkov \
        --directory /workspace/containers --framework dockerfile \
        --skip-check CKV_DOCKER_2,CKV_DOCKER_7 --compact
}
