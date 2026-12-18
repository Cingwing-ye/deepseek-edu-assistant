"""一次性修正历史答题记录的判题结果。

按当前 answers_match() 规则重新比较 user_answer 和 exercise_questions.correct_answer，
只更新不一致的 exercise_attempts.is_correct，不删除任何记录，可重复运行。
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.models import ExerciseAttempt, ExerciseQuestion  # noqa: E402
from app.services.knowledge import answers_match  # noqa: E402


def main() -> None:
    fixed = 0
    total = 0

    with SessionLocal() as db:
        rows = db.execute(
            select(ExerciseAttempt, ExerciseQuestion).join(
                ExerciseQuestion, ExerciseAttempt.question_id == ExerciseQuestion.id
            )
        ).all()

        for attempt, question in rows:
            total += 1
            expected = bool(
                answers_match(attempt.user_answer, question.correct_answer)
            )
            if bool(attempt.is_correct) != expected:
                attempt.is_correct = expected
                fixed += 1

        db.commit()

    print(f"检查了 {total} 条答题记录，修正了 {fixed} 条")


if __name__ == "__main__":
    main()
