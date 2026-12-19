import json
import logging
from collections import Counter
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from openai import APIError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..models import (
    ChatKnowledgePoint,
    ChatSession,
    Diagnosis,
    ExerciseAttempt,
    ExerciseQuestion,
    ExerciseSet,
    KnowledgeMastery,
    Message,
    User,
)
from ..schemas import (
    ChatRequest,
    ChatResponse,
    DiagnosisRequest,
    DiagnosisResponse,
    ExerciseAnswerResult,
    ExerciseGenerateRequest,
    ExerciseQuestionItem,
    ExerciseSetDetail,
    ExerciseSetItem,
    ExerciseSubmitResponse,
    HealthResponse,
    KnowledgeDistributionItem,
    LearningContextResponse,
    LearningReportResponse,
    LatestDiagnosisSummary,
    LoginRequest,
    LoginResponse,
    MistakeDayStat,
    MistakeItem,
    MistakeRecord,
    MistakeSetStat,
    MistakeStats,
    PracticeAccuracyItem,
    RegisterRequest,
    RegisterResponse,
    RepracticeRequest,
    SessionItem,
    SessionMessage,
    SubmitAnswersRequest,
)
from ..services.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from ..services.deepseek import DeepSeekService, build_chat_system_prompt
from ..services.knowledge import (
    ACCURACY_TREND_LIMIT,
    MASTERY_STREAK_THRESHOLD,
    RECENT_DAYS,
    answers_match,
    apply_mastery_weights,
    build_rule_based_advice,
    calculate_weights,
    decode_json_list,
    encode_json_list,
    extract_choice_letter,
    extract_knowledge_points,
    is_consolidated,
    mastered_points,
    parse_point_list,
    summarize_counter,
    update_knowledge_mastery,
)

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


def _diagnosis_summary(grade: str, weak_points: str = "", help_goal: str = "") -> str:
    lines = [f"年级：{grade}"]
    if weak_points:
        lines.append(f"数学薄弱知识点：{weak_points}")
    if help_goal:
        lines.append(f"希望获得的帮助：{help_goal}")
    return "\n".join(lines)


def _get_session(db: Session, session_id: int, user: User) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="会话不存在"
        )
    return session


def _latest_wrong_attempts(
    db: Session, user: User, exercise_set_id: int | None = None
) -> list[tuple[ExerciseAttempt, ExerciseQuestion, ExerciseSet]]:
    stmt = (
        select(ExerciseAttempt, ExerciseQuestion, ExerciseSet)
        .join(ExerciseQuestion, ExerciseAttempt.question_id == ExerciseQuestion.id)
        .join(ExerciseSet, ExerciseAttempt.set_id == ExerciseSet.id)
        .where(ExerciseAttempt.user_id == user.id)
        .order_by(ExerciseAttempt.created_at.desc(), ExerciseAttempt.id.desc())
    )
    if exercise_set_id is not None:
        stmt = stmt.where(ExerciseAttempt.set_id == exercise_set_id)

    latest: dict[int, tuple[ExerciseAttempt, ExerciseQuestion, ExerciseSet]] = {}
    for row in db.execute(stmt).all():
        attempt, question, exercise_set = row
        if question.id not in latest:
            latest[question.id] = (attempt, question, exercise_set)
    return [row for row in latest.values() if not row[0].is_correct]


def _mastery_map(db: Session, user_id: int) -> dict[str, KnowledgeMastery]:
    return {
        row.knowledge_point: row
        for row in db.execute(
            select(KnowledgeMastery).where(KnowledgeMastery.user_id == user_id)
        ).scalars()
    }


def _target_mistake_ids(record: ExerciseSet) -> list[int]:
    return [
        int(value)
        for value in decode_json_list(record.target_mistake_ids)
        if str(value).isdigit()
    ]


def _target_knowledge_points(record: ExerciseSet) -> list[str]:
    return [
        str(value).strip()
        for value in decode_json_list(record.target_knowledge_points)
        if str(value).strip()
    ]


