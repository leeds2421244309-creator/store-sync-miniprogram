"""JWT 安全模块：签发、校验、当前用户依赖。

- 小程序端登录成功后签发 access_token（sub=user_id）。
- Web 后台同用同一套 JWT，区分仅靠 roles，不另发一套。
- JWT_SECRET 从环境变量读取，开发期默认值仅用于本地跑通，生产必须覆盖。

R10-A 密码哈希升级：
- 新密码统一使用 bcrypt（每用户随机盐，自适应 cost）。
- 旧 SHA-256+静态盐哈希保留用于渐进式迁移：登录验证成功后自动重哈希为 bcrypt。
- hash_password 永远返回 bcrypt 哈希；verify_password 自动识别两种格式。
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

import hashlib

import bcrypt
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.core.exceptions import UnauthorizedError
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)

ALGORITHM = "HS256"

# ── 密码哈希：bcrypt（新算法）──
# bcrypt 自动为每个用户生成随机盐并内置到哈希串中，无需全局静态盐。
# 60 字符输出（$2b$12$...），可直接存入 String(255) 字段。
_BCRYPT_ROUNDS = 12  # 自适应成本，2^12 轮，约 250ms/次（2026 年中端 CPU）

# ── 旧算法（仅用于兼容历史哈希，不再用于新密码）──
# 历史实现：SHA-256(静态盐 + 密码)。保留该常量仅为渐进式迁移验证。
_LEGACY_SALT = "storesync-static-salt-v1"
_BCRYPT_PREFIXES = ("$2a$", "$2b$", "$2y$")


def is_bcrypt_hash(password_hash: str) -> bool:
    """判断给定哈希串是否为 bcrypt 格式。"""
    return bool(password_hash) and password_hash.startswith(_BCRYPT_PREFIXES)


def hash_password(password: str) -> str:
    """对新密码使用 bcrypt 哈希（每用户随机盐）。

    返回值形如 ``$2b$12$...``，长度固定 60 字符。
    注意：不允许再用此函数生成 SHA-256 哈希。
    """
    pw_bytes = password.encode("utf-8")
    return bcrypt.hashpw(pw_bytes, bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """验证密码。自动识别 bcrypt 与旧 SHA-256 两种哈希格式。

    - bcrypt 哈希：用 bcrypt.checkpw 验证。
    - 旧 64 位 hex 哈希（SHA-256+静态盐）：用旧算法验证，由调用方决定是否升级。
    """
    if not password_hash:
        return False
    pw_bytes = password.encode("utf-8")
    if is_bcrypt_hash(password_hash):
        try:
            return bcrypt.checkpw(pw_bytes, password_hash.encode("utf-8"))
        except ValueError:
            return False
    # 旧 SHA-256+静态盐路径（渐进式迁移入口）
    legacy = hashlib.sha256((_LEGACY_SALT + password).encode("utf-8")).hexdigest()
    return legacy == password_hash


def needs_rehash(password_hash: Optional[str]) -> bool:
    """判断该密码哈希是否需要升级（旧格式即需要升级为 bcrypt）。"""
    if not password_hash:
        return False
    return not is_bcrypt_hash(password_hash)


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
        # R6 修复：角色从数据库实时查询，不再信任 token 中的旧 roles
        # 过滤：Role.is_deleted == 0（角色未被软删除）
        from app.models.user import Role, UserRole
        from sqlalchemy import select as _select
        role_rows = db.execute(
            _select(Role.role_code)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id, Role.is_deleted == 0)
        ).all()
        user._roles = [r[0] for r in role_rows]
        return user
    finally:
        db.close()
