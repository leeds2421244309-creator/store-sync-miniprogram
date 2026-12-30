"""门店注册与审核业务逻辑。

Q1：驳回后允许重新提交，重新提交生成新申请记录（不覆盖旧记录）。
审核通过时：写入 stores 表 + 创建 user_relations 关联。
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.org import Store, StoreRegistration
from app.models.user import UserRelation


def submit_registration(db: Session, user_id: int, data) -> StoreRegistration:
    """门店用户提交注册申请。"""
    # 检查是否已有待确认或已通过的申请（避免重复提交）
    existing = db.execute(
        select(StoreRegistration)
        .where(
            StoreRegistration.user_id == user_id,
            StoreRegistration.status.in_([0, 1]),
            StoreRegistration.is_deleted == 0,
        )
        .order_by(StoreRegistration.id.desc())
    ).scalars().first()
    if existing is not None:
        raise BadRequestError("您已有进行中或已通过的注册申请，请勿重复提交")

    registration = StoreRegistration(
        user_id=user_id,
        brand_id=data.brand_id,
        store_name=data.store_name,
        contact_name=data.contact_name,
        phone=data.phone,
        address=data.address,
        store_info_json=data.store_info_json,
        status=0,
    )
    db.add(registration)
    db.commit()
    db.refresh(registration)
    return registration


def list_registrations(
    db: Session,
    page: int,
    page_size: int,
    status: Optional[int] = None,
    brand_id: Optional[int] = None,
    scope_brand_id: Optional[int] = None,
):
    """R1 修复：brand_admin 时强制按 scope_brand_id 过滤，忽略前端传入的 brand_id。"""
    effective_brand_id = scope_brand_id if scope_brand_id is not None else brand_id
    stmt = select(StoreRegistration).where(StoreRegistration.is_deleted == 0)
    count_stmt = select(func.count(StoreRegistration.id)).where(StoreRegistration.is_deleted == 0)
    if status is not None:
        stmt = stmt.where(StoreRegistration.status == status)
        count_stmt = count_stmt.where(StoreRegistration.status == status)
    if effective_brand_id is not None:
        stmt = stmt.where(StoreRegistration.brand_id == effective_brand_id)
        count_stmt = count_stmt.where(StoreRegistration.brand_id == effective_brand_id)
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(
        stmt.order_by(StoreRegistration.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).scalars().all()
    return rows, total


def get_registration(db: Session, reg_id: int, scope_brand_id: Optional[int] = None) -> StoreRegistration:
    """R1 修复：brand_admin 时校验注册申请所属品牌，不属于当前品牌返回 404。"""
    reg = db.execute(
        select(StoreRegistration).where(StoreRegistration.id == reg_id, StoreRegistration.is_deleted == 0)
    ).scalar_one_or_none()
    if reg is None:
        raise NotFoundError("注册申请不存在")
    if scope_brand_id is not None and reg.brand_id != scope_brand_id:
        raise NotFoundError("注册申请不存在")
    return reg


def get_my_registrations(db: Session, user_id: int):
    """门店用户查看自己的申请记录。"""
    rows = db.execute(
        select(StoreRegistration)
        .where(StoreRegistration.user_id == user_id, StoreRegistration.is_deleted == 0)
        .order_by(StoreRegistration.id.desc())
    ).scalars().all()
    return rows


def review_registration(db: Session, reg_id: int, reviewer_id: int, result: int, comment: Optional[str]) -> StoreRegistration:
    """服务商审核注册申请。result: 1=通过 2=退回。"""
    reg = get_registration(db, reg_id)
    if reg.status != 0:
        raise BadRequestError("该申请已处理，请勿重复操作")
    if result == 2 and not comment:
        raise BadRequestError("退回时必须填写审核意见")

    reg.status = result
    reg.reviewer_id = reviewer_id
    reg.review_comment = comment
    reg.reviewed_at = datetime.utcnow()

    if result == 1:
        # 通过：写入 stores 表 + 创建 user_relations
        store = Store(
            brand_id=reg.brand_id,
            store_name=reg.store_name,
            contact_name=reg.contact_name,
            phone=reg.phone,
            address=reg.address,
            status=1,
        )
        db.add(store)
        db.flush()  # 拿到 store.id

        relation = UserRelation(
            user_id=reg.user_id,
            store_id=store.id,
            relation_type="store_manager",
        )
        db.add(relation)

    db.commit()
    db.refresh(reg)
    return reg