def _exercise_learning_data(db: Session, user: User) -> dict:
    attempts = (
        db.execute(
            select(ExerciseAttempt, ExerciseQuestion)
            .join(ExerciseQuestion, ExerciseAttempt.question_id == ExerciseQuestion.id)
            .where(ExerciseAttempt.user_id == user.id)
            .order_by(ExerciseAttempt.created_at.desc(), ExerciseAttempt.id.desc())
        )
        .all()
    )
    wrong_all: Counter[str] = Counter()
    correct_all: Counter[str] = Counter()
    latest: dict[int, tuple[ExerciseAttempt, ExerciseQuestion]] = {}
    for attempt, question in attempts:
        point = question.knowledge_point or "数学综合"
        if attempt.is_correct:
            correct_all[point] += 1
        else:
            wrong_all[point] += 1
        if question.id not in latest:
            latest[question.id] = (attempt, question)

    wrong_latest: Counter[str] = Counter()
    correct_latest: Counter[str] = Counter()
    for attempt, question in latest.values():
        point = question.knowledge_point or "数学综合"
        if attempt.is_correct:
            correct_latest[point] += 1
        else:
            wrong_latest[point] += 1

    question_points: Counter[str] = Counter(
        row.knowledge_point
        for row in db.execute(
            select(ChatKnowledgePoint).where(ChatKnowledgePoint.user_id == user.id)
        ).scalars()
    )
    diagnosis = db.execute(
        select(Diagnosis)
        .where(Diagnosis.user_id == user.id)
        .order_by(Diagnosis.created_at.desc(), Diagnosis.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    return {
        "wrong_all": wrong_all,
        "correct_all": correct_all,
        "wrong_latest": wrong_latest,
        "correct_latest": correct_latest,
        "question_points": question_points,
        "diagnosis": diagnosis,
    }


def _exercise_context_text(
    db: Session,
    user: User,
    focus_points: list[str] | None = None,
) -> tuple[str, dict]:
    data = _exercise_learning_data(db, user)
    mastery_map = _mastery_map(db, user.id)
    weights = apply_mastery_weights(
        calculate_weights(data["wrong_latest"], data["correct_latest"]),
        mastery_map,
        MASTERY_STREAK_THRESHOLD,
    )
    weight_text = "；".join(
        f"{point} 权重 {weight}" for point, weight in sorted(
            weights.items(), key=lambda item: (-item[1], item[0])
        )[:8]
    )
    mastery_text = "；".join(
        f"{point} 掌握度 {row.mastery_level} 连续答对 {row.streak_correct}"
        for point, row in sorted(
            mastery_map.items(),
            key=lambda item: (-item[1].mastery_level, item[0]),
        )[:5]
    )
    parts = [
        "高频错题知识点：" + (summarize_counter(data["wrong_all"]) or "暂无"),
        "当前未掌握知识点：" + (summarize_counter(data["wrong_latest"]) or "暂无"),
        "已掌握知识点："
        + ("、".join(mastered_points(data["wrong_latest"], data["correct_latest"])) or "暂无"),
        "答疑提问涉及知识点：" + (summarize_counter(data["question_points"]) or "暂无"),
        "知识点掌握状态：" + (mastery_text or "暂无"),
        "出题权重参考：" + (weight_text or "暂无"),
    ]
    if focus_points:
        parts.append("本次指定重点知识点：" + "、".join(focus_points))
    if data["diagnosis"] is not None:
        parts.append("最近诊断摘要：" + data["diagnosis"].content[:800])
    return "\n".join(parts), data


def _get_exercise_set(db: Session, set_id: int, user: User) -> ExerciseSet:
    record = db.get(ExerciseSet, set_id)
    if record is None or record.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="练习不存在")
    return record


def _exercise_set_detail(
    record: ExerciseSet, db: Session | None = None
) -> ExerciseSetDetail:
    questions = sorted(record.questions, key=lambda item: item.order_index)
    latest_attempts: dict[int, ExerciseAttempt] = {}
    if db is not None:
        attempts = (
            db.execute(
                select(ExerciseAttempt)
                .where(ExerciseAttempt.set_id == record.id)
                .order_by(ExerciseAttempt.created_at.desc(), ExerciseAttempt.id.desc())
            )
            .scalars()
            .all()
        )
        for attempt in attempts:
            latest_attempts.setdefault(attempt.question_id, attempt)

    return ExerciseSetDetail(
        id=record.id,
        title=record.title,
        grade=record.grade,
        source=record.source,
        diagnosis_id=record.diagnosis_id,
        created_at=record.created_at.isoformat() if record.created_at else None,
        total=len(questions),
        correct_count=sum(
            1 for attempt in latest_attempts.values() if attempt.is_correct
        ),
        submitted=bool(latest_attempts),
        target_knowledge_points=_target_knowledge_points(record),
        target_mistake_ids=_target_mistake_ids(record),
        questions=[
            ExerciseQuestionItem(
                id=item.id,
                order_index=item.order_index,
                question=item.question,
                options=json.loads(item.options_json) if item.options_json else None,
                answer_type=item.answer_type,
                knowledge_point=item.knowledge_point,
                user_answer=latest.user_answer if latest else None,
                correct_answer=latest.correct_answer if latest else None,
                analysis=item.analysis if latest else None,
                is_correct=bool(latest.is_correct) if latest else None,
                has_attempt=latest is not None,
                attempt_id=latest.id if latest else None,
                attempted_at=latest.created_at.isoformat()
                if latest and latest.created_at
                else None,
            )
            for item in questions
            for latest in [latest_attempts.get(item.id)]
        ],
    )


def _normalize_generated_questions(raw: list[dict], count: int) -> list[dict]:
    normalized: list[dict] = []
    for item in raw:
        question = str(item.get("question", "")).strip()
        correct_answer = str(item.get("correct_answer", "")).strip()
        if not question or not correct_answer:
            continue
        options = item.get("options") or []
        if not isinstance(options, list):
            options = []
        answer_type = str(item.get("answer_type", "choice" if options else "short"))
        if answer_type not in {"choice", "short"}:
            answer_type = "choice" if options else "short"
        if answer_type == "choice":
            letter = extract_choice_letter(correct_answer)
            if letter:
                correct_answer = letter
        knowledge_point = str(item.get("knowledge_point", "")).strip()
        if not knowledge_point:
            found = extract_knowledge_points(question, 1)
            knowledge_point = found[0] if found else "数学综合"
        normalized.append(
            {
                "question": question,
                "options": [str(option) for option in options],
                "correct_answer": correct_answer,
                "analysis": str(item.get("analysis", "") or "暂无解析"),
                "knowledge_point": knowledge_point,
                "answer_type": answer_type,
            }
        )
        if len(normalized) >= count:
            break
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail="AI 生成的题目格式无效"
        )
    return normalized


