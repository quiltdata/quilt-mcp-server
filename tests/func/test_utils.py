"""Tests for generate_signed_url. Presigning is computed locally, so these need no AWS access."""

from urllib.parse import parse_qs, urlparse

import boto3
import pytest
from botocore.config import Config
from quilt_mcp.utils.common import generate_signed_url


@pytest.fixture
def offline_s3_client(monkeypatch):
    client = boto3.client(
        "s3",
        region_name="us-east-1",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
        # SigV4 carries the lifetime as X-Amz-Expires; SigV2 would encode an absolute timestamp
        config=Config(signature_version="s3v4"),
    )
    monkeypatch.setattr("quilt_mcp.utils.common.get_s3_client", lambda: client)


def _expires_in(url: str) -> int:
    return int(parse_qs(urlparse(url).query)["X-Amz-Expires"][0])


class TestGenerateSignedUrl:
    def test_generate_signed_url_success(self, offline_s3_client, test_bucket):
        result = generate_signed_url(f"s3://{test_bucket}/README.md", 1800)

        assert isinstance(result, str)
        assert result.startswith("https://")
        assert test_bucket in result
        assert "README.md" in result
        assert _expires_in(result) == 1800

    def test_generate_signed_url_expiration_limits(self, offline_s3_client, test_bucket):
        test_s3_uri = f"s3://{test_bucket}/test-key.txt"

        assert _expires_in(generate_signed_url(test_s3_uri, 0)) == 1
        assert _expires_in(generate_signed_url(test_s3_uri, 700000)) == 7 * 24 * 60 * 60

    def test_generate_signed_url_client_unavailable(self, monkeypatch, test_bucket):
        def failing_client():
            raise RuntimeError("no credentials")

        monkeypatch.setattr("quilt_mcp.utils.common.get_s3_client", failing_client)

        assert generate_signed_url(f"s3://{test_bucket}/key") is None
