"""任务模板与版本相关 Schema。"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TemplateCreateRequest(BaseModel):
    brand_id: int = Field(..., description="所属品牌ID")
    name: str = Field(..., max_length=128, description="模板名称")
    description: Optional[str] = Field(None, max_length=512, description="模板描述")


class TemplateUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, max_length=128)
    description: Optional[str] = Field(None, max_length=512)


class TemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    brand_id: int
    name: str
    description: Optional[str] = None
    status: int
    created_by: int
    created_at: datetime


class VersionCreateRequest(BaseModel):
    title: str = Field(..., max_length=128, description="本次发布任务标题")
    description: Optional[str] = Field(None, max_length=512, description="任务说明")
    schema_json: dict = Field(..., description="动态表单字段配置")


class VersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int
    version_number: int
    title: str
    description: Optional[str] = None
    schema_json: dict
    created_by: int
    created_at: datetime
