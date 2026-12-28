"""门店任务、草稿、提交、审核相关 Schema。"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class MyTaskItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    assignment_id: int
    task_id: int
    title: str
    description: Optional[str] = None
    deadline: Optional[datetime] = None
    status: int
    assigned_at: datetime
    submitted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    schema_json: dict


class DraftSaveRequest(BaseModel):
    content_json: dict = Field(..., description="草稿填写内容")


class SubmissionCreateRequest(BaseModel):
    content_json: dict = Field(..., description="提交内容快照")


class SubmissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assignment_id: int
    version_number: int
    version_id: int
    content_json: dict
    status: int
    submitted_by: int
    submitted_at: datetime


class ReviewActionRequest(BaseModel):
    result: int = Field(..., description="1通过 2退回")
    comment: Optional[str] = Field(None, max_length=512, description="退回原因")


class ReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    submission_id: int
    result: int
    comment: Optional[str] = None
    reviewer_id: int
    reviewed_at: datetime
