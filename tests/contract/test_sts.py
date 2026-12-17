import boto3
import pytest
from botocore.config import Config
from botocore.exceptions import ClientError


def test_sts_returns_emulator_account() -> None:
    client = boto3.client("sts", config=Config(retries={"max_attempts": 1}))
    identity = client.get_caller_identity()
    assert identity["Account"] == "000000000000"


def test_sts_rejects_invalid_temporary_credentials() -> None:
    client = boto3.client(
        "sts",
        aws_access_key_id="invalid",
        aws_secret_access_key="invalid",
        aws_session_token="",
        config=Config(retries={"max_attempts": 1}),
    )
    with pytest.raises(ClientError):
        client.get_caller_identity()
