import json
import re
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import pytest

ROOT = Path(__file__).resolve().parents[2]
MATRIX_PATH = ROOT / "tests/contract/aws_emulator_matrix.json"
SPEC_PATH = ROOT / "specs/002-aws-emulator/spec.md"
REUSABLE_MODULES = (
    "image_bucket",
    "app_repository",
    "app_log_group",
    "network",
    "ecs_iam",
    "ecs_service",
)
ALLOWED_MODULES = {
    "provider",
    *REUSABLE_MODULES,
    "bootstrap",
    "teardown_inventory",
}
BASELINE = {
    "emulator_version": "1.0.1111",
    "emulator_commit": "7d0260587a02c6a9e6674cc59cf5a1d07cc170dc",
    "manifest_commit": "5861b9208a1a9c5665cd634c68f00fb562bc7088",
    "provider_version": "6.22.0",
}
FIDELITY_EVIDENCE = {
    "budgets.create-describe-budget-fields-roundtrip",
    "budgets.create-notification-and-subscriber-roundtrip",
    "budgets.delete-budget-removes-resource",
    "budgets.tag-resource-and-list-tags-roundtrip",
    "cloudwatch__dynamodb__ecr__events__iam__logs__s3__secretsmanager__sns__sqs__ssm.provider-refresh-discipline-23-resource-types",
    "ec2.asgssh-subnet-map-public-ip-on-launch-defaults-false-and-round-trips",
    "ec2.delete-tags-removes-tag",
    "ec2.delete-vpc-with-attached-igw-dependency-violation-rejected",
    "ec2.delete-vpc-with-subnet-fails-dependency-violation",
    "ec2.deleted-security-group-rejects-every-rule-mutation",
    "ec2.route-table-routes-read-back-with-origin-and-state-beside-the-local-routes",
    "ecr.create-describe-delete-repository",
    "ecr.lifecycle-policy-round-trip",
    "ecr.tag-resource-and-untag",
    "ecs.cluster-lifecycle-active-to-deleted",
    "ecs.delete-task-definitions-batch-deletes-inactive-revisions-and-reports-the-active-one",
    "ecs.register-taskdef-unicode-tags-round-trip",
    "ecs.service-converges-running-count-to-desired",
    "ecs.service-create-active-state",
    "iam.attach-list-role-policies",
    "iam.create-get-policy",
    "iam.create-get-role",
    "iam.create-role-with-tags",
    "iam.delete-policy",
    "iam.delete-role",
    "iam.e2e-oidc-client-id-federation-workflow",
    "iam.oidc-provider-tag-lifecycle",
    "iam.oidc-thumbprint-list-order-round-trip",
    "iam.policy-tag-lifecycle",
    "logs.create-log-group-visible-in-describe",
    "logs.tag-resource-arn-then-list",
    "resourcegroupstaggingapi.resource-type-filter-narrows-tag-query",
    "resourcegroupstaggingapi.tag-filter-finds-resources-across-two-services",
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
    matrix["modules"]["image_bucket"]["operations"][0]["name"] = "s3:CopyObject"
    with pytest.raises(AssertionError):
        validate_matrix(matrix)


@pytest.mark.parametrize(
    ("field", "value"),
    [("purpose", ""), ("local", "desconhecido"), ("real", "aprovado")],
)
def test_emulator_matrix_rejects_invalid_scope_or_result(
    field: str, value: str
) -> None:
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
    assert common.read_text().splitlines() == [
        "AVD-AWS-0036",
        "AVD-AWS-0104",
        "AVD-AWS-0132",
    ]
    assert terraform.read_text().splitlines() == [
        "AVD-AWS-0036",
        "AVD-AWS-0104",
        "AVD-AWS-0132",
        "CVE-2026-97044",
        "CVE-2026-97048",
        "CVE-2026-97049",
        "CVE-2026-97053",
    ]


def test_checkov_skip_list_contains_only_approved_laboratory_exceptions() -> None:
    scan_script = (ROOT / "scripts/lib/scan.sh").read_text()
    match = re.search(
        r"--directory /workspace/infra --framework terraform \\\n\s+--skip-check ([^\s\\]+)",
        scan_script,
    )
    assert match is not None
    skips = match.group(1).split(",")
    assert skips == [
        "CKV_DOCKER_2",
        "CKV_DOCKER_7",
        "CKV_AWS_158",
        "CKV_AWS_338",
        "CKV_AWS_136",
        "CKV_AWS_18",
        "CKV2_AWS_61",
        "CKV_AWS_21",
        "CKV2_AWS_62",
        "CKV_AWS_144",
        "CKV_AWS_145",
        "CKV_AWS_65",
        "CKV_AWS_333",
        "CKV2_AWS_11",
        "CKV2_AWS_5",
    ]


def test_provider_locks_and_offline_mirror_are_reproducible() -> None:
    lock_paths = (
        ROOT / "containers/terraform/.terraform.lock.hcl",
        ROOT / "infra/envs/local/.terraform.lock.hcl",
        ROOT / "infra/envs/aws/.terraform.lock.hcl",
        ROOT / "infra/bootstrap/.terraform.lock.hcl",
    )
    locks = [path.read_text() for path in lock_paths]
    assert len(set(locks)) == 1
    assert 'provider "registry.terraform.io/hashicorp/aws"' in locks[0]
    assert 'version     = "6.22.0"' in locks[0]
    assert 'constraints = "6.22.0"' in locks[0]
    assert locks[0].count('"h1:') == 2
    assert not (ROOT / "infra/bootstrap/.gitkeep").exists()

    for path in (
        ROOT / "containers/terraform/providers.tf",
        ROOT / "infra/envs/local/main.tf",
        ROOT / "infra/envs/aws/main.tf",
        ROOT / "infra/bootstrap/main.tf",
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


def test_environments_compose_the_same_modules_and_isolate_endpoints() -> None:
    expected_modules = list(REUSABLE_MODULES)
    local = (ROOT / "infra/envs/local/main.tf").read_text()
    aws = (ROOT / "infra/envs/aws/main.tf").read_text()
    for content in (local, aws):
        assert re.findall(r'module "([^"]+)"', content) == expected_modules
        for tag in ("Project", "Environment", "Owner", "ManagedBy"):
            assert re.search(rf"^\s+{tag}\s+=", content, re.MULTILINE)

    assert 'backend "' not in local
    assert local.count('= "https://127.0.0.1:9297"') == 7
    assert "s3_use_path_style      = true" in local
    assert "skip_region_validation = true" in local
    assert 'bucket_name = "catalog-local-images"' in local
    assert 'repository_name = "catalog-local/app"' in local
    assert 'log_group_name = "/catalog/local/app"' in local
    assert 'operator_cidr = "192.0.2.1/32"' in local

    assert 'backend "s3"' in aws
    assert "use_lockfile = true" in aws
    assert "endpoints" not in aws
    assert "127.0.0.1" not in aws
    assert "skip_region_validation" not in aws


def test_infra_excludes_forbidden_paid_or_out_of_scope_aws_resources() -> None:
    forbidden = (
        "aws_nat_gateway",
        "aws_lb",
        "aws_alb",
        "aws_db_instance",
        "aws_rds_cluster",
        "aws_efs_file_system",
        "aws_route53_",
        "aws_cloudfront_",
        "aws_dynamodb_table",
        "aws_kms_key",
    )
    for tf_file in sorted((ROOT / "infra").rglob("*.tf")):
        content = tf_file.read_text()
        for resource_type in forbidden:
            assert resource_type not in content, f"{resource_type} encontrado em {tf_file}"


def test_image_bucket_has_private_encryption_ownership_and_outputs() -> None:
    content = (ROOT / "infra/modules/image_bucket/main.tf").read_text()
    assert 'object_ownership = "BucketOwnerEnforced"' in content
    for attribute in (
        "block_public_acls",
        "block_public_policy",
        "ignore_public_acls",
        "restrict_public_buckets",
    ):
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


def test_network_restricts_operator_ingress_default_sg_and_egress() -> None:
    content = (ROOT / "infra/modules/network/main.tf").read_text()
    variables = (ROOT / "infra/modules/network/variables.tf").read_text()
    outputs = (ROOT / "infra/modules/network/outputs.tf").read_text()
    assert 'resource "aws_default_security_group" "default"' in content
    assert "map_public_ip_on_launch = false" in content
    assert "enable_dns_support   = true" in content
    assert "enable_dns_hostnames = true" in content
    assert "cidr_ipv4         = var.operator_cidr" in content
    assert 'ip_protocol       = "-1"' not in content
    assert 'var.operator_cidr != "0.0.0.0/0"' in variables
    assert set(re.findall(r'output "([^"]+)"', outputs)) == {
        "vpc_id",
        "public_subnet_id",
        "internet_gateway_id",
        "route_table_id",
        "security_group_id",
    }


def test_ecs_iam_scopes_execution_and_task_permissions() -> None:
    content = (ROOT / "infra/modules/ecs_iam/main.tf").read_text()
    outputs = (ROOT / "infra/modules/ecs_iam/outputs.tf").read_text()
    assert 'Service = "ecs-tasks.amazonaws.com"' in content
    assert "AdministratorAccess" not in content
    assert '"*:*"' not in content
    assert "Resource = var.ecr_repository_arn" in content
    assert 'Resource = "${var.log_group_arn}:*"' in content
    assert "Resource = var.image_bucket_arn" in content
    assert 'Resource = "${var.image_bucket_arn}/*"' in content
    assert set(re.findall(r'output "([^"]+)"', outputs)) == {
        "execution_role_arn",
        "execution_role_name",
        "task_role_arn",
        "task_role_name",
        "execution_policy_arn",
        "task_policy_arn",
    }


def test_ecs_service_defines_fargate_walking_skeleton_with_postgres_sidecar() -> None:
    content = (ROOT / "infra/modules/ecs_service/main.tf").read_text()
    variables = (ROOT / "infra/modules/ecs_service/variables.tf").read_text()
    outputs = (ROOT / "infra/modules/ecs_service/outputs.tf").read_text()
    assert 'network_mode             = "awsvpc"' in content
    assert 'requires_compatibilities = ["FARGATE"]' in content
    assert 'name  = "containerInsights"' in content
    assert 'value = "disabled"' in content
    assert 'name                   = "postgres"' in content
    assert 'name                   = "app"' in content
    assert "readonlyRootFilesystem = true" in content
    assert 'condition     = "HEALTHY"' in content
    assert 'logDriver = "awslogs"' in content
    assert "enable_execute_command             = false" in content
    assert "assign_public_ip = true" in content
    assert "var.desired_count == 0 || var.desired_count == 1" in variables
    assert 'strcontains(var.postgres_image, "@sha256:")' in variables
    assert "sensitive   = true" in variables
    assert set(re.findall(r'output "([^"]+)"', outputs)) == {
        "cluster_name",
        "cluster_arn",
        "task_definition_arn",
        "service_name",
        "service_arn",
    }


def test_bootstrap_defines_state_bucket_oidc_and_one_dollar_budget() -> None:
    content = (ROOT / "infra/bootstrap/main.tf").read_text()
    variables = (ROOT / "infra/bootstrap/variables.tf").read_text()
    outputs = (ROOT / "infra/bootstrap/outputs.tf").read_text()
    assert 'resource "aws_s3_bucket" "terraform_state"' in content
    assert 'object_ownership = "BucketOwnerEnforced"' in content
    assert 'blocked_encryption_types = ["SSE-C"]' in content
    assert 'url             = "https://token.actions.githubusercontent.com"' in content
    assert '"token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"' in content
    assert '"token.actions.githubusercontent.com:sub" = var.github_allowed_subjects' in content
    assert '"iam:PassedToService" = "ecs-tasks.amazonaws.com"' in content
    assert "AdministratorAccess" not in content
    assert 'resource "aws_budgets_budget" "lab_cost"' in content
    assert 'limit_unit   = "USD"' in content
    assert 'default     = "1"' in variables
    assert 'subject != "*"' in variables
    assert 'subject != "repo:*"' in variables
    assert set(re.findall(r'output "([^"]+)"', outputs)) == {
        "state_bucket_name",
        "state_bucket_arn",
        "github_oidc_provider_arn",
        "github_actions_role_arn",
        "budget_name",
    }


def test_all_modules_validate_required_nonempty_tags() -> None:
    for module in REUSABLE_MODULES:
        variables = (ROOT / f"infra/modules/{module}/variables.tf").read_text()
        assert '["Project", "Environment", "Owner", "ManagedBy"]' in variables
        assert 'trimspace(value) != ""' in variables
