import logging

from fastapi import APIRouter, Depends, HTTPException, status
from openai import APIError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..models import Diagnosis, Message, User
from ..schemas import (
    ChatRequest,
    ChatResponse,
    DiagnosisRequest,
    DiagnosisResponse,
    HealthResponse,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RegisterResponse,
    SessionItem,
    SessionMessage,
)
from ..services.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from ..services.deepseek import DeepSeekService, build_chat_system_prompt

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["api"])


def _diagnosis_response(record: Diagnosis) -> DiagnosisResponse:
    return DiagnosisResponse(
        id=record.id,
        grade=record.grade,
        weak_points=record.weak_points,
        help_goal=record.help_goal,
        content=record.content,
        created_at=record.created_at.isoformat() if record.created_at else None,
    )


@router.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(status="ok", service=settings.app_name)


@router.get("/sessions", response_model=list[SessionItem])
def sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SessionItem]:
    records = (
        db.execute(
            select(Diagnosis)
            .where(Diagnosis.user_id == current_user.id)
            .order_by(Diagnosis.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [
        SessionItem(
            id=record.id,
            title=f"{record.grade}数学学情诊断",
            created_at=record.created_at.isoformat() if record.created_at else None,
        )
        for record in records
    ]


@router.get("/sessions/{session_id}/messages", response_model=list[SessionMessage])
def session_messages(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SessionMessage]:
    record = db.get(Diagnosis, session_id)
    if record is None or record.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="诊断记录不存在"
        )

    summary = [f"年级：{record.grade}"]
    if record.weak_points:
        summary.append(f"数学薄弱知识点：{record.weak_points}")
    if record.help_goal:
        summary.append(f"希望获得的帮助：{record.help_goal}")

    return [
        SessionMessage(role="user", content="\n".join(summary)),
        SessionMessage(role="assistant", content=record.content),
    ]


@router.post("/diagnosis", response_model=DiagnosisResponse)
def create_diagnosis(
    payload: DiagnosisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> DiagnosisResponse:
    if not settings.deepseek_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DEEPSEEK_API_KEY 未配置，请在 .env 中设置",
        )

    try:
        content, model, usage = DeepSeekService(settings).generate_diagnosis(
            payload.grade, payload.weak_points, payload.help_goal
        )
        logger.info("diagnosis generated: model=%s usage=%s", model, usage)
    except APIError as exc:
        logger.exception("DeepSeek API 调用失败")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="调用 DeepSeek API 失败",
        ) from exc
    except Exception as exc:
        logger.exception("学情诊断生成失败")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="学情诊断生成失败",
        ) from exc

    record = Diagnosis(
        user_id=current_user.id,
        grade=payload.grade,
        weak_points=payload.weak_points or "",
        help_goal=payload.help_goal or "",
        content=content,
    )
    db.add(record)
    try:
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("学情诊断保存失败")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="学情诊断保存失败",
        ) from exc

    return _diagnosis_response(record)


@router.get("/diagnosis/{diagnosis_id}", response_model=DiagnosisResponse)
def get_diagnosis(
    diagnosis_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DiagnosisResponse:
    record = db.get(Diagnosis, diagnosis_id)
    if record is None or record.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="诊断记录不存在"
        )
    return _diagnosis_response(record)


@router.post("/auth/register", response_model=RegisterResponse)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
) -> RegisterResponse:
    username = payload.username.strip()
    if not username:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="用户名不能为空"
        )

    exists = db.execute(
        select(User).where(User.username == username)
    ).scalar_one_or_none()
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="用户名已存在"
        )

    user = User(username=username, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="用户名已存在"
        ) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("用户注册失败")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="注册失败"
        ) from exc

    return RegisterResponse(message="注册成功", username=username)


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
    current_user: User = Depends(get_current_user),
) -> ChatResponse:
    if not settings.deepseek_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DEEPSEEK_API_KEY 未配置，请在 .env 中设置",
        )

    user_id = current_user.id

    diagnosis_content = None
    if payload.session_id is not None:
        diagnosis = db.get(Diagnosis, payload.session_id)
        if diagnosis is None or diagnosis.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="诊断记录不存在"
            )
        diagnosis_content = diagnosis.content

    history: list[dict[str, str]] = []
    if user_id is not None:
        history_stmt = select(Message).where(Message.user_id == user_id)
        if payload.session_id is None:
            history_stmt = history_stmt.where(Message.session_id.is_(None))
        else:
            history_stmt = history_stmt.where(Message.session_id == payload.session_id)
        history_rows = (
            db.execute(
                history_stmt.order_by(Message.created_at.desc(), Message.id.desc()).limit(12)
            )
            .scalars()
            .all()
        )
        history = [
            {"role": message.role, "content": message.content}
            for message in reversed(history_rows)
        ]

    system_prompt = build_chat_system_prompt(
        history, diagnosis_content=diagnosis_content
    )

    try:
        reply, model, usage = DeepSeekService(settings).chat(
            payload.message, system_prompt=system_prompt
        )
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

    user_id = current_user.id
    if user_id is not None:
        user = db.get(User, user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"用户 {user_id} 不存在",
            )
        db.add_all(
            [
                Message(
                    user_id=user_id,
                    session_id=payload.session_id,
                    role="user",
                    content=payload.message,
                ),
                Message(
                    user_id=user_id,
                    session_id=payload.session_id,
                    role="assistant",
                    content=reply,
                ),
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
