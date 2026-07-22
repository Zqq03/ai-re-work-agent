from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import settings
from core.exceptions import register_exception_handlers
from api.auth import router as auth_router
from api.tickets import router as tickets_router
from api.agent_runs import router as agent_runs_router
from api.approvals import router as approvals_router
from api.audit import router as audit_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI研发支持工单Agent API",
        description="受权限和流程约束的任务型Agent系统",
        version="1.0.0"
    )

    # CORS配置
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.FRONTEND_CORS_ORIGIN],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注册异常处理器
    register_exception_handlers(app)

    # 注册路由
    app.include_router(auth_router, prefix="/api")
    app.include_router(tickets_router, prefix="/api")
    app.include_router(agent_runs_router, prefix="/api")
    app.include_router(approvals_router, prefix="/api")
    app.include_router(audit_router, prefix="/api")

    @app.get("/health")
    async def health_check():
        return {"status": "ok", "env": settings.ENV}

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.ENV == "dev"
    )