def _create_exercise_set(
    db: Session,
    user: User,
    grade: str,
    questions: list[dict],
    title: str,
    source: str = "practice",
    diagnosis_id: int | None = None,
    target_mistake_ids: list[int] | None = None,
    target_knowledge_points: list[str] | None = None,
) -> ExerciseSet:
    record = ExerciseSet(
        user_id=user.id,
        title=title,
        grade=grade,
        source=source,
        diagnosis_id=diagnosis_id,
        target_mistake_ids=encode_json_list(target_mistake_ids or []),
        target_knowledge_points=encode_json_list(target_knowledge_points or []),
    )
    db.add(record)
    db.flush()
    for index, item in enumerate(questions):
        db.add(
            ExerciseQuestion(
                set_id=record.id,
                user_id=user.id,
                order_index=index + 1,
                question=item["question"],
                options_json=json.dumps(item["options"], ensure_ascii=False)
                if item["options"]
                else None,
                correct_answer=item["correct_answer"],
                analysis=item["analysis"],
                knowledge_point=item["knowledge_point"],
                answer_type=item["answer_type"],
            )
        )
    db.commit()
    db.refresh(record)
    return record


def _mistake_item(message: Message) -> MistakeItem:
    return MistakeItem(
        id=message.id,
        session_id=message.session_id,
        role=message.role,
        content=message.content,
        is_mistake=message.is_mistake,
        created_at=message.created_at.isoformat() if message.created_at else None,
    )


@router.get("/health", response_model=HealthResponse)
def health(settings: Settings = Depends(get_settings)) -> HealthResponse:
    return HealthResponse(status="ok", service=settings.app_name)


