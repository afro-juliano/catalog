import json
import re
import shlex
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import pytest
import yaml
from yaml.nodes import Node, SequenceNode

ROOT = Path(__file__).resolve().parents[2]
COMPOSE_PATHS = (ROOT / "compose.yaml", ROOT / "compose.test.yaml")
IMAGE_PATTERN = re.compile(r"^[a-z0-9./-]+:[^:@]+@sha256:[0-9a-f]{64}$")


class ComposeLoader(yaml.SafeLoader):
    pass


def construct_reset(loader: yaml.SafeLoader, node: Node) -> list[Any]:
    return loader.construct_sequence(cast(SequenceNode, node))


ComposeLoader.add_constructor("!reset", construct_reset)


def load_compose(path: Path) -> dict[str, Any]:
    loader = ComposeLoader(path.read_text())
    try:
        return cast(dict[str, Any], loader.get_single_data())
    finally:
        loader.dispose()


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        key, value = line.split("=", 1)
        values[key] = shlex.split(value, comments=False)[0]
    return values


def load_devcontainer() -> dict[str, Any]:
    return cast(
        dict[str, Any],
        json.loads((ROOT / ".devcontainer/devcontainer.json").read_text()),
    )


def validate_devcontainer(config: dict[str, Any]) -> None:
    assert config["remoteUser"] == "vscode"
    assert config["containerUser"] == "vscode"
    assert config["updateRemoteUserUID"] is False
    assert config["privileged"] is False
    assert config["mounts"] == []
    assert config["forwardPorts"] == []
    assert "source=${localWorkspaceFolder}" in config["workspaceMount"]
    assert "target=/workspaces/catalog" in config["workspaceMount"]
    assert "--cap-drop=ALL" in config["runArgs"]
    assert "--pids-limit=512" in config["runArgs"]
    assert "--memory=4g" in config["runArgs"]
    assert "no-new-privileges:true" in config["securityOpt"]
    assert IMAGE_PATTERN.fullmatch(config["image"])
    assert ":latest@" not in config["image"]
    for key in (
        "postCreateCommand",
        "postStartCommand",
        "postAttachCommand",
        "initializeCommand",
        "features",
    ):
        assert key not in config
    for key, value in config["containerEnv"].items():
        if key.startswith("AWS_") and key not in {
            "AWS_CONFIG_FILE",
            "AWS_SHARED_CREDENTIALS_FILE",
            "AWS_EC2_METADATA_DISABLED",
        }:
            assert value == ""
    assert config["containerEnv"]["AWS_CONFIG_FILE"] == "/dev/null"
    assert config["containerEnv"]["AWS_SHARED_CREDENTIALS_FILE"] == "/dev/null"
    assert config["containerEnv"]["AWS_EC2_METADATA_DISABLED"] == "true"


def compose_services() -> dict[str, Any]:
    services: dict[str, Any] = {}
    for path in COMPOSE_PATHS:
        if path.exists():
            loaded = load_compose(path)
            for name, config in loaded.get("services", {}).items():
                services.setdefault(name, {}).update(config)
    return services


def test_devcontainer_is_isolated() -> None:
    validate_devcontainer(load_devcontainer())


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("remoteUser", "root"),
        ("privileged", True),
        ("mounts", ["source=/var/run/docker.sock,target=/var/run/docker.sock,type=bind"]),
        ("forwardPorts", [8000]),
        ("runArgs", []),
        ("image", "mcr.microsoft.com/devcontainers/base:latest"),
    ],
)
def test_devcontainer_rejects_prohibited_configuration(key: str, value: object) -> None:
    config = deepcopy(load_devcontainer())
    config[key] = value
    with pytest.raises(AssertionError):
        validate_devcontainer(config)


def test_image_references_are_versioned_and_digest_pinned() -> None:
    versions = load_env(ROOT / "containers/versions.env")
    images = {key: value for key, value in versions.items() if key.endswith("_IMAGE")}
    assert len(images) >= 15
    for reference in images.values():
        assert IMAGE_PATTERN.fullmatch(reference), reference
        assert ":latest@" not in reference
    assert versions["SUPPORTED_ARCHITECTURES"] == "linux/amd64,linux/arm64"


