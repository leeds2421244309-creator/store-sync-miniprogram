"""API v1 路由聚合入口。"""

from fastapi import APIRouter

from app.api.v1 import auth, brands, dashboard, stores, submissions, task_templates, tasks

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router, tags=["认证"])
api_router.include_router(brands.router)
api_router.include_router(stores.router)
api_router.include_router(task_templates.router)
api_router.include_router(tasks.router)
api_router.include_router(submissions.router)
api_router.include_router(dashboard.router)

# 后续模块在此挂载：
# from app.api.v1 import files
# api_router.include_router(files.router, prefix="/files", tags=["文件"])