@router.post("/exercises/generate", response_model=ExerciseSetDetail)
def generate_exercises(
    payload: ExerciseGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> ExerciseSetDetail:
    if not settings.deepseek_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DEEPSEEK_API_KEY 未配置，请在 .env 中设置",
        )
    context, data = _exercise_context_text(db, current_user, payload.focus_points)
    focus = payload.focus_points or [
        point for point, _ in data["wrong_all"].most_common(3)
    ]
    try:
        raw = DeepSeekService(settings).generate_exercises(
            payload.grade, payload.count, context, focus
        )
    except APIError as exc:
        logger.exception("习题生成 API 调用失败")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="习题生成失败") from exc
    except Exception as exc:
        logger.exception("习题生成失败")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="习题生成失败") from exc

    questions = _normalize_generated_questions(raw, payload.count)
    try:
        record = _create_exercise_set(
            db,
            current_user,
            payload.grade,
            questions,
            title=f"{payload.grade}数学练习",
        )
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("练习保存失败")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="练习保存失败") from exc
    return _exercise_set_detail(record)


@router.get("/exercises", response_model=list[ExerciseSetItem])
def list_exercise_sets(
    diagnosis_id: int | None = Query(default=None, description="按诊断筛选练习"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ExerciseSetItem]:
    stmt = select(ExerciseSet).where(ExerciseSet.user_id == current_user.id)
    if diagnosis_id is not None:
        stmt = stmt.where(ExerciseSet.diagnosis_id == diagnosis_id)
    records = (
        db.execute(stmt.order_by(ExerciseSet.created_at.desc(), ExerciseSet.id.desc()))
        .scalars()
        .all()
    )
    question_counts = Counter(
        row.set_id
        for row in db.execute(
            select(ExerciseQuestion).where(ExerciseQuestion.user_id == current_user.id)
        ).scalars()
    )
    answered_pairs = {
        (row.set_id, row.question_id)
        for row in db.execute(
            select(ExerciseAttempt).where(ExerciseAttempt.user_id == current_user.id)
        ).scalars()
    }
    answered_counts = Counter(set_id for set_id, _ in answered_pairs)
    return [
        ExerciseSetItem(
            id=record.id,
            title=record.title,
            grade=record.grade,
            source=record.source,
            diagnosis_id=record.diagnosis_id,
            created_at=record.created_at.isoformat() if record.created_at else None,
            question_count=question_counts[record.id],
            answered_count=answered_counts[record.id],
            target_knowledge_points=_target_knowledge_points(record),
            target_mistake_ids=_target_mistake_ids(record),
        )
        for record in records
    ]


@router.post("/exercises/repractice", response_model=ExerciseSetDetail)
def replactice_mistakes(
    payload: RepracticeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> ExerciseSetDetail:
    if not settings.deepseek_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DEEPSEEK_API_KEY 未配置，请在 .env 中设置",
        )
    wrong_rows = _latest_wrong_attempts(db, current_user)
    if payload.mistake_ids:
        wanted = set(payload.mistake_ids)
        wrong_rows = [row for row in wrong_rows if row[0].id in wanted]
    focus: list[str] = []
    target_mistake_ids: list[int] = []
    for attempt, question, _ in wrong_rows:
        target_mistake_ids.append(attempt.id)
        if question.knowledge_point not in focus:
            focus.append(question.knowledge_point)
    if not focus:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="暂无可再练的错题"
        )

    context, _ = _exercise_context_text(db, current_user, focus)
    try:
        raw = DeepSeekService(settings).generate_exercises(
            "初中", payload.count, context, focus
        )
    except Exception as exc:
        logger.exception("错题再练生成失败")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="错题再练生成失败") from exc

    questions = _normalize_generated_questions(raw, payload.count)
    try:
        record = _create_exercise_set(
            db,
            current_user,
            "初中",
            questions,
            title="错题再练 · " + "、".join(focus[:2]),
            source="repractice",
            target_mistake_ids=target_mistake_ids,
            target_knowledge_points=focus,
        )
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("错题再练保存失败")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="练习保存失败") from exc
    return _exercise_set_detail(record)


