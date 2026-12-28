"""操作日志。"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    Index,
    JSON,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class OperationLog(Base):
    __tablename__ = "operation_logs"
    __table_args__ = (
        Index("idx_user", "user_id"),
        Index("idx_action", "action"),
        Index("idx_target", "target_type", "target_id"),
        {"comment": "操作日志表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="操作人ID")
    action: Mapped[str] = mapped_column(String(64), nullable=False, comment="操作类型，如login/create_brand/submit_task")
    target_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, comment="操作对象类型，如brand/store/task")
    target_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, comment="操作对象ID")
    detail: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, comment="操作详情")
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True, comment="操作IP")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())
