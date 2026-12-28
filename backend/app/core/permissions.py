"""权限依赖。

Q6 决策（2026-12-28 用户确认）：
- 同一套 Web 后台页面/API，服务商(provider)可看可操作；
- 品牌管理员(brand_admin)同页面**只读**，不开任何写权限；
- 门店用户(store_user)在小程序端，不走后台守卫。

实现方式：web_guard 按 HTTP 方法区分读写——
- 读（GET/HEAD/OPTIONS）：provider / brand_admin 均可通过；
- 写（POST/PUT/PATCH/DELETE）：仅 provider。
"""

from typing import Iterable

from fastapi import Depends, Request

from app.core.exceptions import ForbiddenError
from app.core.security import get_current_user

PROVIDER = "provider"
BRAND_ADMIN = "brand_admin"
STORE_USER = "store_user"

_READ_METHODS = {"GET", "HEAD", "OPTIONS"}


def get_user_roles(user) -> list[str]:
    return list(getattr(user, "_roles", []))


def has_any_role(user, *roles: str) -> bool:
    user_roles = get_user_roles(user)
    return any(r in user_roles for r in roles)


async def web_guard(request: Request, user=Depends(get_current_user)):
    """Web 后台读写守卫。brand_admin 只读，provider 读写。"""
    user_roles = get_user_roles(user)
    if not any(r in (PROVIDER, BRAND_ADMIN) for r in user_roles):
        raise ForbiddenError("无权访问管理后台")
    if request.method not in _READ_METHODS and PROVIDER not in user_roles:
        raise ForbiddenError("品牌管理员为只读角色，无操作权限")
    return user


async def require_provider(request: Request, user=Depends(get_current_user)):
    """强校验：仅服务商可用（用于必须写操作的接口，如发布任务、审核）。"""
    if PROVIDER not in get_user_roles(user):
        raise ForbiddenError("仅服务商可执行此操作")
    return user


async def require_store_user(request: Request, user=Depends(get_current_user)):
    """小程序端守卫：门店用户。"""
    if STORE_USER not in get_user_roles(user):
        raise ForbiddenError("请使用门店账号访问")
    return user
