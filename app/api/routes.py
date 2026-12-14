import logging

from fastapi import APIRouter, Depends, HTTPException, status
from openai import APIError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..models import Message, User
from ..schemas import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    LoginRequest,
    LoginResponse,
)
from ..services.auth import create_access_token, verify_password
from ..services.deepseek import DeepSeekService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["api"])


@router.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(status="ok", service=settings.app_name)


@router.get("/sessions")
def sessions() -> list[dict]:
    # 目前没有会话表，返回空列表避免前端进入页面时报 404
    return []


@router.post("/auth/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> LoginResponse:
    user = db.execute(
        select(User).where(User.username == payload.username)
    ).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user.username)
    return LoginResponse(token=token, access_token=token, token_type="bearer")


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    if not settings.deepseek_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DEEPSEEK_API_KEY 未配置，请在 .env 中设置",
        )

    try:
        reply, model, usage = DeepSeekService(settings).chat(payload.message)
    except APIError as exc:
        logger.exception("DeepSeek API 调用失败")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="调用 DeepSeek API 失败",
        ) from exc
    except Exception as exc:
        logger.exception("DeepSeek API 调用出现未知错误")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="调用 DeepSeek API 时发生内部错误",
        ) from exc

    if payload.user_id is not None:
        user = db.get(User, payload.user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"用户 {payload.user_id} 不存在",
            )
        db.add_all(
            [
                Message(user_id=payload.user_id, role="user", content=payload.message),
                Message(user_id=payload.user_id, role="assistant", content=reply),
            ]
        )
        try:
            db.commit()
        except SQLAlchemyError as exc:
            db.rollback()
            logger.exception("聊天消息写入数据库失败")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="聊天消息保存失败",
            ) from exc

    return ChatResponse(reply=reply, model=model, usage=usage)
