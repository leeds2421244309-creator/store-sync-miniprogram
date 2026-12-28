"""JWT 安全模块：签发、校验、当前用户依赖。

- 小程序端登录成功后签发 access_token（sub=user_id）。
- Web 后台同用同一套 JWT，区分仅靠 roles，不另发一套。
- JWT_SECRET 从环境变量读取，开发期默认值仅用于本地跑通，生产必须覆盖。
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

import hashlib
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.core.exceptions import UnauthorizedError
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)

ALGORITHM = "HS256"

# 密码哈希 salt（开发期固定，上线前可换成每用户随机 salt 存库）
_PASSWORD_SALT = "storesync-static-salt-v1"


def hash_password(password: str) -> str:
    return hashlib.sha256((_PASSWORD_SALT + password).encode("utf-8")).hexdigest()


def verify_password(password: str, password_hash: str) -> bool:
    return hash_password(password) == password_hash


def create_access_token(user_id: int, role_codes: list[str]) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "roles": role_codes,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("登录已过期，请重新登录")
    except jwt.PyJWTError:
        raise UnauthorizedError("登录状态无效，请重新登录")


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> User:
    """FastAPI 依赖：从 Authorization: Bearer <token> 解析当前用户，查库并校验状态。"""
    from app.db.session import SessionLocal  # 延迟导入避免循环依赖

    if credentials is None or not credentials.credentials:
        raise UnauthorizedError()
    payload = decode_access_token(credentials.credentials)
    user_id = int(payload.get("sub", 0))
    if user_id <= 0:
        raise UnauthorizedError()

    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if user is None or user.is_deleted == 1:
            raise UnauthorizedError("账号不存在或已注销")
        if user.status != 1:
            raise UnauthorizedError("账号已被禁用")
        # 把 token 里的 roles 挂到对象上，供 permissions.py 使用
        user._roles = payload.get("roles", [])  # type: ignore[attr-defined]
        return user
    finally:
        db.close()
