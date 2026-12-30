"""任务模板与版本业务逻辑。

R07/R08：发布后不可直接修改，修改必须创建新版本；旧版本及其历史提交保留。
"""

from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.task import TaskTemplate, TaskTemplateVersion


def create_template(db: Session, brand_id: int, name: str, description: Optional[str], created_by: int) -> TaskTemplate:
    template = TaskTemplate(
        brand_id=brand_id,
        name=name,
        description=description,
        status=1,  # 草稿
        created_by=created_by,
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return template


def list_templates(db: Session, page: int, page_size: int, brand_id: Optional[int] = None,
                  scope_brand_id: Optional[int] = None):
    """R1 修复：brand_admin 时强制按 scope_brand_id 过滤，忽略前端传入的 brand_id。"""
    effective_brand_id = scope_brand_id if scope_brand_id is not None else brand_id
    stmt = select(TaskTemplate).where(TaskTemplate.is_deleted == 0)
    count_stmt = select(func.count(TaskTemplate.id)).where(TaskTemplate.is_deleted == 0)
    if effective_brand_id is not None:
        stmt = stmt.where(TaskTemplate.brand_id == effective_brand_id)
        count_stmt = count_stmt.where(TaskTemplate.brand_id == effective_brand_id)
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        stmt.order_by(TaskTemplate.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).scalars().all()
    return rows, total


def get_template(db: Session, template_id: int, scope_brand_id: Optional[int] = None) -> TaskTemplate:
    """R1 修复：brand_admin 时校验模板所属品牌，不属于当前品牌返回 404。"""
    t = db.execute(
        select(TaskTemplate).where(TaskTemplate.id == template_id, TaskTemplate.is_deleted == 0)
    ).scalar_one_or_none()
    if t is None:
        raise NotFoundError("任务模板不存在")
    if scope_brand_id is not None and t.brand_id != scope_brand_id:
        raise NotFoundError("任务模板不存在")
    return t


def update_template(db: Session, template_id: int, data) -> TaskTemplate:
    t = get_template(db, template_id)
    if t.status == 2:
        raise BadRequestError("已发布的模板不可直接修改，请创建新版本")
    update_data = data.model_dump(exclude_unset=True)
    for k, v in update_data.items():
        setattr(t, k, v)
    db.commit()
    db.refresh(t)
    return t


def create_version(db: Session, template_id: int, title: str, description: Optional[str], schema_json: dict, created_by: int) -> TaskTemplateVersion:
    """为模板创建新版本（固化表单配置）。"""
    t = get_template(db, template_id)

    # 计算下一个版本号
    max_version = db.execute(
        select(func.max(TaskTemplateVersion.version_number)).where(TaskTemplateVersion.template_id == template_id)
    ).scalar()
    next_version = (max_version or 0) + 1

    version = TaskTemplateVersion(
        template_id=template_id,
        version_number=next_version,
        title=title,
        description=description,
        schema_json=schema_json,
        created_by=created_by,
    )
    db.add(version)

    # 首次创建版本后，模板状态变为"已发布"
    if t.status == 1:
        t.status = 2

    db.commit()
    db.refresh(version)
    return version


def list_versions(db: Session, template_id: int):
    rows = db.execute(
        select(TaskTemplateVersion)
        .where(TaskTemplateVersion.template_id == template_id, TaskTemplateVersion.is_deleted == 0)
        .order_by(TaskTemplateVersion.version_number.desc())
    ).scalars().all()
    return rows


def get_version(db: Session, version_id: int) -> TaskTemplateVersion:
    v = db.execute(
        select(TaskTemplateVersion).where(TaskTemplateVersion.id == version_id, TaskTemplateVersion.is_deleted == 0)
    ).scalar_one_or_none()
    if v is None:
        raise NotFoundError("模板版本不存在")
    return v
