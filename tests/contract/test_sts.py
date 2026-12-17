import boto3
import pytest
from botocore.client import BaseClient
from botocore.config import Config
from botocore.exceptions import ClientError


def sts_client(**overrides: object) -> BaseClient:
    return boto3.client("sts", config=Config(retries={"max_attempts": 1}), **overrides)


def test_sts_returns_emulator_account() -> None:
    identity = sts_client().get_caller_identity()
    assert identity["Account"] == "000000000000"


def test_sts_rejects_invalid_temporary_credentials() -> None:
    client = sts_client(
        aws_access_key_id="invalid",
        aws_secret_access_key="invalid",
        aws_session_token="",
    )
    with pytest.raises(ClientError):
        client.get_caller_identity()
