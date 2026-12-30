"""任务发布路由（服务商）。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import require_provider, web_guard
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PageData
from app.schemas.task import TaskAssignmentResponse, TaskPublishRequest, TaskResponse
from app.services import task_service
from app.services.brand_scope import get_admin_brand_id

router = APIRouter(prefix="/tasks", tags=["任务发布"])


@router.post("/publish", summary="发布任务（按品牌/指定门店，仅服务商）")
def publish_task(
    body: TaskPublishRequest,
    db: Session = Depends(get_db),
    current: User = Depends(require_provider),
):
    task = task_service.publish_task(
        db, body.version_id, body.publish_type, current.id, body.store_ids, body.deadline
    )
    return ApiResponse.ok(TaskResponse.model_validate(task)).model_dump()


@router.get("", summary="任务列表（分页）")
def list_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    brand_id: int = Query(None),
    db: Session = Depends(get_db),
    current: User = Depends(web_guard),
):
    scope_brand_id = get_admin_brand_id(db, current)
    rows, total = task_service.list_tasks(db, page, page_size, brand_id, scope_brand_id)
    items = [TaskResponse.model_validate(r).model_dump() for r in rows]
    return ApiResponse.ok(PageData.build(items, total, page, page_size)).model_dump()


@router.get("/{task_id}", summary="任务详情")
def get_task(task_id: int, db: Session = Depends(get_db), current: User = Depends(web_guard)):
    scope_brand_id = get_admin_brand_id(db, current)
    t = task_service.get_task(db, task_id, scope_brand_id)
    return ApiResponse.ok(TaskResponse.model_validate(t)).model_dump()


@router.get("/{task_id}/assignments", summary="任务的门店分配情况")
def list_assignments(task_id: int, db: Session = Depends(get_db), current: User = Depends(web_guard)):
    scope_brand_id = get_admin_brand_id(db, current)
    rows = task_service.list_assignments(db, task_id, scope_brand_id)
    items = [TaskAssignmentResponse.model_validate(r).model_dump() for r in rows]
    return ApiResponse.ok(items).model_dump()
