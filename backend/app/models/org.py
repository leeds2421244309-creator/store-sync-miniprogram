"""品牌、门店、门店注册申请。"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, SoftDeleteMixin, TimestampMixin


class Brand(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "brands"
    __table_args__ = (
        Index("uk_brand_name", "brand_name", unique=True),
        Index("idx_status", "status"),
        {"comment": "品牌表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    brand_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="品牌名称")
    brand_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, comment="品牌编码")
    description: Mapped[Optional[str]] = mapped_column(String(512), nullable=True, comment="品牌描述")
    logo_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True, comment="品牌Logo")
    contact_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, comment="品牌联系人")
    contact_phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, comment="品牌联系电话")
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1", comment="1正常 2停用")


class Store(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "stores"
    __table_args__ = (
        Index("idx_brand", "brand_id"),
        Index("idx_store_name", "store_name"),
        Index("idx_status", "status"),
        {"comment": "门店表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    brand_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("brands.id"), nullable=False, comment="所属品牌ID")
    store_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="门店名称")
    store_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, comment="门店编码")
    contact_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="负责人姓名")
    phone: Mapped[str] = mapped_column(String(20), nullable=False, comment="联系电话")
    address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment="门店地址")
    business_license_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True, comment="营业执照文件路径")
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1, server_default="1", comment="1正常 2停用")


class StoreRegistration(Base, TimestampMixin, SoftDeleteMixin):
    """门店注册申请。Q1：驳回后允许重新提交，新提交生成新记录，不覆盖旧记录。"""

    __tablename__ = "store_registrations"
    __table_args__ = (
        Index("idx_user", "user_id"),
        Index("idx_brand", "brand_id"),
        Index("idx_status", "status"),
        Index("idx_reviewer", "reviewer_id"),
        {"comment": "门店注册申请表"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"), nullable=False, comment="申请人ID")
    brand_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("brands.id"), nullable=False, comment="申请关联品牌ID")
    store_name: Mapped[str] = mapped_column(String(128), nullable=False, comment="门店名称")
    contact_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="负责人姓名")
    phone: Mapped[str] = mapped_column(String(20), nullable=False, comment="联系电话")
    address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment="门店地址")
    store_info_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, comment="扩展信息（营业执照等附件）")
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, server_default="0", comment="0待确认 1已通过 2已驳回")
    reviewer_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, comment="审核人ID")
    review_comment: Mapped[Optional[str]] = mapped_column(String(512), nullable=True, comment="审核意见")
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment="审核时间")