@pytest.mark.parametrize(
    "reference",
    [
        "docker.io/library/python:latest",
        "docker.io/library/python:3.12.16-slim-bookworm",
        "docker.io/library/python:latest@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64",
        "docker.io/library/python:3.12.16-slim-bookworm@sha256:invalid",
    ],
)
def test_image_validation_rejects_unpinned_references(reference: str) -> None:
    assert not IMAGE_PATTERN.fullmatch(reference) or ":latest@" in reference


def test_emulator_identity_and_architecture_mapping() -> None:
    emulator = load_env(ROOT / "containers/aws-emulator/versions.env")
    assert emulator["AWS_EMULATOR_VERSION"] == "1.0.1111"
    assert emulator["AWS_EMULATOR_RELEASE"] == "v1.0.1111"
    assert emulator["AWS_EMULATOR_COMMIT"] == "7d0260587a02c6a9e6674cc59cf5a1d07cc170dc"
    assert emulator["AWS_EMULATOR_PACKAGE_ARCH_AMD64"] == "x86_64"
    assert emulator["AWS_EMULATOR_PACKAGE_ARCH_ARM64"] == "aarch64"
    assert re.fullmatch(
        r"(?:[0-9A-F]{4} ){9}[0-9A-F]{4}",
        emulator["AWS_EMULATOR_PUBLIC_KEY_FINGERPRINT"],
    )


def test_example_environment_has_no_aws_credentials() -> None:
    environment = load_env(ROOT / ".env.example")
    prohibited = {
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_SECURITY_TOKEN",
        "AWS_PROFILE",
        "AWS_ROLE_ARN",
        "AWS_WEB_IDENTITY_TOKEN_FILE",
    }
    assert prohibited.isdisjoint(environment)
    assert environment["AWS_ENDPOINT_URL"] == "https://aws-emulator:9297"
    assert environment["AWS_EC2_METADATA_DISABLED"] == "true"


def test_project_configuration_uses_python_312_without_node_toolchain() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert 'requires-python = ">=3.12,<3.13"' in pyproject
    assert "package = false" in pyproject
    assert "uv.lock" in (ROOT / ".dockerignore").read_text() or (ROOT / "uv.lock").is_file()


def test_implementation_does_not_use_prohibited_platforms() -> None:
    paths = [ROOT / "pyproject.toml", *COMPOSE_PATHS]
    for directory in ("app", "containers", "scripts", "infra", ".github"):
        paths.extend(path for path in (ROOT / directory).rglob("*") if path.is_file())
    for path in paths:
        if path.exists():
            content = path.read_text().lower()
            assert "localstack" not in content, path
            assert "testcontainers" not in content, path
            assert "node.js" not in content, path


@pytest.mark.skipif(not any(path.exists() for path in COMPOSE_PATHS), reason="Compose da T009")
def test_compose_contains_required_profiles() -> None:
    profiles = {
        profile
        for service in compose_services().values()
        for profile in service.get("profiles", [])
    }
    assert {"dev", "test", "aws-local", "observability", "infra-local"} <= profiles


@pytest.mark.skipif(not any(path.exists() for path in COMPOSE_PATHS), reason="Compose da T009")
def test_compose_preserves_network_and_container_isolation() -> None:
    for name, service in compose_services().items():
        assert service.get("privileged") is not True, name
        assert "ALL" in service.get("cap_drop", []), name
        assert "no-new-privileges:true" in service.get("security_opt", []), name
        serialized = yaml.safe_dump(service).lower()
        assert "docker.sock" not in serialized, name
        assert "podman.sock" not in serialized, name
        assert "~/.aws" not in serialized, name
        for port in service.get("ports", []):
            assert str(port).startswith("127.0.0.1:"), (name, port)
        image = service.get("image", "")
        if image and not image.startswith("${"):
            if image.startswith("catalog-"):
                assert re.fullmatch(
                    r"catalog-(?:app|aws-emulator|playwright|terraform):[a-z0-9.-]+", image
                ), (name, image)
            else:
                assert IMAGE_PATTERN.fullmatch(image), (name, image)


