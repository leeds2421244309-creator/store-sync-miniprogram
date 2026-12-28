"""业务异常定义。全局异常处理器在 main.py 注册，统一组装 ApiResponse 结构。

错误码约定：
- 400 参数错误 / 401 未登录 / 403 无权限 / 404 不存在
- 1xxx 业务类错误（如门店状态非法、审核退回未填原因）
"""


class BusinessError(Exception):
    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


class BadRequestError(BusinessError):
    def __init__(self, message: str = "请求参数错误"):
        super().__init__(400, message)


class UnauthorizedError(BusinessError):
    def __init__(self, message: str = "未登录或登录已过期"):
        super().__init__(401, message)


class ForbiddenError(BusinessError):
    def __init__(self, message: str = "无权限执行此操作"):
        super().__init__(403, message)


class NotFoundError(BusinessError):
    def __init__(self, message: str = "资源不存在"):
        super().__init__(404, message)
