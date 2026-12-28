import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "scripts" / "catalog"


def run_catalog(
    *args: str, path: Path | None = None, extra_env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    if path is not None:
        environment["PATH"] = str(path)
    if extra_env is not None:
        environment.update(extra_env)
    return subprocess.run(
        [str(CATALOG), *args],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )


def install_docker_stub(path: Path, body: str) -> None:
    script = path / "docker"
    script.write_text(f"#!/bin/sh\n{body}\n")
    script.chmod(0o755)


def install_uname_stub(path: Path) -> None:
    script = path / "uname"
    script.write_text('#!/bin/sh\nprintf "x86_64\\n"\n')
    script.chmod(0o755)


def test_catalog_help_lists_canonical_interface() -> None:
    result = run_catalog("help")
    assert result.returncode == 0
    for command in (
        "setup",
        "up",
        "down",
        "clean",
        "test <unit|integration|contract|e2e|all>",
        "lint",
        "typecheck",
        "scan",
        "migrate",
        "seed",
        "aws-check",
        "infra <fmt|validate|test>",
    ):
        assert command in result.stdout
    assert "Nenhum comando acessa a AWS real" in result.stdout


def test_catalog_rejects_unknown_command() -> None:
    result = run_catalog("invalid")
    assert result.returncode == 64
    assert "comando desconhecido" in result.stderr


def test_catalog_diagnoses_missing_docker(tmp_path: Path) -> None:
    result = run_catalog("setup", path=tmp_path)
    assert result.returncode == 1
    assert "Docker não encontrado" in result.stderr


def test_catalog_diagnoses_unavailable_daemon(tmp_path: Path) -> None:
    install_docker_stub(tmp_path, "exit 1")
    result = run_catalog("setup", path=tmp_path)
    assert result.returncode == 1
    assert "Docker Engine indisponível" in result.stderr


def test_catalog_diagnoses_missing_compose(tmp_path: Path) -> None:
    install_docker_stub(tmp_path, '[ "$1" = info ] && exit 0\nexit 1')
    result = run_catalog("setup", path=tmp_path)
    assert result.returncode == 1
    assert "Docker Compose v2" in result.stderr


def test_infra_test_runs_preflight_lifecycle_absence_check_and_cleanup(
    tmp_path: Path,
) -> None:
    log = tmp_path / "docker.log"
    install_uname_stub(tmp_path)
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in\n'
        '  *"ps --all --quiet aws-bootstrap"*) printf "bootstrap-id\\n" ;;\n'
        '  "wait "*) printf "0\\n" ;;\n'
        '  *"exec -T aws-emulator aws-emulator -v"*) '
        'printf "1.0.1111 7d0260587a02c6a9e6674cc59cf5a1d07cc170dc\\n" ;;\n'
        "esac\nexit 0",
    )
    result = run_catalog(
        "infra", "test", path=tmp_path, extra_env={"DOCKER_LOG": str(log)}
    )
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-infra-test-" in calls
    assert "build terraform aws-emulator" in calls
    preflight_idx = calls.index("run --rm --no-deps aws-cli")
    terraform_idx = calls.index("run --rm --no-deps terraform-test")
    absence_idx = calls.index("aws-cli /usr/local/bin/infra-verify-absent")
    assert preflight_idx < terraform_idx < absence_idx
    assert "down --volumes --remove-orphans" in calls


def test_infra_test_preserves_failure_skips_absence_check_and_cleans_up(
    tmp_path: Path,
) -> None:
    log = tmp_path / "docker.log"
    install_uname_stub(tmp_path)
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in\n'
        '  *"ps --all --quiet aws-bootstrap"*) printf "bootstrap-id\\n" ;;\n'
        '  "wait "*) printf "0\\n" ;;\n'
        '  *"exec -T aws-emulator aws-emulator -v"*) '
        'printf "1.0.1111 7d0260587a02c6a9e6674cc59cf5a1d07cc170dc\\n" ;;\n'
        '  *"run --rm --no-deps terraform-test"*) exit 17 ;;\n'
        "esac\nexit 0",
    )
    result = run_catalog(
        "infra", "test", path=tmp_path, extra_env={"DOCKER_LOG": str(log)}
    )
    assert result.returncode == 17
    calls = log.read_text()
    assert "infra-verify-absent" not in calls
    assert "down --volumes --remove-orphans" in calls


