"""任务发布业务逻辑。

发布时：
- 固化 version_id 对应的表单配置（冗余 title/description）
- publish_type=1：查该品牌下所有 status=1 且未删除的门店
- publish_type=2：使用指定的 store_ids
- 为每家门店生成独立的 TaskAssignment（状态=待完成）
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.org import Store
from app.models.task import Task, TaskAssignment, TaskTemplateVersion


def publish_task(
    db: Session,
    version_id: int,
    publish_type: int,
    published_by: int,
    store_ids: Optional[list[int]] = None,
    deadline: Optional[datetime] = None,
) -> Task:
    # 1. 校验版本存在
    version = db.execute(
        select(TaskTemplateVersion).where(TaskTemplateVersion.id == version_id, TaskTemplateVersion.is_deleted == 0)
    ).scalar_one_or_none()
    if version is None:
        raise NotFoundError("模板版本不存在")

    # 2. 确定目标门店列表
    from app.models.task import TaskTemplate
    brand_id = db.execute(
        select(TaskTemplate.brand_id).where(TaskTemplate.id == version.template_id)
    ).scalar()

    if publish_type == 1:
        # 按品牌：查该品牌下所有正常门店
        stores = db.execute(
            select(Store).where(Store.brand_id == brand_id, Store.status == 1, Store.is_deleted == 0)
        ).scalars().all()
    elif publish_type == 2:
        if not store_ids:
            raise BadRequestError("按指定门店发布时必须传 store_ids")
        stores = db.execute(
            select(Store).where(Store.id.in_(store_ids), Store.status == 1, Store.is_deleted == 0)
        ).scalars().all()
        if not stores:
            raise BadRequestError("指定的门店不存在或已停用")
    else:
        raise BadRequestError("publish_type 只能是 1 或 2")

    if not stores:
        raise BadRequestError("没有可发布的门店")

    # 3. 创建任务实例
    task = Task(
        template_id=version.template_id,
        version_id=version.id,
        brand_id=brand_id,
        title=version.title,
        description=version.description,
        deadline=deadline,
        publish_type=publish_type,
        published_by=published_by,
        status=1,
    )
    db.add(task)
    db.flush()

    # 4. 为每家门店生成分配
    for store in stores:
        assignment = TaskAssignment(
            task_id=task.id,
            store_id=store.id,
            status=1,
        )
        db.add(assignment)

    db.commit()
    db.refresh(task)
    return task


def list_tasks(db: Session, page: int, page_size: int, brand_id: Optional[int] = None):
    stmt = select(Task).where(Task.is_deleted == 0)
    count_stmt = select(func.count(Task.id)).where(Task.is_deleted == 0)
    if brand_id is not None:
        stmt = stmt.where(Task.brand_id == brand_id)
        count_stmt = count_stmt.where(Task.brand_id == brand_id)
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        stmt.order_by(Task.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).scalars().all()
    return rows, total


def get_task(db: Session, task_id: int) -> Task:
    t = db.execute(select(Task).where(Task.id == task_id, Task.is_deleted == 0)).scalar_one_or_none()
    if t is None:
        raise NotFoundError("任务不存在")
    return t


def list_assignments(db: Session, task_id: int):
    rows = db.execute(
        select(TaskAssignment).where(TaskAssignment.task_id == task_id, TaskAssignment.is_deleted == 0)
    ).scalars().all()
    return rows
