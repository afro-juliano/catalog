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


def test_catalog_reports_pending_command_after_preflight(tmp_path: Path) -> None:
    install_docker_stub(tmp_path, "exit 0")
    result = run_catalog("scan", path=tmp_path)
    assert result.returncode == 2
    assert "ainda não implementado: scan" in result.stderr


def test_lifecycle_commands_and_down_preserves_volumes(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    environment = {"DOCKER_LOG": str(log)}
    for arguments in (("up", "postgres"), ("down",), ("ps",), ("logs", "postgres")):
        result = run_catalog(*arguments, path=tmp_path, extra_env=environment)
        assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "up --detach --wait postgres" in calls
    assert "down --remove-orphans" in calls
    assert "down --remove-orphans -v" not in calls
    assert "ps --all" in calls
    assert "logs --no-color postgres" in calls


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
    assert "prune" not in calls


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
    uname = tmp_path / "uname"
    uname.write_text('#!/bin/sh\nprintf "x86_64\\n"\n')
    uname.chmod(0o755)
    install_docker_stub(
        tmp_path,
        'printf "%s\\n" "$*" >> "$DOCKER_LOG"\n'
        'case "$*" in\n'
        '  *"ps --quiet aws-bootstrap"*) printf "bootstrap-id\\n" ;;\n'
        '  "wait "*) printf "0\\n" ;;\n'
        '  *"exec --no-tty aws-emulator aws-emulator -v"*) '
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
    assert "run --rm --no-deps aws-cli" in calls
    assert "run --rm --no-deps contract" in calls
    assert "down --volumes --remove-orphans" in calls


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


def test_infra_validate_initializes_and_validates_both_envs(tmp_path: Path) -> None:
    log = tmp_path / "docker.log"
    install_docker_stub(tmp_path, 'printf "%s\\n" "$*" >> "$DOCKER_LOG"\nexit 0')
    result = run_catalog(
        "infra", "validate", path=tmp_path, extra_env={"DOCKER_LOG": str(log)}
    )
    assert result.returncode == 0, result.stderr
    calls = log.read_text()
    assert "catalog-test-infra-validate-" in calls
    for environment in ("local", "aws"):
        assert f"infra/envs/{environment} init -backend=false -input=false" in calls
        assert f"infra/envs/{environment} validate -no-color" in calls
    assert "down --volumes --remove-orphans" in calls
