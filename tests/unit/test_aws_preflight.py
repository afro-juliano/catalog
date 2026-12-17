import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PREFLIGHT = ROOT / "scripts" / "lib" / "aws-preflight.sh"


def install_executable(path: Path, body: str) -> None:
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)


def run_preflight(
    tmp_path: Path, *, account: str = "000000000000", accept_invalid: bool = False
) -> subprocess.CompletedProcess[str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name in ("ca", "config", "credentials"):
        (tmp_path / name).write_text("temporary")
    install_executable(bin_dir / "curl", "exit 0")
    invalid_behavior = "exit 0" if accept_invalid else "exit 1"
    install_executable(
        bin_dir / "aws",
        f'if [ "${{AWS_ACCESS_KEY_ID:-}}" = invalid ]; then {invalid_behavior}; fi\n'
        f'printf "%s" "{account}"',
    )
    environment = os.environ.copy()
    environment.update(
        {
            "PATH": str(bin_dir),
            "AWS_ENDPOINT_URL": "https://127.0.0.1:9297",
            "AWS_CA_BUNDLE": str(tmp_path / "ca"),
            "AWS_CONFIG_FILE": str(tmp_path / "config"),
            "AWS_SHARED_CREDENTIALS_FILE": str(tmp_path / "credentials"),
        }
    )
    return subprocess.run(
        ["/bin/sh", str(PREFLIGHT)],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )


def test_preflight_accepts_emulator_account_and_rejects_invalid_credentials(
    tmp_path: Path,
) -> None:
    result = run_preflight(tmp_path)
    assert result.returncode == 0, result.stderr
    assert "STS conta 000000000000" in result.stdout


def test_preflight_rejects_disabled_authentication(tmp_path: Path) -> None:
    result = run_preflight(tmp_path, accept_invalid=True)
    assert result.returncode == 1
    assert "aceitou credenciais inválidas" in result.stderr


def test_preflight_rejects_unexpected_account(tmp_path: Path) -> None:
    result = run_preflight(tmp_path, account="123456789012")
    assert result.returncode == 1
    assert "conta STS inesperada" in result.stderr


def test_preflight_rejects_external_endpoint_without_calling_tools(tmp_path: Path) -> None:
    marker = tmp_path / "called"
    for name in ("aws", "curl"):
        install_executable(tmp_path / name, f'touch "{marker}"')
    environment = os.environ.copy()
    environment.update(
        {
            "PATH": str(tmp_path),
            "AWS_ENDPOINT_URL": "https://example.com",
            "AWS_CA_BUNDLE": str(tmp_path / "ca"),
            "AWS_CONFIG_FILE": str(tmp_path / "config"),
            "AWS_SHARED_CREDENTIALS_FILE": str(tmp_path / "credentials"),
        }
    )
    result = subprocess.run(
        ["/bin/sh", str(PREFLIGHT)],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )
    assert result.returncode == 1
    assert "endpoint deve ser o AWS Emulator local" in result.stderr
    assert not marker.exists()
