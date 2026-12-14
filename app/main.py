import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router as api_router
from .config import get_settings
from .database import init_db

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        init_db()
        logger.info("数据库表初始化完成")
    except Exception:
        logger.exception("数据库初始化失败，依赖数据库的接口可能不可用")
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="基于 DeepSeek 大模型的教育问答后端",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
