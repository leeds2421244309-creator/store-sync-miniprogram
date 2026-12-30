"""工作台统计接口。

R1 修复：brand_admin 时所有统计项按 scope_brand_id 限定。
provider 时 scope_brand_id=None，返回全平台统计。
"""

from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.permissions import web_guard
from app.db.session import get_db
from app.models.org import Brand, Store, StoreRegistration
from app.models.submission import Submission
from app.models.task import TaskAssignment, Task
from app.models.user import User
from app.schemas.common import ApiResponse
from app.services.brand_scope import get_admin_brand_id

router = APIRouter(prefix="/dashboard", tags=["工作台"])


@router.get("/overview", summary="工作台数据概览")
def overview(db: Session = Depends(get_db), current: User = Depends(web_guard)):
    """返回首页需要的核心统计数字。

    R1：brand_admin 时所有 count 查询加 brand_id 条件。
    """
    scope_brand_id = get_admin_brand_id(db, current)

    # 品牌总数（brand_admin 时恒为 1，即自己所属品牌）
    stmt = select(func.count(Brand.id)).where(Brand.is_deleted == 0)
    if scope_brand_id is not None:
        stmt = stmt.where(Brand.id == scope_brand_id)
    brand_total = db.execute(stmt).scalar()

    # 门店总数
    stmt = select(func.count(Store.id)).where(Store.is_deleted == 0)
    if scope_brand_id is not None:
        stmt = stmt.where(Store.brand_id == scope_brand_id)
    store_total = db.execute(stmt).scalar()

    # 待审核注册申请
    stmt = select(func.count(StoreRegistration.id)).where(
        StoreRegistration.status == 0, StoreRegistration.is_deleted == 0
    )
    if scope_brand_id is not None:
        stmt = stmt.where(StoreRegistration.brand_id == scope_brand_id)
    pending_registrations = db.execute(stmt).scalar()

    # 进行中的任务
    stmt = select(func.count(Task.id)).where(Task.status == 1, Task.is_deleted == 0)
    if scope_brand_id is not None:
        stmt = stmt.where(Task.brand_id == scope_brand_id)
    active_tasks = db.execute(stmt).scalar()

    # 待审核提交（通过 Task → TaskAssignment → Submission 关联到品牌）
    stmt = (
        select(func.count(Submission.id))
        .join(TaskAssignment, TaskAssignment.id == Submission.assignment_id)
        .join(Task, Task.id == TaskAssignment.task_id)
        .where(Submission.status == 1, Submission.is_deleted == 0)
    )
    if scope_brand_id is not None:
        stmt = stmt.where(Task.brand_id == scope_brand_id)
    pending_submissions = db.execute(stmt).scalar()

    # 门店任务按状态统计（同样按品牌过滤）
    stmt = (
        select(TaskAssignment.status, func.count(TaskAssignment.id))
        .join(Task, Task.id == TaskAssignment.task_id)
        .where(TaskAssignment.is_deleted == 0)
    )
    if scope_brand_id is not None:
        stmt = stmt.where(Task.brand_id == scope_brand_id)
    assignment_stats = db.execute(stmt.group_by(TaskAssignment.status)).all()
    status_map = {1: "待完成", 2: "草稿中", 3: "待审核", 4: "待修改", 5: "已完成", 6: "已截止"}
    task_status_breakdown = {status_map.get(s, f"状态{s}"): c for s, c in assignment_stats}

    return ApiResponse.ok({
        "brand_total": brand_total,
        "store_total": store_total,
        "pending_registrations": pending_registrations,
        "active_tasks": active_tasks,
        "pending_submissions": pending_submissions,
        "task_status_breakdown": task_status_breakdown,
    }).model_dump()
