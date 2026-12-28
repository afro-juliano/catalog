import os
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
INFRA_TEST = ROOT / "scripts/lib/infra-test.sh"
VERIFY_ABSENT = ROOT / "scripts/lib/infra-verify-absent.sh"
LOOPBACK_ENDPOINT = "https://127.0.0.1:9297"


def base_environment(tmp_path: Path, endpoint: str = LOOPBACK_ENDPOINT) -> dict[str, str]:
    environment = os.environ.copy()
    environment["PATH"] = f"{tmp_path}:{environment['PATH']}"
    environment["AWS_ENDPOINT_URL"] = endpoint
    for variable, filename in (
        ("AWS_CA_BUNDLE", "ca.crt"),
        ("AWS_CONFIG_FILE", "config"),
        ("AWS_SHARED_CREDENTIALS_FILE", "credentials"),
    ):
        path = tmp_path / filename
        path.write_text("conteúdo temporário\n")
        environment[variable] = str(path)
    return environment


def run_script(
    script: Path, environment: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/bin/sh", str(script)],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )


def test_infra_test_rejects_external_endpoint_before_terraform(tmp_path: Path) -> None:
    marker = tmp_path / "terraform-called"
    terraform = tmp_path / "terraform"
    terraform.write_text(f"#!/bin/sh\ntouch '{marker}'\n")
    terraform.chmod(0o755)
    environment = base_environment(tmp_path, "https://s3.amazonaws.com")

    result = run_script(INFRA_TEST, environment)

    assert result.returncode == 1
    assert "endpoint deve ser o AWS Emulator local em loopback" in result.stderr
    assert not marker.exists()


def test_infra_test_preserves_plan_failure_and_destroys_temporary_resources(
    tmp_path: Path,
) -> None:
    infra_root = tmp_path / "work/infra"
    terraform_data = tmp_path / "terraform-data"
    infra_root.parent.mkdir()
    runner = tmp_path / "infra-test.sh"
    content = INFRA_TEST.read_text()
    temporary_directory = tempfile.gettempdir()
    content = content.replace("/workspace/infra", str(ROOT / "infra"))
    content = content.replace(f"{temporary_directory}/catalog-infra", str(infra_root))
    content = content.replace(
        f"{temporary_directory}/catalog-terraform-data", str(terraform_data)
    )
    runner.write_text(content)
    runner.chmod(0o755)

    log = tmp_path / "terraform.log"
    terraform = tmp_path / "terraform"
    terraform.write_text(
        "#!/bin/sh\n"
        'printf "%s\\n" "$*" >> "$TERRAFORM_LOG"\n'
        'case "$*" in *"plan -refresh=true"*) exit 17 ;; esac\n'
        "exit 0\n"
    )
    terraform.chmod(0o755)
    environment = base_environment(tmp_path)
    environment["TERRAFORM_LOG"] = str(log)

    result = run_script(runner, environment)

    assert result.returncode == 17, result.stderr
    commands = [line.split()[1] for line in log.read_text().splitlines()]
    assert commands == ["init", "validate", "apply", "plan", "destroy"]
    assert not infra_root.exists()
    assert not terraform_data.exists()


def install_aws_stub(tmp_path: Path) -> Path:
    log = tmp_path / "aws.log"
    aws = tmp_path / "aws"
    aws.write_text(
        "#!/bin/sh\n"
        'printf "%s\\n" "$*" >> "$AWS_CALL_LOG"\n'
        'case "$1 $2" in\n'
        '  "s3api head-bucket") exit "$S3_STATUS" ;;\n'
        '  "ecr describe-repositories") exit "$ECR_STATUS" ;;\n'
        '  "logs describe-log-groups") printf "%s\\n" "${LOGS_OUTPUT-}" ;;\n'
        '  "ec2 describe-vpcs") printf "%s\\n" "${VPCS_OUTPUT-}" ;;\n'
        '  "ec2 describe-security-groups") printf "%s\\n" "${SG_OUTPUT-}" ;;\n'
        '  "iam get-role") exit "$IAM_STATUS" ;;\n'
        '  "ecs describe-clusters") printf "%s\\n" "${ECS_OUTPUT-}" ;;\n'
        "esac\n"
        "exit 0\n"
    )
    aws.chmod(0o755)
    return log


def verification_environment(
    tmp_path: Path,
    s3_status: str = "254",
    ecr_status: str = "254",
    logs_output: str = "None",
    vpcs_output: str = "None",
    sg_output: str = "None",
    iam_status: str = "254",
    ecs_output: str = "None",
) -> dict[str, str]:
    environment = base_environment(tmp_path)
    environment.update(
        {
            "AWS_CALL_LOG": str(tmp_path / "aws.log"),
            "S3_STATUS": s3_status,
            "ECR_STATUS": ecr_status,
            "LOGS_OUTPUT": logs_output,
            "VPCS_OUTPUT": vpcs_output,
            "SG_OUTPUT": sg_output,
            "IAM_STATUS": iam_status,
            "ECS_OUTPUT": ecs_output,
        }
    )
    return environment


def test_verify_absent_accepts_only_missing_resources(tmp_path: Path) -> None:
    log = install_aws_stub(tmp_path)
    result = run_script(VERIFY_ABSENT, verification_environment(tmp_path))

    assert result.returncode == 0, result.stderr
    assert "sem recursos remanescentes" in result.stdout
    calls = log.read_text()
    assert "s3api head-bucket --bucket catalog-local-images" in calls
    assert "ecr describe-repositories --repository-names catalog-local/app" in calls
    assert "logs describe-log-groups" in calls
    assert "ec2 describe-vpcs" in calls
    assert "ec2 describe-security-groups" in calls
    assert "iam get-role --role-name catalog-local-ecs-execution-role" in calls
    assert "iam get-role --role-name catalog-local-ecs-task-role" in calls
    assert "ecs describe-clusters --clusters catalog-local-cluster" in calls


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"s3_status": "0"}, "bucket local permanece"),
        ({"ecr_status": "0"}, "repositório ECR local permanece"),
        ({"logs_output": "/catalog/local/app"}, "grupo de logs local permanece"),
        ({"vpcs_output": "vpc-12345"}, "VPC local permanece"),
        ({"sg_output": "sg-12345"}, "security group local permanece"),
        ({"iam_status": "0"}, "role IAM local catalog-local-ecs-execution-role permanece"),
        ({"ecs_output": "catalog-local-cluster"}, "cluster ECS local permanece ativo"),
    ],
)
def test_verify_absent_rejects_remaining_resources(
    tmp_path: Path,
    overrides: dict[str, str],
    message: str,
) -> None:
    install_aws_stub(tmp_path)
    environment = verification_environment(tmp_path, **overrides)

    result = run_script(VERIFY_ABSENT, environment)

    assert result.returncode == 1
    assert message in result.stderr


@pytest.mark.parametrize(
    "overrides",
    [
        {"s3_status": "255"},
        {"ecr_status": "255"},
        {"iam_status": "255"},
    ],
)
def test_verify_absent_distinguishes_transport_errors_from_absence(
    tmp_path: Path, overrides: dict[str, str]
) -> None:
    install_aws_stub(tmp_path)
    environment = verification_environment(tmp_path, **overrides)

    result = run_script(VERIFY_ABSENT, environment)

    assert result.returncode == 1
    assert "status 255" in result.stderr


def test_verify_absent_rejects_external_endpoint(tmp_path: Path) -> None:
    marker = tmp_path / "aws-called"
    aws = tmp_path / "aws"
    aws.write_text(f"#!/bin/sh\ntouch '{marker}'\n")
    aws.chmod(0o755)
    environment = base_environment(tmp_path, "https://logs.amazonaws.com")

    result = run_script(VERIFY_ABSENT, environment)

    assert result.returncode == 1
    assert "endpoint deve ser o AWS Emulator local em loopback" in result.stderr
    assert not marker.exists()
