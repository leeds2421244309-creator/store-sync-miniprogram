"""门店注册与审核路由。

- 门店用户（小程序端）：提交注册申请、查看自己的申请状态
- 服务商（Web 后台）：查看申请列表、审核通过/退回
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import get_current_user, require_store_applicant, web_guard
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PageData
from app.schemas.store import (
    RegistrationReviewRequest,
    RegistrationResponse,
    RegistrationSubmitRequest,
)
from app.services import store_service
from app.services.brand_scope import get_admin_brand_id

router = APIRouter(tags=["门店注册"])


# ── 门店用户（小程序端）──

@router.post("/store-registrations", summary="提交门店注册申请（门店用户）")
def submit_registration(
    body: RegistrationSubmitRequest,
    db: Session = Depends(get_db),
    current: User = Depends(require_store_applicant),
):
    reg = store_service.submit_registration(db, current.id, body)
    return ApiResponse.ok(RegistrationResponse.model_validate(reg)).model_dump()


@router.get("/store-registrations/my", summary="查看我的注册申请（门店用户）")
def my_registrations(
    db: Session = Depends(get_db),
    current: User = Depends(get_current_user),
):
    rows = store_service.get_my_registrations(db, current.id)
    items = [RegistrationResponse.model_validate(r).model_dump() for r in rows]
    return ApiResponse.ok(items).model_dump()


# ── 服务商（Web 后台）──

@router.get("/store-registrations", summary="注册申请列表（服务商，分页）")
def list_registrations(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: int = Query(None, description="0待确认 1已通过 2已驳回"),
    brand_id: int = Query(None),
    db: Session = Depends(get_db),
    current: User = Depends(web_guard),
):
    scope_brand_id = get_admin_brand_id(db, current)
    rows, total = store_service.list_registrations(db, page, page_size, status, brand_id, scope_brand_id)
    items = [RegistrationResponse.model_validate(r).model_dump() for r in rows]
    return ApiResponse.ok(PageData.build(items, total, page, page_size)).model_dump()


@router.get("/store-registrations/{reg_id}", summary="注册申请详情")
def get_registration(
    reg_id: int,
    db: Session = Depends(get_db),
    current: User = Depends(web_guard),
):
    scope_brand_id = get_admin_brand_id(db, current)
    reg = store_service.get_registration(db, reg_id, scope_brand_id)
    return ApiResponse.ok(RegistrationResponse.model_validate(reg)).model_dump()


@router.post("/store-registrations/{reg_id}/review", summary="审核注册申请（服务商，通过/退回）")
def review_registration(
    reg_id: int,
    body: RegistrationReviewRequest,
    db: Session = Depends(get_db),
    current: User = Depends(web_guard),
):
    reg = store_service.review_registration(db, reg_id, current.id, body.result, body.comment)
    return ApiResponse.ok(RegistrationResponse.model_validate(reg)).model_dump()
