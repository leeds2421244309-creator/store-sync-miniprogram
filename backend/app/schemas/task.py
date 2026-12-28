"""任务发布相关 Schema。"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TaskPublishRequest(BaseModel):
    version_id: int = Field(..., description="发布使用的模板版本ID")
    publish_type: int = Field(..., description="1按品牌发布 2按指定门店发布")
    store_ids: Optional[list[int]] = Field(None, description="指定门店ID列表（publish_type=2时必填）")
    deadline: Optional[datetime] = Field(None, description="截止时间")


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int
    version_id: int
    brand_id: int
    title: str
    description: Optional[str] = None
    deadline: Optional[datetime] = None
    publish_type: int
    published_by: int
    published_at: datetime
    status: int


class TaskAssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    store_id: int
    status: int
    assigned_at: datetime
    submitted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
