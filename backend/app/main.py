
from fastapi import FastAPI

app = FastAPI(
    title="StoreSync API",
    description="StoreSync 美业门店协同管理系统 API",
    version="1.0.0",
)


@app.get("/")
async def root():
    return {
        "code": 200,
        "message": "StoreSync API is running",
        "data": None,
    }


@app.get("/api/v1/health")
async def health_check():
    return {
        "code": 200,
        "message": "服务运行正常",
        "data": {
            "service": "storesync-api",
            "status": "healthy",
        },
    }
