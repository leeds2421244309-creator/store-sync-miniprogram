"""统一响应模型与分页结构。

约定（与前端 D-02 API 规范对齐）：
- 成功：{ "code": 200, "message": "ok", "data": ... }
- 分页：data = { "list": [...], "total": n, "page": p, "page_size": s }
- 失败：由全局异常处理器统一组装同样结构，code 为业务错误码。
"""

from typing import Generic, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    code: int = 200
    message: str = "ok"
    data: Optional[T] = None

    @classmethod
    def ok(cls, data: Optional[T] = None, message: str = "ok") -> "ApiResponse[T]":
        return cls(code=200, message=message, data=data)

    @classmethod
    def fail(cls, code: int, message: str, data: Optional[T] = None) -> "ApiResponse[T]":
        return cls(code=code, message=message, data=data)


class PageData(BaseModel, Generic[T]):
    list: list[T]
    total: int
    page: int
    page_size: int

    @classmethod
    def build(cls, items: list[T], total: int, page: int, page_size: int) -> "PageData[T]":
        return cls(list=items, total=total, page=page, page_size=page_size)
