"""Verifikasi JWT stateless dan proteksi endpoint internal untuk Catalog Service."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
    OAuth2PasswordBearer,
)
import jwt
from jwt.exceptions import InvalidTokenError

from config import ALGORITHM, IDENTITY_SERVICE_URL, INTERNAL_API_KEY, SECRET_KEY

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{IDENTITY_SERVICE_URL}/auth/token", auto_error=False
)
manual_bearer_scheme = HTTPBearer(
    scheme_name="ManualBearerToken",
    description="Tempel nilai access_token dari POST /auth/token tanpa awalan 'Bearer '.",
    auto_error=False,
)


@dataclass
class TokenUser:
    username: str
    user_id: int
    role: str
    supplier_id: int | None


def get_current_token_user(
    oauth2_token: Annotated[str | None, Depends(oauth2_scheme)],
    manual_credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(manual_bearer_scheme)
    ],
) -> TokenUser:
    """Validasi JWT secara stateless tanpa mengakses database Identity Service."""
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token tidak valid atau sudah kedaluwarsa",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = oauth2_token or (
        manual_credentials.credentials if manual_credentials is not None else None
    )
    if token is None:
        raise credentials_error

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        user_id = payload.get("user_id")
        role = payload.get("role")
        supplier_id = payload.get("supplier_id")
        if (
            not isinstance(username, str)
            or not isinstance(user_id, int)
            or not isinstance(role, str)
        ):
            raise credentials_error
    except InvalidTokenError as exc:
        raise credentials_error from exc

    return TokenUser(
        username=username,
        user_id=user_id,
        role=role,
        supplier_id=supplier_id if isinstance(supplier_id, int) else None,
    )


def require_roles(*allowed_roles: str):
    def role_checker(
        current_user: Annotated[TokenUser, Depends(get_current_token_user)],
    ) -> TokenUser:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Role Anda tidak diizinkan mengakses fitur ini",
            )
        return current_user

    return role_checker


def verify_internal_key(
    x_internal_key: Annotated[str | None, Header()] = None,
) -> None:
    if x_internal_key != INTERNAL_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Kunci internal antar-service tidak valid",
        )
