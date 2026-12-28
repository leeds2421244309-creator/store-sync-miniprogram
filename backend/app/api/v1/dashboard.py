"""工作台统计接口（服务商首页数据概览）。"""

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

router = APIRouter(prefix="/dashboard", tags=["工作台"])


@router.get("/overview", summary="工作台数据概览（服务商）")
def overview(db: Session = Depends(get_db), _: User = Depends(web_guard)):
    """返回首页需要的核心统计数字。"""

    # 品牌总数
    brand_total = db.execute(select(func.count(Brand.id)).where(Brand.is_deleted == 0)).scalar()

    # 门店总数
    store_total = db.execute(select(func.count(Store.id)).where(Store.is_deleted == 0)).scalar()

    # 待审核注册申请
    pending_registrations = db.execute(
        select(func.count(StoreRegistration.id)).where(
            StoreRegistration.status == 0, StoreRegistration.is_deleted == 0
        )
    ).scalar()

    # 进行中的任务
    active_tasks = db.execute(
        select(func.count(Task.id)).where(Task.status == 1, Task.is_deleted == 0)
    ).scalar()

    # 待审核提交
    pending_submissions = db.execute(
        select(func.count(Submission.id)).where(
            Submission.status == 1, Submission.is_deleted == 0
        )
    ).scalar()

    # 门店任务按状态统计
    assignment_stats = db.execute(
        select(TaskAssignment.status, func.count(TaskAssignment.id))
        .where(TaskAssignment.is_deleted == 0)
        .group_by(TaskAssignment.status)
    ).all()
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
