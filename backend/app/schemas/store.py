"""门店注册与审核相关 Schema。"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class RegistrationSubmitRequest(BaseModel):
    brand_id: int = Field(..., description="申请关联品牌ID")
    store_name: str = Field(..., max_length=128, description="门店名称")
    contact_name: str = Field(..., max_length=64, description="负责人姓名")
    phone: str = Field(..., max_length=20, description="联系电话")
    address: Optional[str] = Field(None, max_length=255, description="门店地址")
    store_info_json: Optional[dict] = Field(None, description="扩展信息（营业执照等附件）")


class RegistrationReviewRequest(BaseModel):
    result: int = Field(..., description="1通过 2退回")
    comment: Optional[str] = Field(None, max_length=512, description="审核意见（退回时必填）")


class RegistrationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    brand_id: int
    store_name: str
    contact_name: str
    phone: str
    address: Optional[str] = None
    store_info_json: Optional[dict] = None
    status: int
    reviewer_id: Optional[int] = None
    review_comment: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class StoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    brand_id: int
    store_name: str
    store_code: Optional[str] = None
    contact_name: str
    phone: str
    address: Optional[str] = None
    status: int
