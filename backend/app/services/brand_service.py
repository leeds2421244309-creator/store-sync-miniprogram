"""品牌业务逻辑：CRUD + 分页查询。"""

from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, NotFoundError
from app.models.org import Brand


def create_brand(db: Session, data) -> Brand:
    existing = db.execute(select(Brand).where(Brand.brand_name == data.brand_name, Brand.is_deleted == 0)).scalar_one_or_none()
    if existing:
        raise BadRequestError(f"品牌名称已存在：{data.brand_name}")
    brand = Brand(
        brand_name=data.brand_name,
        brand_code=data.brand_code,
        description=data.description,
        logo_url=data.logo_url,
        contact_name=data.contact_name,
        contact_phone=data.contact_phone,
        status=1,
    )
    db.add(brand)
    db.commit()
    db.refresh(brand)
    return brand


def list_brands(db: Session, page: int, page_size: int, keyword: Optional[str] = None,
                scope_brand_id: Optional[int] = None):
    """R1 修复：brand_admin 时 scope_brand_id 不为 None，只返回该品牌。"""
    stmt = select(Brand).where(Brand.is_deleted == 0)
    count_stmt = select(func.count(Brand.id)).where(Brand.is_deleted == 0)
    if scope_brand_id is not None:
        stmt = stmt.where(Brand.id == scope_brand_id)
        count_stmt = count_stmt.where(Brand.id == scope_brand_id)
    if keyword:
        like = f"%{keyword}%"
        stmt = stmt.where(Brand.brand_name.like(like))
        count_stmt = count_stmt.where(Brand.brand_name.like(like))
    total = db.execute(count_stmt).scalar_one()
    rows = db.execute(stmt.order_by(Brand.id.desc()).offset((page - 1) * page_size).limit(page_size)).scalars().all()
    return rows, total


def get_brand(db: Session, brand_id: int, scope_brand_id: Optional[int] = None) -> Brand:
    """R1 修复：brand_admin 时校验品牌归属，不属于当前品牌返回 404。"""
    brand = db.execute(select(Brand).where(Brand.id == brand_id, Brand.is_deleted == 0)).scalar_one_or_none()
    if brand is None:
        raise NotFoundError("品牌不存在")
    if scope_brand_id is not None and brand.id != scope_brand_id:
        raise NotFoundError("品牌不存在")
    return brand


def update_brand(db: Session, brand_id: int, data) -> Brand:
    brand = get_brand(db, brand_id)
    update_data = data.model_dump(exclude_unset=True)
    for k, v in update_data.items():
        setattr(brand, k, v)
    db.commit()
    db.refresh(brand)
    return brand


def delete_brand(db: Session, brand_id: int) -> None:
    brand = get_brand(db, brand_id)
    brand.is_deleted = 1
    db.commit()
