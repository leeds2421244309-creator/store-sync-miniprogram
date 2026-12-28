"""认证相关请求/响应 Schema。"""

from typing import Optional

from pydantic import BaseModel, Field


class WebLoginRequest(BaseModel):
    username: str = Field(..., description="登录用户名")
    password: str = Field(..., description="登录密码")


class WechatLoginRequest(BaseModel):
    code: str = Field(..., description="微信 wx.login 返回的 code")


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    username: Optional[str] = None
    nickname: Optional[str] = None
    roles: list[str] = []
