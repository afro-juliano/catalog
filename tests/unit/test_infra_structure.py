import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import pytest

ROOT = Path(__file__).resolve().parents[2]
MATRIX_PATH = ROOT / "tests/contract/aws_emulator_matrix.json"
SPEC_PATH = ROOT / "specs/002-aws-emulator/spec.md"
ALLOWED_MODULES = {"provider", "image_bucket", "app_repository", "app_log_group"}
BASELINE = {
    "emulator_version": "1.0.1111",
    "emulator_commit": "7d0260587a02c6a9e6674cc59cf5a1d07cc170dc",
    "manifest_commit": "5861b9208a1a9c5665cd634c68f00fb562bc7088",
    "provider_version": "6.22.0",
}
FIDELITY_EVIDENCE = {
    "cloudwatch__dynamodb__ecr__events__iam__logs__s3__secretsmanager__sns__sqs__ssm.provider-refresh-discipline-23-resource-types",
    "ecr.create-describe-delete-repository",
    "ecr.lifecycle-policy-round-trip",
    "ecr.tag-resource-and-untag",
    "logs.create-log-group-visible-in-describe",
    "logs.tag-resource-arn-then-list",
    "s3.bucket-encryption-config-lifecycle",
    "s3.public-access-block",
}


def load_matrix() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(MATRIX_PATH.read_text()))


def validate_matrix(matrix: dict[str, Any]) -> None:
    for key, value in BASELINE.items():
        assert matrix[key] == value

    modules = matrix["modules"]
    assert set(modules) == ALLOWED_MODULES
    specification = SPEC_PATH.read_text()
    terraform_matrix = specification.split("### 7.7 ", 1)[1].split("\n## 8.", 1)[0]
    for module in modules.values():
        assert module["purpose"].strip()
        operations = module["operations"]
        names = [operation["name"] for operation in operations]
        assert len(names) == len(set(names))
        for operation in operations:
            assert f"`{operation['name']}`" in terraform_matrix
            assert operation["manifest"] in {"sim", "ausente"}
            assert operation["local"] in {"aprovado", "pendente"}
            assert operation["real"] == "pendente"

    evidence = matrix["fidelity_evidence"]
    evidence_ids = [item["unit_id"] for item in evidence]
    assert set(evidence_ids) == FIDELITY_EVIDENCE
    assert len(evidence_ids) == len(set(evidence_ids))
    assert all(item["outcome"] == "pass" for item in evidence)


def test_emulator_matrix_matches_baseline_spec_and_pending_real_validation() -> None:
    validate_matrix(load_matrix())


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("emulator_version", "1.0.1112"),
        ("emulator_commit", "0" * 40),
        ("manifest_commit", "0" * 40),
        ("provider_version", "6.75.0"),
    ],
)
def test_emulator_matrix_rejects_baseline_drift(field: str, value: str) -> None:
    matrix = load_matrix()
    matrix[field] = value
    with pytest.raises(AssertionError):
        validate_matrix(matrix)


def test_emulator_matrix_rejects_unknown_module() -> None:
    matrix = load_matrix()
    matrix["modules"]["unexpected"] = matrix["modules"].pop("provider")
    with pytest.raises(AssertionError):
        validate_matrix(matrix)


def test_emulator_matrix_rejects_duplicate_operation() -> None:
    matrix = load_matrix()
    operations = matrix["modules"]["image_bucket"]["operations"]
    operations.append(deepcopy(operations[0]))
    with pytest.raises(AssertionError):
        validate_matrix(matrix)


def test_emulator_matrix_rejects_operation_absent_from_normative_spec() -> None:
    matrix = load_matrix()
    matrix["modules"]["image_bucket"]["operations"][0]["name"] = "s3:PutObject"
    with pytest.raises(AssertionError):
        validate_matrix(matrix)


@pytest.mark.parametrize(
    ("field", "value"),
    [("purpose", ""), ("local", "desconhecido"), ("real", "aprovado")],
)
def test_emulator_matrix_rejects_invalid_scope_or_result(field: str, value: str) -> None:
    matrix = load_matrix()
    if field == "purpose":
        matrix["modules"]["image_bucket"][field] = value
    else:
        matrix["modules"]["image_bucket"]["operations"][0][field] = value
    with pytest.raises(AssertionError):
        validate_matrix(matrix)


def test_trivy_ignorefiles_contain_only_approved_exceptions() -> None:
    common = ROOT / "containers/trivy/.trivyignore"
    terraform = ROOT / "containers/trivy/terraform.trivyignore"
    assert common.read_text().splitlines() == ["AVD-AWS-0132"]
    assert terraform.read_text().splitlines() == [
        "AVD-AWS-0132",
        "CVE-2026-97044",
        "CVE-2026-97048",
        "CVE-2026-97049",
        "CVE-2026-97053",
    ]


