"""品牌管理路由。Q6：brand_admin 只读，provider 可写。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import web_guard
from app.db.session import get_db
from app.models.user import User
from app.schemas.brand import BrandCreateRequest, BrandResponse, BrandUpdateRequest
from app.schemas.common import ApiResponse, PageData
from app.services import brand_service
from app.services.brand_scope import get_admin_brand_id

router = APIRouter(prefix="/brands", tags=["品牌"])


@router.post("", summary="创建品牌（仅服务商）")
def create_brand(body: BrandCreateRequest, db: Session = Depends(get_db), _: User = Depends(web_guard)):
    brand = brand_service.create_brand(db, body)
    return ApiResponse.ok(BrandResponse.model_validate(brand)).model_dump()


@router.get("", summary="品牌列表（分页，品牌管理员只读）")
def list_brands(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    keyword: str = Query(None),
    db: Session = Depends(get_db),
    current: User = Depends(web_guard),
):
    scope_brand_id = get_admin_brand_id(db, current)
    rows, total = brand_service.list_brands(db, page, page_size, keyword, scope_brand_id)
    items = [BrandResponse.model_validate(r).model_dump() for r in rows]
    return ApiResponse.ok(PageData.build(items, total, page, page_size)).model_dump()


@router.get("/{brand_id}", summary="品牌详情")
def get_brand(brand_id: int, db: Session = Depends(get_db), current: User = Depends(web_guard)):
    scope_brand_id = get_admin_brand_id(db, current)
    brand = brand_service.get_brand(db, brand_id, scope_brand_id)
    return ApiResponse.ok(BrandResponse.model_validate(brand)).model_dump()


@router.put("/{brand_id}", summary="更新品牌（仅服务商）")
def update_brand(brand_id: int, body: BrandUpdateRequest, db: Session = Depends(get_db), _: User = Depends(web_guard)):
    brand = brand_service.update_brand(db, brand_id, body)
    return ApiResponse.ok(BrandResponse.model_validate(brand)).model_dump()


@router.delete("/{brand_id}", summary="删除品牌（软删除，仅服务商）")
def delete_brand(brand_id: int, db: Session = Depends(get_db), _: User = Depends(web_guard)):
    brand_service.delete_brand(db, brand_id)
    return ApiResponse.ok({"deleted": brand_id}).model_dump()
