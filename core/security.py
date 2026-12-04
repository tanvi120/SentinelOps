
import secrets

from dataclasses import dataclass

from fastapi import Depends, HTTPException, status
from fastapi.security import APIKeyHeader

from core.config import settings

api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)

@dataclass(frozen=True)
class AuthenticatedUser:
    username: str
    role: str

def verify_api_key(provided_key: str, expected_key: str) -> bool:
    """
    Securely compare an API key with the expected key.
    """
    if not provided_key or not expected_key:
        return False

    return secrets.compare_digest(provided_key, expected_key)

def get_current_user(
    api_key: str = Depends(api_key_header)
) -> AuthenticatedUser:
    """
    Authenticate the API key and identify the user's role.
    """

    configured_keys = [
        ("admin", "ADMIN", settings.ADMIN_API_KEY),
        ("operator", "OPERATOR", settings.OPERATOR_API_KEY),
        ("viewer", "VIEWER", settings.VIEWER_API_KEY),
    ]

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key is required",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    for username, role, expected_key in configured_keys:
        if verify_api_key(api_key, expected_key):
            return AuthenticatedUser(
                username=username,
                role=role
            )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid API key",
        headers={"WWW-Authenticate": "ApiKey"},
    )

def require_roles(*allowed_roles: str):
    """
    Restrict an endpoint to specific authenticated roles.
    """

    def role_checker(
        current_user: AuthenticatedUser = Depends(get_current_user)
    ) -> AuthenticatedUser:

        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action"
            )

        return current_user

    return role_checker

require_admin = require_roles("ADMIN")

require_operator = require_roles("ADMIN", "OPERATOR")

require_viewer = require_roles("ADMIN", "OPERATOR", "VIEWER")