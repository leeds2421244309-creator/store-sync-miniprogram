
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1 import api_router
from app.core.exceptions import BusinessError
from app.schemas.common import ApiResponse

app = FastAPI(
    title="StoreSync API",
    description="StoreSync 美业门店协同管理系统 API",
    version="1.0.0",
)


@app.exception_handler(BusinessError)
async def business_error_handler(request: Request, exc: BusinessError):
    return JSONResponse(
        status_code=200,
        content=ApiResponse.fail(exc.code, exc.message).model_dump(),
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=200,
        content=ApiResponse.fail(400, "请求参数校验错误", str(exc.errors())).model_dump(),
    )


@app.get("/")
async def root():
    return ApiResponse.ok({"service": "storesync-api"}).model_dump()


@app.get("/api/v1/health")
async def health_check():
    return ApiResponse.ok({
        "service": "storesync-api",
        "status": "healthy",
    }).model_dump()


app.include_router(api_router)
