"""认证业务逻辑：Web 账号密码登录 + 微信 code2session 登录。"""

from typing import Optional

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import UnauthorizedError
from app.core.security import create_access_token, needs_rehash, hash_password, verify_password
from app.models.user import Role, User, UserRole


def _load_user_roles(db: Session, user_id: int) -> list[str]:
    """查询用户的角色编码列表。"""
    rows = db.execute(
        select(Role.role_code)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
    ).all()
    return [r[0] for r in rows]


def web_login(db: Session, username: str, password: str) -> tuple[User, str, list[str]]:
    """Web 后台账号密码登录，返回 (user, token, roles)。

    R10-A 渐进式密码迁移：
    - 旧 SHA-256 哈希验证成功后，立即用 bcrypt 重哈希并落库。
    - 升级失败不阻断登录：回滚该字段变更，保留旧哈希继续工作。
    - 密码错误时不触发升级。
    - 仅当发生密码升级时才 commit；纯登录路径保持只读，不引入写库副作用。
    """
    user = db.execute(select(User).where(User.username == username, User.is_deleted == 0)).scalar_one_or_none()
    if user is None or user.password_hash is None:
        raise UnauthorizedError("用户名或密码错误")
    if not verify_password(password, user.password_hash):
        raise UnauthorizedError("用户名或密码错误")
    if user.status != 1:
        raise UnauthorizedError("账号已被禁用")

    # R10-A：旧格式哈希自动升级为 bcrypt
    upgraded = False
    if needs_rehash(user.password_hash):
        try:
            user.password_hash = hash_password(password)
            db.flush()
            upgraded = True
        except Exception:
            # 升级失败不阻断本次登录；回滚字段变更，保留旧哈希
            db.rollback()
            user = db.execute(select(User).where(User.username == username, User.is_deleted == 0)).scalar_one_or_none()
            if user is None:
                raise UnauthorizedError("用户名或密码错误")

    roles = _load_user_roles(db, user.id)
    token = create_access_token(user.id, roles)

    # 仅在密码升级时提交，避免给纯登录路径引入写库副作用
    if upgraded:
        db.commit()

    return user, token, roles


async def wechat_login(db: Session, code: str) -> tuple[User, str, list[str]]:
    """小程序 code2session 登录。未配置 Secret 时抛错提示。"""
    if not settings.WECHAT_APPID or not settings.WECHAT_SECRET:
        raise UnauthorizedError("微信登录尚未配置（WECHAT_APPID/WECHAT_SECRET）")

    url = "https://api.weixin.qq.com/sns/jscode2session"
    params = {
        "appid": settings.WECHAT_APPID,
        "secret": settings.WECHAT_SECRET,
        "js_code": code,
        "grant_type": "authorization_code",
    }
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(url, params=params)
        data = resp.json()
    if "openid" not in data:
        raise UnauthorizedError(f"微信登录失败：{data.get('errmsg', '未知错误')}")

    openid = data["openid"]
    user = db.execute(select(User).where(User.openid == openid, User.is_deleted == 0)).scalar_one_or_none()
    if user is None:
        # 首次登录：自动创建用户（待后续绑定手机号/门店注册）
        user = User(openid=openid, union_id=data.get("unionid"), status=1)
        db.add(user)
        db.flush()
    roles = _load_user_roles(db, user.id)
    token = create_access_token(user.id, roles)
    return user, token, roles
