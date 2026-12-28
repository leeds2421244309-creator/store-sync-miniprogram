"""任务模板、模板版本、任务发布实例、门店任务分配。

R07/R08：发布后不可直接修改，修改必须创建新版本；旧版本及其历史提交保留。
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin


class TaskTemplate(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "task_templates"
    __table_args__ = (
        Index("idx_brand", "brand_id"),
        Index("idx_status", "status"),
        Index("idx_created_by", "created_by"),
        {"comment": "任务模板表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    brand_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("brands.id"), nullable=False, comment="所属品牌ID")
    name: Mapped[str] = mapped_column(String(128), nullable=False, comment="模板名称")
    description: Mapped[Optional[str]] = mapped_column(String(512), nullable=True, comment="模板描述")
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1", comment="1草稿可编辑 2已发布不可改")
    created_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False, comment="创建人ID")


class TaskTemplateVersion(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "task_template_versions"
    __table_args__ = (
        Index("uk_template_version", "template_id", "version_number", unique=True),
        Index("idx_template", "template_id"),
        {"comment": "任务模板版本表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    template_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("task_templates.id"), nullable=False, comment="模板ID")
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1", comment="版本号")
    title: Mapped[str] = mapped_column(String(128), nullable=False, comment="发布任务标题")
    description: Mapped[Optional[str]] = mapped_column(String(512), nullable=True, comment="任务说明")
    schema_json: Mapped[dict] = mapped_column(JSON, nullable=False, comment="动态表单字段配置")
    created_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False, comment="创建人ID")


class Task(Base, TimestampMixin, SoftDeleteMixin):
    """任务发布实例。Q8：含截止时间，逾期由查询判断体现为分配状态6=已截止。"""

    __tablename__ = "tasks"
    __table_args__ = (
        Index("idx_template", "template_id"),
        Index("idx_version", "version_id"),
        Index("idx_brand", "brand_id"),
        Index("idx_published_by", "published_by"),
        Index("idx_status", "status"),
        {"comment": "任务发布实例表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    template_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("task_templates.id"), nullable=False, comment="模板ID")
    version_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("task_template_versions.id"), nullable=False, comment="固化版本ID")
    brand_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("brands.id"), nullable=False, comment="发布对象品牌ID")
    title: Mapped[str] = mapped_column(String(128), nullable=False, comment="任务标题（冗余自版本）")
    description: Mapped[Optional[str]] = mapped_column(String(512), nullable=True, comment="任务说明（冗余自版本）")
    deadline: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment="截止时间")
    publish_type: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="1按品牌发布 2按指定门店发布")
    published_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False, comment="发布人ID")
    published_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="发布时间")
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1", comment="1进行中 2已结束")


class TaskAssignment(Base, TimestampMixin, SoftDeleteMixin):
    """门店任务分配。(task_id, store_id) 唯一，每家门店独立状态互不影响。"""

    __tablename__ = "task_assignments"
    __table_args__ = (
        Index("uk_task_store", "task_id", "store_id", unique=True),
        Index("idx_task", "task_id"),
        Index("idx_store", "store_id"),
        Index("idx_status", "status"),
        {"comment": "门店任务分配表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("tasks.id"), nullable=False, comment="任务ID")
    store_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("stores.id"), nullable=False, comment="门店ID")
    status: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=1, server_default="1",
        comment="1待完成 2草稿中 3待审核 4待修改 5已完成 6已截止",
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="分配时间")
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment="最近正式提交时间")
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment="审核通过时间")