@router.get("/exercises/{set_id}", response_model=ExerciseSetDetail)
def get_exercise_set(
    set_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExerciseSetDetail:
    return _exercise_set_detail(
        _get_exercise_set(db, set_id, current_user), db
    )


@router.post("/exercises/{set_id}/submit", response_model=ExerciseSubmitResponse)
def submit_exercise_answers(
    set_id: int,
    payload: SubmitAnswersRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExerciseSubmitResponse:
    record = _get_exercise_set(db, set_id, current_user)
    questions = sorted(record.questions, key=lambda item: item.order_index)
    results: list[ExerciseAnswerResult] = []
    for question in questions:
        user_answer = str(payload.answers.get(question.id, "") or "")
        is_correct = answers_match(user_answer, question.correct_answer)
        db.add(
            ExerciseAttempt(
                set_id=record.id,
                question_id=question.id,
                user_id=current_user.id,
                user_answer=user_answer,
                correct_answer=question.correct_answer,
                is_correct=is_correct,
            )
        )
        if record.source == "repractice":
            update_knowledge_mastery(
                db,
                current_user.id,
                question.knowledge_point,
                is_correct,
                MASTERY_STREAK_THRESHOLD,
            )
        results.append(
            ExerciseAnswerResult(
                question_id=question.id,
                question=question.question,
                user_answer=user_answer,
                correct_answer=question.correct_answer,
                is_correct=is_correct,
                analysis=question.analysis,
                knowledge_point=question.knowledge_point,
            )
        )
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("答题记录保存失败")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="答题记录保存失败") from exc

    return ExerciseSubmitResponse(
        set_id=record.id,
        correct_count=sum(1 for item in results if item.is_correct),
        total=len(results),
        results=results,
    )


@router.get("/sessions", response_model=list[SessionItem])
def sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SessionItem]:
    records = (
        db.execute(
            select(ChatSession)
            .where(ChatSession.user_id == current_user.id)
            .order_by(ChatSession.created_at.desc(), ChatSession.id.desc())
        )
        .scalars()
        .all()
    )
    return [
        SessionItem(
            id=record.id,
            title=record.title,
            diagnosis_id=record.diagnosis_id,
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
    _get_session(db, session_id, current_user)
    messages = (
        db.execute(
            select(Message)
            .where(
                Message.user_id == current_user.id,
                Message.session_id == session_id,
            )
            .order_by(Message.created_at.asc(), Message.id.asc())
        )
        .scalars()
        .all()
    )
    return [
        SessionMessage(
            id=message.id,
            role=message.role,
            content=message.content,
            is_mistake=message.is_mistake,
        )
        for message in messages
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

    mistake_context, mistake_points, mistake_count, _ = _safe_recent_mistake_context(
        db, current_user
    )
    exercise_context, exercise_data = _exercise_context_text(db, current_user)
    focus_points = mistake_points or [
        point for point, _ in exercise_data["wrong_all"].most_common(3)
    ]
    question_points = summarize_counter(exercise_data["question_points"])
    full_context = mistake_context
    if question_points:
        full_context += "\n答疑提问涉及知识点：" + question_points

    try:
        content, model, usage = DeepSeekService(settings).generate_diagnosis(
            payload.grade,
            payload.weak_points,
            payload.help_goal,
            mistake_context=full_context,
        )
        logger.info(
            "diagnosis generated: model=%s usage=%s mistake_context=%d",
            model,
            usage,
            mistake_count,
        )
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
    try:
        db.add(record)
        db.flush()  # 先拿到诊断 id，写进会话的 diagnosis_id

        session = ChatSession(
            user_id=current_user.id,
            title=f"{payload.grade}数学学情诊断",
            diagnosis_id=record.id,
        )
        db.add(session)
        db.flush()  # 会话 id 独立自增，消息用它作为 session_id

        summary = _diagnosis_summary(
            payload.grade, payload.weak_points or "", payload.help_goal or ""
        )
        db.add_all(
            [
                Message(
                    user_id=current_user.id,
                    session_id=session.id,
                    role="user",
                    content=summary,
                ),
                Message(
                    user_id=current_user.id,
                    session_id=session.id,
                    role="assistant",
                    content=content,
                ),
            ]
        )
        db.commit()
        db.refresh(record)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("学情诊断保存失败")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="学情诊断保存失败",
        ) from exc

    try:
        raw_questions = DeepSeekService(settings).generate_exercises(
            payload.grade,
            2,
            exercise_context,
            focus_points,
        )
        practice_questions = _normalize_generated_questions(raw_questions, 2)
        _create_exercise_set(
            db,
            current_user,
            payload.grade,
            practice_questions,
            title=f"{payload.grade}诊断配套练习",
            source="diagnosis",
            diagnosis_id=record.id,
        )
    except Exception:
        logger.exception("诊断配套练习生成失败，诊断报告已保存")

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


@router.get("/diagnoses", response_model=list[DiagnosisResponse])
def list_diagnoses(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DiagnosisResponse]:
    records = (
        db.execute(
            select(Diagnosis)
            .where(Diagnosis.user_id == current_user.id)
            .order_by(Diagnosis.created_at.desc(), Diagnosis.id.desc())
        )
        .scalars()
        .all()
    )
    return [_diagnosis_response(record) for record in records]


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

    if payload.session_id is not None:
        session = _get_session(db, payload.session_id, current_user)
        session_id = session.id
    else:
        session = ChatSession(user_id=user_id, title="初中数学答疑")
        db.add(session)
        db.flush()
        session_id = session.id

    diagnosis_content = None
    if session.diagnosis_id is not None:
        diagnosis = db.get(Diagnosis, session.diagnosis_id)
        if diagnosis is not None and diagnosis.user_id == user_id:
            diagnosis_content = diagnosis.content
    else:
        # 兼容旧数据：旧会话直接用诊断 id 作为 session_id
        legacy_diagnosis = db.get(Diagnosis, session_id)
        if legacy_diagnosis is not None and legacy_diagnosis.user_id == user_id:
            diagnosis_content = legacy_diagnosis.content

    history_stmt = select(Message).where(
        Message.user_id == user_id,
        Message.session_id == session_id,
    )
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

    mistake_context, _, _, _ = _safe_recent_mistake_context(db, current_user)
    system_prompt = build_chat_system_prompt(
        history,
        diagnosis_content=diagnosis_content,
        mistake_context=mistake_context,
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

    user_message = Message(
        user_id=user_id,
        session_id=session_id,
        role="user",
        content=payload.message,
    )
    db.add_all(
        [
            user_message,
            Message(
                user_id=user_id,
                session_id=session_id,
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

    question_points = extract_knowledge_points(payload.message, limit=3)
    if question_points:
        db.add_all(
            [
                ChatKnowledgePoint(
                    user_id=user_id,
                    session_id=session_id,
                    message_id=user_message.id,
                    knowledge_point=point,
                )
                for point in dict.fromkeys(question_points)
            ]
        )
        try:
            db.commit()
        except SQLAlchemyError:
            db.rollback()
            logger.exception("答疑知识点记录失败，不影响本次回答")

    return ChatResponse(reply=reply, model=model, usage=usage, session_id=session_id)


def _mistake_records(
    db: Session,
    user: User,
    exercise_set_id: int | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[MistakeRecord]:
    rows = _latest_wrong_attempts(db, user, exercise_set_id)
    repractice_sets = db.execute(
        select(ExerciseSet).where(
            ExerciseSet.user_id == user.id,
            ExerciseSet.source == "repractice",
        )
    ).scalars().all()

    by_attempt: dict[int, list[int]] = {}
    by_point: dict[str, list[int]] = {}
    for record in repractice_sets:
        for attempt_id in _target_mistake_ids(record):
            by_attempt.setdefault(attempt_id, []).append(record.id)
        for point in _target_knowledge_points(record):
            by_point.setdefault(point, []).append(record.id)

    mastery_map = _mastery_map(db, user.id)
    records: list[MistakeRecord] = []
    for attempt, question, exercise_set in rows[offset : offset + limit]:
        set_ids = by_attempt.get(attempt.id, [])
        if not set_ids:
            set_ids = by_point.get(question.knowledge_point, [])
        records.append(
            MistakeRecord(
                id=attempt.id,
                exercise_set_id=exercise_set.id,
                exercise_title=exercise_set.title,
                question_id=question.id,
                question=question.question,
                user_answer=attempt.user_answer or "（未作答）",
                correct_answer=attempt.correct_answer,
                analysis=question.analysis,
                knowledge_point=question.knowledge_point,
                created_at=attempt.created_at.isoformat() if attempt.created_at else None,
                repractice_status="repracticed" if set_ids else "pending",
                repractice_set_ids=set_ids,
                consolidated=is_consolidated(
                    mastery_map.get(question.knowledge_point), MASTERY_STREAK_THRESHOLD
                ),
            )
        )
    return records


def _recent_mistake_prompt_context(
    db: Session, user: User, limit: int = 10
) -> tuple[str, list[str], int, str]:
    records = _mistake_records(db, user, limit=limit)
    counter: Counter[str] = Counter(record.knowledge_point for record in records)

    if not counter:
        return "", [], len(records), "暂无可用于生成建议的错题知识点。"

    ranked = counter.most_common(6)
    detail = "；".join(f"{point}（{count} 次）" for point, count in ranked)
    summary = f"最近 {len(records)} 道错题涉及：{detail}。"
    prompt = summary + "请在学习建议和针对性练习中优先覆盖这些知识点。"
    return prompt, [point for point, _ in ranked], len(records), summary


def _safe_recent_mistake_context(
    db: Session, user: User
) -> tuple[str, list[str], int, str]:
    try:
        return _recent_mistake_prompt_context(db, user)
    except SQLAlchemyError:
        logger.exception("读取错题上下文失败，本次跳过知识点注入")
        return "", [], 0, "错题上下文暂时不可用。"


@router.get("/mistakes/stats", response_model=MistakeStats)
def mistake_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MistakeStats:
    rows = _latest_wrong_attempts(db, current_user)
    set_counter = Counter(exercise_set.id for _, _, exercise_set in rows)
    set_titles = {exercise_set.id: exercise_set.title for _, _, exercise_set in rows}
    day_counter = Counter(
        attempt.created_at.date().isoformat()
        if attempt.created_at
        else "unknown"
        for attempt, _, _ in rows
    )
    cutoff = datetime.now() - timedelta(days=7)

    by_set = sorted(
        [
            MistakeSetStat(
                exercise_set_id=set_id,
                title=set_titles[set_id],
                count=count,
            )
            for set_id, count in set_counter.items()
        ],
        key=lambda item: (-item.count, item.exercise_set_id),
    )
    by_day = [
        MistakeDayStat(date=date, count=count)
        for date, count in sorted(day_counter.items(), reverse=True)
    ]
    return MistakeStats(
        total=len(rows),
        recent_count=sum(
            1
            for attempt, _, _ in rows
            if attempt.created_at and attempt.created_at >= cutoff
        ),
        exercise_count=len(set_counter),
        by_set=by_set,
        by_day=by_day,
    )


@router.get("/mistakes/query", response_model=list[MistakeRecord])
@router.get("/mistakes", response_model=list[MistakeRecord])
def list_mistakes(
    exercise_set_id: int | None = Query(default=None, description="按练习筛选错题"),
    limit: int = Query(default=100, ge=1, le=500, description="返回条数上限"),
    offset: int = Query(default=0, ge=0, description="分页偏移量"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MistakeRecord]:
    return _mistake_records(db, current_user, exercise_set_id, limit, offset)


@router.get("/learning-context", response_model=LearningContextResponse)
def learning_context(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LearningContextResponse:
    _, points, count, summary = _safe_recent_mistake_context(db, current_user)
    data = _exercise_learning_data(db, current_user)
    return LearningContextResponse(
        mistake_count=count,
        knowledge_points=points,
        question_points=list(data["question_points"].keys()),
        summary=summary,
    )


@router.get("/report", response_model=LearningReportResponse)
def learning_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LearningReportResponse:
    """汇总当前用户的学习情况；建议由规则生成，不依赖模型调用。"""
    sets = db.execute(
        select(ExerciseSet)
        .where(ExerciseSet.user_id == current_user.id)
        .order_by(ExerciseSet.created_at.desc(), ExerciseSet.id.desc())
    ).scalars().all()

    trend: list[PracticeAccuracyItem] = []
    for record in sets:
        attempts = db.execute(
            select(ExerciseAttempt).where(
                ExerciseAttempt.set_id == record.id,
                ExerciseAttempt.user_id == current_user.id,
            )
        ).scalars().all()
        if not attempts:
            continue
        total = len(attempts)
        correct = sum(1 for attempt in attempts if attempt.is_correct)
        trend.append(
            PracticeAccuracyItem(
                practice_id=record.id,
                created_at=record.created_at.isoformat() if record.created_at else None,
                correct_count=correct,
                total=total,
                accuracy=round(correct / total * 100, 1) if total else 0.0,
            )
        )
        if len(trend) >= ACCURACY_TREND_LIMIT:
            break

    wrong_rows = _latest_wrong_attempts(db, current_user)
    mastery_map = _mastery_map(db, current_user.id)
    distribution_counter: Counter[str] = Counter()
    for _, question, _ in wrong_rows:
        point = question.knowledge_point or "数学综合"
        if is_consolidated(mastery_map.get(point), MASTERY_STREAK_THRESHOLD):
            continue
        distribution_counter[point] += 1
    distribution = [
        KnowledgeDistributionItem(knowledge_point=point, count=count)
        for point, count in sorted(
            distribution_counter.items(), key=lambda item: (-item[1], item[0])
        )
    ]

    diagnosis = db.execute(
        select(Diagnosis)
        .where(Diagnosis.user_id == current_user.id)
        .order_by(Diagnosis.created_at.desc(), Diagnosis.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    latest_diagnosis = None
    if diagnosis is not None:
        latest_diagnosis = LatestDiagnosisSummary(
            grade=diagnosis.grade,
            weak_points=parse_point_list(diagnosis.weak_points),
            weak_points_raw=diagnosis.weak_points,
            created_at=diagnosis.created_at.isoformat() if diagnosis.created_at else None,
            summary=(diagnosis.content or "")[:500],
        )

    cutoff = datetime.now() - timedelta(days=RECENT_DAYS)
    recent_practice_count = len(
        db.execute(
            select(ExerciseSet.id)
            .join(ExerciseAttempt, ExerciseSet.id == ExerciseAttempt.set_id)
            .where(
                ExerciseSet.user_id == current_user.id,
                ExerciseAttempt.user_id == current_user.id,
                ExerciseSet.created_at >= cutoff,
            )
            .distinct()
        ).scalars().all()
    )
    recent_mistake_count = sum(
        1
        for attempt, _, _ in wrong_rows
        if attempt.created_at and attempt.created_at >= cutoff
    )

    recent_window = trend[:5]
    recent_accuracy = (
        round(sum(item.accuracy for item in recent_window) / len(recent_window), 1)
        if recent_window
        else None
    )
    advice = build_rule_based_advice(
        [
            {"knowledge_point": item.knowledge_point, "count": item.count}
            for item in distribution
        ],
        recent_accuracy,
        latest_diagnosis.weak_points if latest_diagnosis else [],
        MASTERY_STREAK_THRESHOLD,
    )

    return LearningReportResponse(
        accuracy_trend=trend,
        knowledge_distribution=distribution,
        latest_diagnosis=latest_diagnosis,
        recent_practice_count=recent_practice_count,
        recent_mistake_count=recent_mistake_count,
        next_step_advice=advice,
        advice_source="rule",
    )


def _set_mistake(
    db: Session, message_id: int, user: User, value: bool
) -> MistakeItem:
    message = db.get(Message, message_id)
    if message is None or message.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="消息不存在"
        )
    message.is_mistake = value
    try:
        db.commit()
        db.refresh(message)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("更新错题标记失败")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="更新错题标记失败"
        ) from exc
    return _mistake_item(message)


@router.post("/messages/{message_id}/mistake", response_model=MistakeItem)
def mark_mistake(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MistakeItem:
    return _set_mistake(db, message_id, current_user, True)


@router.delete("/messages/{message_id}/mistake", response_model=MistakeItem)
def unmark_mistake(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MistakeItem:
    return _set_mistake(db, message_id, current_user, False)