def test_migrate_and_seed_delegate_to_app_container_without_destructive_flags(
    tmp_path: Path,
) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    migrate_result = run_catalog("migrate", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    seed_result = run_catalog("seed", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert migrate_result.returncode == 0, migrate_result.stderr
    assert seed_result.returncode == 0, seed_result.stderr
    calls = log.read_text()
    assert "up --detach --wait postgres" in calls
    assert "run --rm --no-deps app alembic upgrade head" in calls
    assert "run --rm --no-deps app python -m catalog.db.seed" in calls
    assert "down --volumes" not in calls


def test_lifecycle_commands_and_down_preserves_volumes(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    environment = {"DOCKER_LOG": str(log)}
    for arguments in (("up",), ("up", "postgres"), ("down",), ("ps",), ("logs", "postgres")):
        result = run_catalog(*arguments, path=tmp_path, extra_env=environment)
        assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "up --detach --wait postgres" in calls
    assert "run --rm --no-deps app alembic upgrade head" in calls
    assert "down --remove-orphans" in calls
    assert "down --remove-orphans -v" not in calls
    assert "ps --all" in calls
    assert "logs --no-color postgres" in calls


def test_up_with_specific_service_does_not_run_migrations(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog("up", "postgres", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "up --detach --wait postgres" in calls
    assert "alembic upgrade head" not in calls


def test_build_constructs_all_local_images_including_terraform(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_uname_stub(tmp_path)
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog("build", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})

    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "build app aws-emulator" in calls
    assert "build playwright" in calls
    assert "build terraform" in calls
    assert "--target runtime" in calls
    assert "catalog-app:runtime" in calls


def test_clean_requires_confirmation_without_terminal(tmp_path: Path) -> None:
    install_docker_stub(tmp_path, "exit 0")
    result = run_catalog("clean", path=tmp_path)
    assert result.returncode == 1
    assert "Confirmação interativa indisponível" in result.stderr


def test_clean_yes_is_scoped_and_removes_volumes(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog("clean", "--yes", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "down --volumes --remove-orphans" in calls
    assert "catalog-app:development" in calls
    assert "catalog-terraform:development" in calls
    assert "prune" not in calls


def test_clean_test_mode_uses_test_override_and_same_project(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog(
        "clean",
        "--yes",
        path=tmp_path,
        extra_env={
            "DOCKER_LOG": str(log),
            "CATALOG_TEST_MODE": "true",
            "COMPOSE_PROJECT_NAME": "catalog-ci-unit",
        },
    )
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "--project-name catalog-ci-unit" in calls
    assert "--file" in calls and "compose.test.yaml" in calls
    assert "down --volumes --remove-orphans" in calls


def test_unit_builds_and_runs_without_dependencies_then_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog(
        "test", "unit", path=tmp_path, extra_env={"DOCKER_LOG": str(log)}
    )
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-unit-" in calls
    assert "build unit" in calls
    assert "run --rm --no-deps unit" in calls
    assert "down --volumes --remove-orphans" in calls


def test_unit_preserves_failure_and_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in *"run --rm --no-deps unit"*) exit 7 ;; esac\n'
        "exit 0",
    )
    result = run_catalog(
        "test", "unit", path=tmp_path, extra_env={"DOCKER_LOG": str(log)}
    )
    assert result.returncode == 7
    assert "down --volumes --remove-orphans" in log.read_text()


def test_integration_waits_for_clean_postgres_and_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog(
        "test", "integration", path=tmp_path, extra_env={"DOCKER_LOG": str(log)}
    )
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-integration-" in calls
    assert "build app" in calls
    assert "up --detach --wait postgres" in calls
    assert "run --rm --no-deps app alembic upgrade head" in calls
    assert "run --rm --no-deps integration" in calls
    assert "down --volumes --remove-orphans" in calls


def test_integration_preserves_failure_and_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in *"run --rm --no-deps integration"*) exit 9 ;; esac\n'
        "exit 0",
    )
    result = run_catalog(
        "test", "integration", path=tmp_path, extra_env={"DOCKER_LOG": str(log)}
    )
    assert result.returncode == 9
    assert "down --volumes --remove-orphans" in log.read_text()


def test_contract_runs_preflight_and_contracts_then_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_uname_stub(tmp_path)
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in\n'
        '  *"ps --all --quiet aws-bootstrap"*) printf "bootstrap-id\\n" ;;\n'
        '  "wait "*) printf "0\\n" ;;\n'
        '  *"exec -T aws-emulator aws-emulator -v"*) '
        'printf "1.0.1111 7d0260587a02c6a9e6674cc59cf5a1d07cc170dc\\n" ;;\n'
        "esac\nexit 0",
    )
    result = run_catalog(
        "test", "contract", path=tmp_path, extra_env={"DOCKER_LOG": str(log)}
    )
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-contract-" in calls
    assert "build app aws-emulator" in calls
    assert "up --detach aws-emulator aws-bootstrap" in calls
    assert "ps --all --quiet aws-bootstrap" in calls
    assert "run --rm --no-deps aws-cli" in calls
    assert "run --rm --no-deps contract" in calls
    assert "down --volumes --remove-orphans" in calls


def test_e2e_migrates_seeds_waits_for_app_and_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog("test", "e2e", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-e2e-" in calls
    assert "build app playwright" in calls
    assert "up --detach --wait postgres" in calls
    assert "run --rm --no-deps app alembic upgrade head" in calls
    assert "run --rm --no-deps app python -m catalog.db.seed" in calls
    assert "up --detach --wait --no-deps app" in calls
    assert "run --rm --no-deps playwright" in calls
    assert "down --volumes --remove-orphans" in calls


def test_e2e_preserves_failure_and_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in *"run --rm --no-deps playwright"*) exit 13 ;; esac\n'
        "exit 0",
    )
    result = run_catalog("test", "e2e", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert result.returncode == 13
    assert "down --volumes --remove-orphans" in log.read_text()


def test_all_runs_all_levels_in_order_and_stops_on_first_failure(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_uname_stub(tmp_path)
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in\n'
        '  *"ps --all --quiet aws-bootstrap"*) printf "bootstrap-id\\n" ;;\n'
        '  "wait "*) printf "0\\n" ;;\n'
        '  *"exec -T aws-emulator aws-emulator -v"*) '
        'printf "1.0.1111 7d0260587a02c6a9e6674cc59cf5a1d07cc170dc\\n" ;;\n'
        "esac\nexit 0",
    )
    ok_result = run_catalog("test", "all", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert ok_result.returncode == 0, ok_result.stderr
    calls = log.read_text()
    unit_idx = calls.index("run --rm --no-deps unit")
    integration_idx = calls.index("run --rm --no-deps integration")
    contract_idx = calls.index("run --rm --no-deps contract")
    e2e_idx = calls.index("run --rm --no-deps playwright")
    assert unit_idx < integration_idx < contract_idx < e2e_idx

    fail_log = tmp_path / "fail.log"
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in *"run --rm --no-deps integration"*) exit 11 ;; esac\n'
        "exit 0",
    )
    fail_result = run_catalog(
        "test", "all", path=tmp_path, extra_env={"DOCKER_LOG": str(fail_log)}
    )
    assert fail_result.returncode == 11
    fail_calls = fail_log.read_text()
    assert "run --rm --no-deps integration" in fail_calls
    assert "run --rm --no-deps contract" not in fail_calls
    assert "down --volumes --remove-orphans" in fail_calls


def test_lint_runs_all_linters_and_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog("lint", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-lint-" in calls
    assert "python -m ruff check app tests" in calls
    assert "shellcheck -e SC1091 scripts/catalog" in calls
    assert "hadolint containers/app/Dockerfile" in calls
    assert "containers/terraform/Dockerfile" in calls
    assert "down --volumes --remove-orphans" in calls


def test_typecheck_runs_mypy_and_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog("typecheck", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-typecheck-" in calls
    assert "python -m mypy" in calls
    assert "down --volumes --remove-orphans" in calls


def test_infra_fmt_runs_terraform_in_container_and_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog(
        "infra", "fmt", path=tmp_path, extra_env={"DOCKER_LOG": str(log)}
    )
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-infra-fmt-" in calls
    assert "terraform fmt -check -recursive /workspace/infra" in calls
    assert "down --volumes --remove-orphans" in calls


def test_infra_validate_initializes_and_validates_all_roots(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog(
        "infra", "validate", path=tmp_path, extra_env={"DOCKER_LOG": str(log)}
    )
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-infra-validate-" in calls
    for target in ("envs/local", "envs/aws", "bootstrap"):
        assert f"infra/{target} init -backend=false -input=false" in calls
        assert f"infra/{target} validate -no-color" in calls
    assert "down --volumes --remove-orphans" in calls


def test_scan_covers_dependencies_code_iac_and_images(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_uname_stub(tmp_path)
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog("scan", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-scan-" in calls
    assert "python -m bandit -r app tests -lll" in calls
    assert "python -m pip_audit --local" in calls
    assert "image --download-db-only" in calls
    for archive in ("app-development", "app-runtime", "aws-emulator", "playwright", "terraform"):
        assert f"rootfs /scan/{archive}" in calls
        assert f"rm -rf -- /scan/{archive}" in calls
    assert ".tar" not in calls
    assert "--cap-add DAC_OVERRIDE" in calls
    assert "--exclude='dev/*'" in calls
    assert "--scanners vuln,secret,misconfig" in calls
    assert "--severity HIGH,CRITICAL" in calls
    assert "--ignore-unfixed" in calls
    assert "--directory /workspace/infra --framework terraform" in calls
    assert "--directory /workspace/containers --framework dockerfile" in calls
    assert (
        "--directory /workspace/containers --framework dockerfile "
        "--skip-check CKV_DOCKER_2,CKV_DOCKER_7 --compact" in calls
    )
    scan_calls = [line for line in calls.splitlines() if "trivy rootfs" in line]
    terraform_scan = next(line for line in scan_calls if "rootfs /scan/terraform" in line)
    assert "--ignorefile /workspace/containers/trivy/terraform.trivyignore" in terraform_scan
    for line in scan_calls:
        if line != terraform_scan:
            assert "--ignorefile /workspace/containers/trivy/.trivyignore" in line
            assert "terraform.trivyignore" not in line
    for check in (
        "CKV_AWS_158",
        "CKV_AWS_338",
        "CKV_AWS_136",
        "CKV_AWS_18",
        "CKV2_AWS_61",
        "CKV_AWS_21",
        "CKV2_AWS_62",
        "CKV_AWS_144",
        "CKV_AWS_145",
    ):
        assert check in calls
    checkov_calls = [line for line in calls.splitlines() if "checkov" in line]
    assert all("--check HIGH,CRITICAL" not in line for line in checkov_calls)
    assert "down --volumes --remove-orphans" in calls


def test_scan_preserves_vulnerability_failure_and_cleans_up(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_uname_stub(tmp_path)
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in *"python -m pip_audit"*) exit 23 ;; esac\n'
        "exit 0",
    )
    result = run_catalog("scan", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert result.returncode == 23
    assert "down --volumes --remove-orphans" in log.read_text()


def test_scan_preserves_image_failure_and_removes_rootfs(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_uname_stub(tmp_path)
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in *"trivy rootfs /scan/app-development"*) exit 1 ;; esac\n'
        "exit 0",
    )
    result = run_catalog("scan", path=tmp_path, extra_env={"DOCKER_LOG": str(log)})
    assert result.returncode == 1
    calls = log.read_text()
    assert "rm -rf -- /scan/app-development" in calls
    assert "rootfs /scan/app-runtime" not in calls
    assert "down --volumes --remove-orphans" in calls


def test_scan_stages_builds_and_removes_scanned_images_only_in_ci(tmp_path: Path) -> None:
    local_log = tmp_path / "local.log"
    ci_log = tmp_path / "ci.log"
    install_uname_stub(tmp_path)
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')

    local_result = run_catalog(
        "scan", path=tmp_path, extra_env={"DOCKER_LOG": str(local_log), "CI": "false"}
    )
    assert local_result.returncode == 0, local_result.stderr
    assert "image rm " not in local_log.read_text()

    ci_result = run_catalog(
        "scan", path=tmp_path, extra_env={"DOCKER_LOG": str(ci_log), "CI": "true"}
    )
    assert ci_result.returncode == 0, ci_result.stderr
    ci_calls = ci_log.read_text()
    assert "image rm catalog-app:runtime" in ci_calls
    assert "image rm catalog-aws-emulator:1.0.1111" in ci_calls
    assert "image rm catalog-playwright:development" in ci_calls
    assert "image rm catalog-terraform:development" in ci_calls
    assert ci_calls.index("image rm catalog-aws-emulator:1.0.1111") < ci_calls.index(
        "build playwright"
    )
    assert "prune" not in ci_calls
