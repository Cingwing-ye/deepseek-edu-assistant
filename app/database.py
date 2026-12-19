from collections.abc import Generator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings

settings = get_settings()

engine = create_engine(
    settings.sqlalchemy_url,
    connect_args={"check_same_thread": False},
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=settings.debug,
)


@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """所有 SQLAlchemy 模型的基类。"""


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """创建数据库中尚不存在的表（生产环境建议改用 Alembic 迁移）。"""
    from . import models  # noqa: F401  确保模型已注册到 Base.metadata

    Base.metadata.create_all(bind=engine)

    # 已有数据库通过 create_all 不会补列，这里做一次轻量兼容升级
    inspector = inspect(engine)
    if "users" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("users")}
        if "password_hash" not in columns:
            with engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)")
                )

    inspector = inspect(engine)
    if "exercise_sets" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("exercise_sets")}
        if "target_mistake_ids" not in columns:
            with engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE exercise_sets ADD COLUMN target_mistake_ids TEXT")
                )
        if "target_knowledge_points" not in columns:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "ALTER TABLE exercise_sets ADD COLUMN target_knowledge_points TEXT"
                    )
                )

    inspector = inspect(engine)
    if "messages" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("messages")}
        if "session_id" not in columns:
            with engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE messages ADD COLUMN session_id INTEGER")
                )
        if "is_mistake" not in columns:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "ALTER TABLE messages ADD COLUMN is_mistake BOOLEAN NOT NULL DEFAULT 0"
                    )
                )

    # 历史数据兼容：把旧诊断补成会话，把未关联会话的旧消息归入一个普通会话
    with engine.begin() as connection:
        for row in connection.execute(
            text("SELECT id, user_id, grade FROM diagnoses")
        ).fetchall():
            existing = connection.execute(
                text("SELECT id FROM chat_sessions WHERE diagnosis_id = :diagnosis_id"),
                {"diagnosis_id": row.id},
            ).fetchone()
            if existing is None:
                new_session_id = connection.execute(
                    text(
                        "INSERT INTO chat_sessions (user_id, title, diagnosis_id) "
                        "VALUES (:user_id, :title, :diagnosis_id)"
                    ),
                    {
                        "user_id": row.user_id,
                        "title": f"{row.grade}数学学情诊断",
                        "diagnosis_id": row.id,
                    },
                ).lastrowid
                connection.execute(
                    text(
                        "UPDATE messages SET session_id = :session_id "
                        "WHERE user_id = :user_id AND session_id = :old_session_id"
                    ),
                    {
                        "session_id": new_session_id,
                        "user_id": row.user_id,
                        "old_session_id": row.id,
                    },
                )

        for row in connection.execute(
            text("SELECT DISTINCT user_id FROM messages WHERE session_id IS NULL")
        ).fetchall():
            new_session_id = connection.execute(
                text(
                    "INSERT INTO chat_sessions (user_id, title) "
                    "VALUES (:user_id, :title)"
                ),
                {"user_id": row.user_id, "title": "初中数学答疑"},
            ).lastrowid
            connection.execute(
                text(
                    "UPDATE messages SET session_id = :session_id "
                    "WHERE user_id = :user_id AND session_id IS NULL"
                ),
                {"session_id": new_session_id, "user_id": row.user_id},
            )
