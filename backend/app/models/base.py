"""Base 类与通用 Mixin。

- Base 复用 db.session 中的 DeclarativeBase，保证 Alembic 与 ORM 共享同一份 metadata。
- TimestampMixin 统一注入 created_at / updated_at。
- SoftDeleteMixin 统一注入 is_deleted（0=正常，1=已删除）。
"""

from datetime import datetime

from sqlalchemy import DateTime, SmallInteger, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class TimestampMixin:
    """统一时间戳字段。"""

    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
        comment="更新时间",
    )


class SoftDeleteMixin:
    """统一软删除标记。"""

    is_deleted: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default="0", comment="软删除：0正常 1已删除"
    )


__all__ = ["Base", "TimestampMixin", "SoftDeleteMixin"]
