import pytest

from core.url_security import UnsafeURL, validate_url


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/",
        "gopher://127.0.0.1/",
        "http://user:pass@example.com/",
        "http://example.com/#frag",
        "http:///nohost",
        "",
        "   ",
    ],
)
def test_rejects_bad_scheme_or_shape(url):
    with pytest.raises(UnsafeURL):
        validate_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://127.0.0.1:9000/health",
        "http://[::1]/",
        "http://10.0.0.5/",
        "http://192.168.1.1/",
        "http://172.16.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://0.0.0.0/",
    ],
)
def test_blocks_private_loopback_and_metadata_ips_by_default(url):
    with pytest.raises(UnsafeURL):
        validate_url(url)


def test_allowlisted_host_may_be_loopback():
    assert validate_url(
        "http://127.0.0.1:9000/health", allowed_hosts=["127.0.0.1"]
    ) == "http://127.0.0.1:9000/health"


def test_allowlist_is_exact_host_not_substring():
    with pytest.raises(UnsafeURL):
        validate_url("http://10.0.0.5/", allowed_hosts=["127.0.0.1"])


def test_allowlist_does_not_unblock_metadata_endpoint():
    # Link-local metadata address is neither global nor private/loopback.
    with pytest.raises(UnsafeURL):
        validate_url(
            "http://169.254.169.254/", allowed_hosts=["127.0.0.1"]
        )


def test_public_ip_literal_is_allowed():
    assert validate_url("http://93.184.216.34/health")


def test_invalid_port_rejected():
    with pytest.raises(UnsafeURL):
        validate_url("http://example.com:99999/")
