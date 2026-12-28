"""表单草稿、正式提交记录、提交文件元数据、审核记录。

Q7：审核退回后重新提交生成新的 submission 记录（version_number 递增），保留历史快照。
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


class SubmissionDraft(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "submission_drafts"
    __table_args__ = (
        Index("uk_assignment", "assignment_id", unique=True),
        {"comment": "表单草稿表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    assignment_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("task_assignments.id"), nullable=False, comment="任务分配ID（一分配一份草稿）"
    )
    content_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, comment="草稿填写内容")


class Submission(Base, TimestampMixin, SoftDeleteMixin):
    """正式提交记录。退回重提 → version_number 递增，生成新行，历史快照保留。"""

    __tablename__ = "submissions"
    __table_args__ = (
        Index("idx_assignment", "assignment_id"),
        Index("idx_version", "version_id"),
        Index("idx_status", "status"),
        Index("idx_submitted_by", "submitted_by"),
        {"comment": "正式提交记录表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    assignment_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("task_assignments.id"), nullable=False, comment="任务分配ID"
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1", comment="第几次提交")
    version_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("task_template_versions.id"), nullable=False, comment="提交时表单版本快照ID"
    )
    content_json: Mapped[dict] = mapped_column(JSON, nullable=False, comment="提交内容快照")
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1", comment="1待审核 2审核通过 3审核退回")
    submitted_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False, comment="提交人ID")
    submitted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="提交时间")


class SubmissionFile(Base, SoftDeleteMixin):
    __tablename__ = "submission_files"
    __table_args__ = (
        Index("idx_submission", "submission_id"),
        Index("idx_field", "field_key"),
        {"comment": "提交文件元数据表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("submissions.id"), nullable=False, comment="提交记录ID"
    )
    field_key: Mapped[str] = mapped_column(String(64), nullable=False, comment="对应表单字段key")
    object_key: Mapped[str] = mapped_column(String(512), nullable=False, comment="腾讯云COS对象路径")
    file_name: Mapped[str] = mapped_column(String(255), nullable=False, comment="原始文件名")
    file_type: Mapped[str] = mapped_column(String(32), nullable=False, comment="image/video")
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0, server_default="0", comment="文件大小（字节）")
    mime_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, comment="MIME类型")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now())


class Review(Base, TimestampMixin, SoftDeleteMixin):
    """审核记录。退回时 comment 必填原因（应用层校验）。"""

    __tablename__ = "reviews"
    __table_args__ = (
        Index("idx_submission", "submission_id"),
        Index("idx_reviewer", "reviewer_id"),
        Index("idx_result", "result"),
        {"comment": "审核记录表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("submissions.id"), nullable=False, comment="提交记录ID"
    )
    result: Mapped[int] = mapped_column(SmallInteger, nullable=False, comment="1通过 2退回")
    comment: Mapped[Optional[str]] = mapped_column(String(512), nullable=True, comment="审核意见（退回必填）")
    reviewer_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False, comment="审核人ID")
    reviewed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, server_default=func.now(), comment="审核时间")
