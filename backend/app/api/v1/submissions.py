"""门店端任务中心 + 草稿 + 提交 + 审核路由。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import require_store_user, web_guard
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse
from app.schemas.submission import (
    DraftSaveRequest,
    MyTaskItem,
    ReviewActionRequest,
    ReviewResponse,
    SubmissionCreateRequest,
    SubmissionResponse,
)
from app.services import submission_service

router = APIRouter(tags=["门店任务与提交"])


# ── 门店端 ──

@router.get("/my-tasks", summary="我的任务列表（门店用户）")
def my_tasks(
    status: int = Query(None, description="1待完成 2草稿中 3待审核 4待修改 5已完成 6已截止"),
    db: Session = Depends(get_db),
    current: User = Depends(require_store_user),
):
    rows = submission_service.list_my_tasks(db, current.id, status)
    return ApiResponse.ok([MyTaskItem(**r).model_dump() for r in rows]).model_dump()


@router.get("/my-tasks/{assignment_id}/draft", summary="获取草稿")
def get_draft(
    assignment_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(require_store_user),
):
    draft = submission_service.get_draft(db, assignment_id, current.id)
    return ApiResponse.ok(draft or {"content_json": None}).model_dump()


@router.put("/my-tasks/{assignment_id}/draft", summary="保存草稿")
def save_draft(
    assignment_id: int,
    body: DraftSaveRequest,
    db: Session = Depends(get_db),
    current: User = Depends(require_store_user),
):
    submission_service.save_draft(db, assignment_id, current.id, body.content_json)
    return ApiResponse.ok({"saved": True}).model_dump()


@router.post("/my-tasks/{assignment_id}/submit", summary="正式提交任务")
def submit_task(
    assignment_id: int,
    body: SubmissionCreateRequest,
    db: Session = Depends(get_db),
    current: User = Depends(require_store_user),
):
    sub = submission_service.submit_task(db, assignment_id, current.id, body.content_json)
    return ApiResponse.ok(SubmissionResponse.model_validate(sub)).model_dump()


@router.get("/my-tasks/{assignment_id}/submissions", summary="我的提交历史")
def my_submissions(
    assignment_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(require_store_user),
):
    rows = submission_service.list_submissions(db, assignment_id, current.id)
    items = [SubmissionResponse.model_validate(r).model_dump() for r in rows]
    return ApiResponse.ok(items).model_dump()


# ── 服务商审核端 ──

@router.post("/submissions/{submission_id}/review", summary="审核提交（服务商，通过/退回）")
def review_submission(
    submission_id: int,
    body: ReviewActionRequest,
    db: Session = Depends(get_db),
    current: User = Depends(web_guard),
):
    review = submission_service.review_submission(db, submission_id, current.id, body.result, body.comment)
    return ApiResponse.ok(ReviewResponse.model_validate(review)).model_dump()
