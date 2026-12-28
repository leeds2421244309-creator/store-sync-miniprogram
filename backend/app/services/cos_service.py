"""COS 服务骨架。

职责（技术框架 §三）：
1. 后端生成对象路径（object_key），禁止前端指定路径；
2. 申请 STS 临时上传凭证（接入 qcloud-cos-sts-sdk 后实现）；
3. 校验文件类型/大小（在申请凭证前由应用层完成）。

密钥从 settings 读取；开发期为占位默认值，生产由 .env 覆盖，不入库。
"""

import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from app.core.config import settings

ALLOWED_IMAGE_FORMATS = {"jpg", "jpeg", "png", "webp"}
ALLOWED_VIDEO_FORMATS = {"mp4", "mov"}


def build_object_key(business_type: str, store_id: int, filename: str) -> str:
    """生成 COS 对象路径：{business_type}/{store_id}/{yyyymmdd}/{uuid}{ext}"""
    ext = os.path.splitext(filename)[1].lower()
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    return f"{business_type}/{store_id}/{date_part}/{uuid.uuid4().hex}{ext}"


def validate_file(filename: str, file_size: int, max_size_mb: int) -> str:
    """校验文件格式与大小，返回 file_type（image/video）。不通过抛 ValueError。"""
    ext = os.path.splitext(filename)[1].lower().lstrip(".")
    if ext in ALLOWED_IMAGE_FORMATS:
        file_type = "image"
    elif ext in ALLOWED_VIDEO_FORMATS:
        file_type = "video"
    else:
        raise ValueError(f"不支持的文件格式：{ext}")
    if file_size <= 0:
        raise ValueError("文件大小不能为 0")
    if file_size > max_size_mb * 1024 * 1024:
        raise ValueError(f"文件超过限制（最大 {max_size_mb}MB）")
    return file_type


def get_upload_credentials(object_key: str) -> dict:
    """申请 STS 临时凭证（占位实现）。

    TODO: 接入腾讯云 STS（qcloud-python-sdk / cos-sts），返回带 security_token 的临时凭证。
    """
    return {
        "bucket": settings.COS_BUCKET,
        "region": settings.COS_REGION,
        "object_key": object_key,
        "security_token": None,
        "expired": False,
    }
