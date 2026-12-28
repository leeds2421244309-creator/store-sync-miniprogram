"""品牌相关请求/响应 Schema。"""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class BrandCreateRequest(BaseModel):
    brand_name: str = Field(..., max_length=128, description="品牌名称")
    brand_code: Optional[str] = Field(None, max_length=64, description="品牌编码")
    description: Optional[str] = Field(None, max_length=512, description="品牌描述")
    logo_url: Optional[str] = Field(None, max_length=512, description="品牌Logo")
    contact_name: Optional[str] = Field(None, max_length=64, description="品牌联系人")
    contact_phone: Optional[str] = Field(None, max_length=20, description="品牌联系电话")


class BrandUpdateRequest(BaseModel):
    brand_name: Optional[str] = Field(None, max_length=128)
    brand_code: Optional[str] = Field(None, max_length=64)
    description: Optional[str] = Field(None, max_length=512)
    logo_url: Optional[str] = Field(None, max_length=512)
    contact_name: Optional[str] = Field(None, max_length=64)
    contact_phone: Optional[str] = Field(None, max_length=20)
    status: Optional[int] = Field(None, description="1正常 2停用")


class BrandResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    brand_name: str
    brand_code: Optional[str] = None
    description: Optional[str] = None
    logo_url: Optional[str] = None
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    status: int
