"""用户、角色、用户角色关系、用户组织关系。

Q6 设计补充：
- 门店用户：openid 必填，username 可空，仅走小程序微信登录。
- 服务商 / 品牌管理员：username 必填，openid 可空，走 Web 后台账号密码登录。
- openid 唯一索引允许多个 NULL（MySQL 默认行为），服务商用户无 openid 不冲突。
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin


class User(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "users"
    __table_args__ = (
        Index("uk_openid", "openid", unique=True),
        Index("uk_username", "username", unique=True),
        Index("uk_phone", "phone", unique=True),
        Index("idx_status", "status"),
        {"comment": "用户表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    openid: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, comment="微信 OpenID")
    union_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, comment="微信 UnionID")
    username: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, comment="Web后台登录用户名")
    password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment="密码哈希（Web后台）")
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, comment="手机号")
    nickname: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, comment="微信昵称")
    avatar_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True, comment="头像 URL")
    name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, comment="真实姓名")
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1", comment="1正常 2禁用")
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment="最后登录时间")


class Role(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "roles"
    __table_args__ = ({"comment": "角色表"},)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    role_code: Mapped[str] = mapped_column(String(32), nullable=False, comment="provider/brand_admin/store_user")
    role_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="角色名称")
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment="角色描述")


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (
        Index("uk_user_role", "user_id", "role_id", unique=True),
        Index("idx_role", "role_id"),
        {"comment": "用户角色关联表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    role_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("roles.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )


class UserRelation(Base, TimestampMixin, SoftDeleteMixin):
    """用户组织关系（品牌管理员→brand_id，门店用户→store_id）。"""

    __tablename__ = "user_relations"
    __table_args__ = (
        Index("idx_user", "user_id"),
        Index("idx_brand", "brand_id"),
        Index("idx_store", "store_id"),
        {"comment": "用户组织关系表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False)
    brand_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, comment="关联品牌ID")
    store_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, comment="关联门店ID")
    relation_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="brand_admin/store_manager")