def test_provider_locks_and_offline_mirror_are_reproducible() -> None:
    lock_paths = (
        ROOT / "containers/terraform/.terraform.lock.hcl",
        ROOT / "infra/envs/local/.terraform.lock.hcl",
        ROOT / "infra/envs/aws/.terraform.lock.hcl",
    )
    locks = [path.read_text() for path in lock_paths]
    assert len(set(locks)) == 1
    assert 'provider "registry.terraform.io/hashicorp/aws"' in locks[0]
    assert 'version     = "6.22.0"' in locks[0]
    assert 'constraints = "6.22.0"' in locks[0]
    assert locks[0].count('"h1:') == 2

    for path in (
        ROOT / "containers/terraform/providers.tf",
        ROOT / "infra/envs/local/main.tf",
        ROOT / "infra/envs/aws/main.tf",
    ):
        content = path.read_text()
        assert 'source  = "hashicorp/aws"' in content
        assert 'version = "6.22.0"' in content

    dockerfile = (ROOT / "containers/terraform/Dockerfile").read_text()
    assert "terraform -chdir=/tmp/catalog-provider providers mirror" in dockerfile
    assert "TF_CLI_CONFIG_FILE=/etc/terraform.rc" in dockerfile
    assert dockerfile.rstrip().endswith("USER 10001:10001")
    mirror = (ROOT / "containers/terraform/terraform.rc").read_text()
    assert "filesystem_mirror" in mirror
    assert 'path    = "/opt/terraform/providers"' in mirror
    assert 'include = ["registry.terraform.io/hashicorp/aws"]' in mirror
    assert 'exclude = ["registry.terraform.io/hashicorp/aws"]' in mirror


def test_environments_compose_the_same_modules_without_remote_backend() -> None:
    expected_modules = ["image_bucket", "app_repository", "app_log_group"]
    local = (ROOT / "infra/envs/local/main.tf").read_text()
    aws = (ROOT / "infra/envs/aws/main.tf").read_text()
    for content in (local, aws):
        assert re.findall(r'module "([^"]+)"', content) == expected_modules
        assert 'backend "' not in content
        for tag in ("Project", "Environment", "Owner", "ManagedBy"):
            assert re.search(rf"^\s+{tag}\s+=", content, re.MULTILINE)

    assert local.count('= "https://127.0.0.1:9297"') == 4
    assert "s3_use_path_style      = true" in local
    assert "skip_region_validation = true" in local
    assert 'bucket_name = "catalog-local-images"' in local
    assert 'repository_name = "catalog-local/app"' in local
    assert 'log_group_name = "/catalog/local/app"' in local
    assert "endpoints" not in aws
    assert "127.0.0.1" not in aws
    assert "skip_region_validation" not in aws


def test_image_bucket_has_private_encryption_ownership_and_outputs() -> None:
    content = (ROOT / "infra/modules/image_bucket/main.tf").read_text()
    assert 'object_ownership = "BucketOwnerEnforced"' in content
    for attribute in (
        "block_public_acls",
        "block_public_policy",
        "ignore_public_acls",
        "restrict_public_buckets",
    ):
        assert f"{attribute}" in content
        assert re.search(rf"{attribute}\s+= true", content)
    assert 'blocked_encryption_types = ["SSE-C"]' in content
    assert 'sse_algorithm = "AES256"' in content
    assert "force_destroy" not in content
    outputs = (ROOT / "infra/modules/image_bucket/outputs.tf").read_text()
    assert set(re.findall(r'output "([^"]+)"', outputs)) == {"bucket_name", "bucket_arn"}


def test_ecr_repository_has_immutable_scanned_images_and_lifecycle() -> None:
    content = (ROOT / "infra/modules/app_repository/main.tf").read_text()
    assert 'image_tag_mutability = "IMMUTABLE"' in content
    assert "scan_on_push = true" in content
    assert 'encryption_type = "AES256"' in content
    assert 'tagStatus   = "any"' in content
    assert 'countType   = "imageCountMoreThan"' in content
    assert "countNumber = 10" in content
    outputs = (ROOT / "infra/modules/app_repository/outputs.tf").read_text()
    assert set(re.findall(r'output "([^"]+)"', outputs)) == {
        "repository_name",
        "repository_arn",
        "repository_url",
    }


def test_log_group_has_one_day_retention_and_outputs() -> None:
    content = (ROOT / "infra/modules/app_log_group/main.tf").read_text()
    variables = (ROOT / "infra/modules/app_log_group/variables.tf").read_text()
    assert "retention_in_days = var.retention_in_days" in content
    assert "default     = 1" in variables
    assert "condition     = var.retention_in_days == 1" in variables
    assert "kms_key_id" not in content
    outputs = (ROOT / "infra/modules/app_log_group/outputs.tf").read_text()
    assert set(re.findall(r'output "([^"]+)"', outputs)) == {
        "log_group_name",
        "log_group_arn",
    }


def test_all_modules_validate_required_nonempty_tags() -> None:
    for module in ALLOWED_MODULES - {"provider"}:
        variables = (ROOT / f"infra/modules/{module}/variables.tf").read_text()
        assert '["Project", "Environment", "Owner", "ManagedBy"]' in variables
        assert 'trimspace(value) != ""' in variables
