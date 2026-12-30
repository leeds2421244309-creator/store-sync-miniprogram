"""品牌管理员数据授权解析（R1 修复）。

核心规则（2026-12-30 用户确认，方案 C）：
- provider：返回 None，表示全平台权限，不加品牌过滤。
- brand_admin：从 user_relations 查 relation_type='brand_admin' 且 is_deleted=0 的记录。
  - 0 条 → 拒绝访问（AuthError/ForbiddenError）
  - 恰好 1 条 → 返回该 brand_id
  - 大于 1 条 → 数据异常，拒绝访问（不允许取最新一条掩盖异常）
- 其他角色（store_user 等）→ 不应进入本模块，调用方需用其他守卫。

所有品牌级列表/详情/Dashboard 必须以本函数返回的 brand_id 为准，
不能信任前端传入的 brand_id 参数。
"""

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError
from app.core.permissions import PROVIDER, BRAND_ADMIN, get_user_roles
from app.models.user import UserRelation


def get_admin_brand_id(db: Session, user) -> Optional[int]:
    """返回当前用户的品牌授权范围。

    返回值：
    - None：provider，全平台权限，调用方不加品牌过滤。
    - int：brand_admin，必须按该 brand_id 过滤所有查询。

    异常：
    - brand_admin 无有效关联 / 关联多条 → ForbiddenError，拒绝访问。
    """
    user_roles = get_user_roles(user)

    # provider 全平台
    if PROVIDER in user_roles:
        return None

    # brand_admin 必须解析品牌归属
    if BRAND_ADMIN in user_roles:
        rows = db.execute(
            select(UserRelation)
            .where(
                UserRelation.user_id == user.id,
                UserRelation.relation_type == "brand_admin",
                UserRelation.is_deleted == 0,
            )
        ).scalars().all()

        if len(rows) == 0:
            raise ForbiddenError("品牌管理员未关联有效品牌，无法访问")
        if len(rows) > 1:
            raise ForbiddenError("品牌管理员关联品牌异常（多于一条），已拒绝访问")
        return rows[0].brand_id

    # 其他角色（store_user 等）不应走品牌级接口
    raise ForbiddenError("无权访问品牌级数据")
