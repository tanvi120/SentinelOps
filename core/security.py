
import secrets


def verify_api_key(provided_key: str, expected_key: str) -> bool:
    """
    Securely compare an API key with the expected key.
    """
    if not provided_key or not expected_key:
        return False

    return secrets.compare_digest(provided_key, expected_key)