def test_trivy_has_only_read_capability_for_protected_rootfs_files() -> None:
    service = compose_services()["trivy"]
    assert service["cap_add"] == ["DAC_OVERRIDE"]
    assert "scan-artifacts:/scan:ro" in service["volumes"]


def test_playwright_updates_packages_and_normalizes_existing_pip_sboms() -> None:
    dockerfile = (ROOT / "containers/playwright/Dockerfile").read_text()
    assert "apt-get upgrade -y" in dockerfile
    assert "/var/lib/apt/lists/* /root/.cache/virtualenv" in dockerfile
    assert "/opt/catalog/.venv/lib/python3.12/site-packages/pip/_vendor/bom.cdx.json" in dockerfile
    assert "/usr/local/lib/python3.12/dist-packages/pip/_vendor/bom.cdx.json" in dockerfile
    assert 'component.get("name") == "setuptools"' in dockerfile
    assert 'component.get("version") == "70.3.0"' in dockerfile


def test_compose_has_healthchecks_and_isolated_test_network() -> None:
    services = compose_services()
    for name in ("app", "postgres", "aws-emulator", "prometheus", "grafana"):
        assert services[name]["healthcheck"]["test"], name
    test_config = load_compose(ROOT / "compose.test.yaml")
    assert test_config["networks"]["catalog"]["internal"] is True
    for service in test_config["services"].values():
        assert service.get("restart") != "unless-stopped"


def test_aws_clients_use_only_temporary_shared_credentials() -> None:
    services = compose_services()
    prohibited = {
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "AWS_PROFILE",
        "AWS_ROLE_ARN",
        "AWS_WEB_IDENTITY_TOKEN_FILE",
    }
    for name in ("app", "aws-cli", "terraform", "terraform-test", "contract"):
        service = services[name]
        assert prohibited.isdisjoint(service["environment"]), name
        assert "aws-client:/run/aws:ro" in service["volumes"], name
        assert service["depends_on"]["aws-bootstrap"]["condition"] == (
            "service_completed_successfully"
        ), name
        expected_endpoint = (
            "https://127.0.0.1:9297"
            if name in {"aws-cli", "terraform-test", "contract"}
            else "https://aws-emulator:9297"
        )
        assert service["environment"]["AWS_ENDPOINT_URL"] == expected_endpoint
        assert service["environment"]["AWS_EC2_METADATA_DISABLED"] == "true"
    for name in ("aws-cli", "terraform-test", "contract"):
        assert services[name]["network_mode"] == "service:aws-emulator"
        assert "networks" not in services[name]
        assert services[name]["user"] == "10001:10001"
    bootstrap = services["aws-bootstrap"]
    assert bootstrap["user"] == "10001:10001"
    assert "aws-emulator-state:/home/emulator/.aws/emulator:ro" in bootstrap["volumes"]
    assert "aws-client:/run/aws" in bootstrap["volumes"]
    assert "cat " not in bootstrap["command"][0]


def test_terraform_test_is_read_only_loopback_and_shares_emulator_network() -> None:
    service = compose_services()["terraform-test"]
    assert service["image"] == "catalog-terraform:development"
    assert service["pull_policy"] == "never"
    assert service["user"] == "10001:10001"
    assert service["network_mode"] == "service:aws-emulator"
    assert "networks" not in service
    assert ".:/workspace:ro" in service["volumes"]
    assert "./scripts/lib/infra-test.sh:/usr/local/bin/infra-test:ro" in service["volumes"]
    assert service["environment"]["AWS_ENDPOINT_URL"] == "https://127.0.0.1:9297"
    assert service["environment"]["AWS_CA_BUNDLE"] == "/run/aws/ca.crt"
    assert service["depends_on"]["aws-emulator"]["condition"] == "service_healthy"
    assert service["entrypoint"] == ["/bin/sh", "/usr/local/bin/infra-test"]
