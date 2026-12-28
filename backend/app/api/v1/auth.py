"""认证路由：Web 后台登录 + 小程序微信登录 + 当前用户信息。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginResponse, WebLoginRequest, WechatLoginRequest
from app.schemas.common import ApiResponse
from app.services import auth_service

router = APIRouter()


@router.post("/auth/web-login", summary="Web 后台账号密码登录")
def web_login(body: WebLoginRequest, db: Session = Depends(get_db)):
    user, token, roles = auth_service.web_login(db, body.username, body.password)
    return ApiResponse.ok(LoginResponse(
        access_token=token,
        user_id=user.id,
        username=user.username,
        nickname=user.nickname,
        roles=roles,
    )).model_dump()


@router.post("/auth/wechat-login", summary="小程序微信登录")
async def wechat_login(body: WechatLoginRequest, db: Session = Depends(get_db)):
    user, token, roles = await auth_service.wechat_login(db, body.code)
    return ApiResponse.ok(LoginResponse(
        access_token=token,
        user_id=user.id,
        username=user.username,
        nickname=user.nickname,
        roles=roles,
    )).model_dump()


@router.get("/auth/me", summary="获取当前登录用户信息")
def me(current: User = Depends(get_current_user)):
    return ApiResponse.ok({
        "user_id": current.id,
        "username": current.username,
        "nickname": current.nickname,
        "phone": current.phone,
        "roles": getattr(current, "_roles", []),
    }).model_dump()
