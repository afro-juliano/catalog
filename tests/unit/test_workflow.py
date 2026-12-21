from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "local-validation.yml"


def test_ci_reuses_canonical_commands_with_minimal_permissions() -> None:
    workflow = yaml.safe_load(WORKFLOW.read_text())
    assert workflow["permissions"] == {"contents": "read"}
    assert "id-token" not in workflow["permissions"]
    for variable in (
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_PROFILE",
    ):
        assert workflow["env"][variable] == ""

    expected_commands = {
        "unit": {"./scripts/catalog test unit"},
        "integration": {"./scripts/catalog test integration"},
        "contract": {"./scripts/catalog test contract"},
        "e2e": {"./scripts/catalog test e2e"},
        "infra": {"./scripts/catalog infra test"},
        "quality": {
            "./scripts/catalog lint",
            "./scripts/catalog typecheck",
            "./scripts/catalog infra fmt",
            "./scripts/catalog infra validate",
        },
        "scan": {"./scripts/catalog scan"},
    }
    assert set(workflow["jobs"]) == set(expected_commands)
    for job_name, commands in expected_commands.items():
        job = workflow["jobs"][job_name]
        assert job["env"]["COMPOSE_PROJECT_NAME"] == f"catalog-ci-{job_name}"
        steps = job["steps"]
        assert steps[0]["uses"] == "actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683"
        assert steps[0]["with"]["persist-credentials"] is False
        assert {step["run"] for step in steps[1:-1]} == commands
        assert steps[-1] == {
            "if": "always()",
            "run": "./scripts/catalog clean --yes",
        }
