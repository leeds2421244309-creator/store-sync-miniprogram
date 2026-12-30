"""任务模板与版本路由（服务商）。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.permissions import require_provider, web_guard
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ApiResponse, PageData
from app.schemas.task_template import (
    TemplateCreateRequest,
    TemplateResponse,
    TemplateUpdateRequest,
    VersionCreateRequest,
    VersionResponse,
)
from app.services import task_template_service
from app.services.brand_scope import get_admin_brand_id

router = APIRouter(prefix="/task-templates", tags=["任务模板"])


@router.post("", summary="创建任务模板（草稿，仅服务商）")
def create_template(
    body: TemplateCreateRequest,
    db: Session = Depends(get_db),
    current: User = Depends(require_provider),
):
    t = task_template_service.create_template(db, body.brand_id, body.name, body.description, current.id)
    return ApiResponse.ok(TemplateResponse.model_validate(t)).model_dump()


@router.get("", summary="模板列表（分页）")
def list_templates(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    brand_id: int = Query(None),
    db: Session = Depends(get_db),
    current: User = Depends(web_guard),
):
    scope_brand_id = get_admin_brand_id(db, current)
    rows, total = task_template_service.list_templates(db, page, page_size, brand_id, scope_brand_id)
    items = [TemplateResponse.model_validate(r).model_dump() for r in rows]
    return ApiResponse.ok(PageData.build(items, total, page, page_size)).model_dump()


@router.get("/{template_id}", summary="模板详情")
def get_template(template_id: int, db: Session = Depends(get_db), current: User = Depends(web_guard)):
    scope_brand_id = get_admin_brand_id(db, current)
    t = task_template_service.get_template(db, template_id, scope_brand_id)
    return ApiResponse.ok(TemplateResponse.model_validate(t)).model_dump()


@router.put("/{template_id}", summary="更新草稿模板（已发布不可改，仅服务商）")
def update_template(
    template_id: int,
    body: TemplateUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_provider),
):
    t = task_template_service.update_template(db, template_id, body)
    return ApiResponse.ok(TemplateResponse.model_validate(t)).model_dump()


@router.post("/{template_id}/versions", summary="创建模板版本（固化表单，仅服务商）")
def create_version(
    template_id: int,
    body: VersionCreateRequest,
    db: Session = Depends(get_db),
    current: User = Depends(require_provider),
):
    v = task_template_service.create_version(db, template_id, body.title, body.description, body.schema_json, current.id)
    return ApiResponse.ok(VersionResponse.model_validate(v)).model_dump()


@router.get("/{template_id}/versions", summary="模板版本列表")
def list_versions(template_id: int, db: Session = Depends(get_db), current: User = Depends(web_guard)):
    scope_brand_id = get_admin_brand_id(db, current)
    task_template_service.get_template(db, template_id, scope_brand_id)
    rows = task_template_service.list_versions(db, template_id)
    items = [VersionResponse.model_validate(r).model_dump() for r in rows]
    return ApiResponse.ok(items).model_dump()
