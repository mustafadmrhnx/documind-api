"""Security utilities: Password hashing, JWT tokens, Rate limiting"""

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import (
    APIKeyHeader,
    OAuth2PasswordBearer,
)
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models.user import APIKey, User, UserRole

pwd_context = CryptContext(schemes=["bcrypt_sha256", "bcrypt"], deprecated="auto")

oauth2_scheme = OAuth2PasswordBearer(auto_error=False, tokenUrl=f"{settings.API_V1_STR}/auth/login")

ACCESS_TOKEN_EXPIRE = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
REFRESH_TOKEN_EXPIRE = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)


class TokenData(BaseModel):
    user_id: int | None = None
    email: str | None = None
    role: UserRole | None = None
    token_type: str = "access"


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    to_encode = dict(data, sub=str(data["sub"]))
    expire = datetime.now(timezone.utc) + (expires_delta or ACCESS_TOKEN_EXPIRE)
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(data: dict) -> str:
    to_encode = dict(data, sub=str(data["sub"]))
    expire = datetime.now(timezone.utc) + REFRESH_TOKEN_EXPIRE
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> TokenData:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return TokenData(
            user_id=payload.get("sub"),
            email=payload.get("email"),
            role=UserRole(payload.get("role")) if payload.get("role") else None,
            token_type=payload.get("type", "access"),
        )
    except (JWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Geçersiz veya süresi dolmuş token",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
    key: Annotated[str | None, Depends(APIKeyHeader(name="X-API-Key", auto_error=False))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    if token:
        claims = decode_token(token)
        if claims.token_type != "access":
            raise HTTPException(401, "Geçersiz token türü")
        user = await db.get(User, claims.user_id)
    elif key:
        now = datetime.now(timezone.utc)
        record = await db.scalar(
            select(APIKey).where(
                APIKey.key_prefix == key.partition(".")[0],
                APIKey.is_active.is_(True),
                (APIKey.expires_at.is_(None) | (APIKey.expires_at > now)),
            )
        )
        if not record or not verify_password(key, record.key_hash):
            raise HTTPException(401, "Geçersiz API anahtarı")
        user = await db.get(User, record.user_id)
        record.last_used_at = now
        await db.commit()
    else:
        raise HTTPException(401, "Giriş gerekli", headers={"WWW-Authenticate": "Bearer"})

    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Kullanıcı bulunamadı veya pasif")

    return user


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Pasif kullanıcı")
    return current_user


def require_roles(*allowed_roles: UserRole):
    """Dependency factory for role-based access control"""

    async def role_checker(
        current_user: Annotated[User, Depends(get_current_active_user)],
    ) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bu işlem için yetkiniz yok",
            )
        return current_user

    return role_checker


# Common role dependencies
require_admin = require_roles(UserRole.ADMIN)
require_user_or_admin = require_roles(UserRole.USER, UserRole.ADMIN)
