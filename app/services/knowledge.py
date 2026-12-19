import json
import re
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import KnowledgeMastery

RECENT_DAYS = 14
ACCURACY_TREND_LIMIT = 10
MASTERY_STREAK_THRESHOLD = 5

MATH_TOPIC_KEYWORDS = (
    "锐角三角函数",
    "反比例函数",
    "一元二次方程",
    "二次函数",
    "相似三角形",
    "全等三角形",
    "勾股定理",
    "二次根式",
    "函数图像",
    "平行线",
    "四边形",
    "几何证明",
    "因式分解",
    "不等式",
    "平均数",
    "三角形",
    "概率",
    "统计",
    "方差",
    "分式",
    "方程",
    "函数",
    "实数",
    "有理数",
    "圆",
)


def extract_knowledge_points(text: str, limit: int = 3) -> list[str]:
    """从题目、解析或提问中提取知识点，优先匹配具体术语。"""
    if not text:
        return []
    hits = [keyword for keyword in MATH_TOPIC_KEYWORDS if keyword in text]
    unique: list[str] = []
    for keyword in sorted(hits, key=len, reverse=True):
        if not any(keyword in existing for existing in unique):
            unique.append(keyword)
    if unique:
        return unique[:limit]

    cleaned = re.sub(r"\s+", " ", text).strip()
    for fragment in re.split(r"[。！？；;，,：:]", cleaned):
        fragment = fragment.strip(" 的了的在是和 ")
        if 4 <= len(fragment) <= 28:
            return [fragment]
    return []


def summarize_counter(counter: Counter[str], limit: int = 6) -> str:
    """把计数结果转成“知识点（n 次）”摘要。"""
    if not counter:
        return ""
    return "；".join(
        f"{point}（{count} 次）" for point, count in counter.most_common(limit)
    )


def calculate_weights(
    wrong: Counter[str], correct: Counter[str]
) -> dict[str, float]:
    """错题越多权重越高，答对越多权重越低，最低保留少量采样。"""
    weights: dict[str, float] = {}
    for point in set(wrong) | set(correct):
        raw = 1.0 + 2.5 * wrong[point] - 1.5 * correct[point]
        weights[point] = max(0.2, min(8.0, round(raw, 2)))
    return weights


def mastered_points(
    wrong: Counter[str], correct: Counter[str], threshold: int = 2
) -> list[str]:
    """连续答对且没有新增错误的知识点视为已掌握。"""
    return [
        point
        for point, count in correct.items()
        if count >= threshold and count > wrong[point]
    ]


def parse_point_list(value: str | None) -> list[str]:
    """把诊断里的薄弱点文本拆成列表。"""
    if not value:
        return []
    parts = re.split(r"[,，、;；\n\r]+", str(value))
    result: list[str] = []
    for part in parts:
        point = part.strip()
        if point and point not in result:
            result.append(point)
    return result


def encode_json_list(values: list) -> str:
    return json.dumps(values, ensure_ascii=False)


def decode_json_list(raw: str | None) -> list:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def update_knowledge_mastery(
    db: Session,
    user_id: int,
    knowledge_point: str,
    is_correct: bool,
    threshold: int = MASTERY_STREAK_THRESHOLD,
) -> KnowledgeMastery | None:
    """在再练提交后按知识点更新掌握状态；原始作答记录不改动。"""
    point = str(knowledge_point or "").strip()
    if not point:
        return None
    record = db.execute(
        select(KnowledgeMastery).where(
            KnowledgeMastery.user_id == user_id,
            KnowledgeMastery.knowledge_point == point,
        )
    ).scalar_one_or_none()
    if record is None:
        record = KnowledgeMastery(
            user_id=user_id,
            knowledge_point=point,
            correct_count=0,
            wrong_count=0,
            streak_correct=0,
            mastery_level=50,
        )
        db.add(record)

    if is_correct:
        record.correct_count += 1
        record.streak_correct += 1
    else:
        record.wrong_count += 1
        record.streak_correct = 0

    raw_level = 50 + 8 * record.correct_count - 12 * record.wrong_count
    raw_level += 6 * record.streak_correct
    record.mastery_level = max(0, min(100, round(raw_level)))
    record.updated_at = datetime.now()
    return record


def is_consolidated(
    mastery: KnowledgeMastery | None, threshold: int = MASTERY_STREAK_THRESHOLD
) -> bool:
    return bool(mastery and mastery.streak_correct >= threshold)


def mastery_adjustment(
    mastery: KnowledgeMastery | None, threshold: int = MASTERY_STREAK_THRESHOLD
) -> float:
    """掌握度越低权重越高；连续答对达标后显著降低权重。"""
    if mastery is None:
        return 1.0
    level = mastery.mastery_level or 50
    adjustment = 1 + (100 - level) / 25
    if mastery.streak_correct >= threshold:
        adjustment *= 0.4
    return round(max(0.2, min(2.5, adjustment)), 2)


def apply_mastery_weights(
    weights: dict[str, float],
    mastery_map: dict[str, KnowledgeMastery],
    threshold: int = MASTERY_STREAK_THRESHOLD,
) -> dict[str, float]:
    return {
        point: round(
            max(0.2, min(8.0, weight * mastery_adjustment(mastery_map.get(point), threshold))),
            2,
        )
        for point, weight in weights.items()
    }


def build_rule_based_advice(
    distribution: list[dict],
    recent_accuracy: float | None,
    weak_points: list[str],
    threshold: int = MASTERY_STREAK_THRESHOLD,
) -> str:
    """报告建议的兜底规则，不依赖模型调用。"""
    top_points = [item["knowledge_point"] for item in distribution[:2]]
    if not top_points:
        if weak_points:
            return (
                f"错题已全部巩固，建议围绕诊断薄弱点“{weak_points[0]}”"
                "做 1 组基础练习，保持现有正确率。"
            )
        return "当前错题较少，建议保持每两周复习一次，并继续完成常规练习。"

    points_text = "、".join(top_points)
    wrong_count = distribution[0].get("count", 0) if distribution else 0
    practice_count = min(5, max(3, wrong_count))

    if recent_accuracy is None:
        accuracy_text = "最近暂无完整练习成绩"
    elif recent_accuracy < 60:
        accuracy_text = f"最近正确率 {recent_accuracy:.1f}%，先回看基础概念"
    elif recent_accuracy < 80:
        accuracy_text = f"最近正确率 {recent_accuracy:.1f}%，建议先完成错题再练"
    else:
        accuracy_text = f"最近正确率 {recent_accuracy:.1f}%，基础较稳"

    advice = f"优先巩固{points_text}，再练 {practice_count} 题；{accuracy_text}。"
    overlap = [point for point in top_points if point in weak_points]
    if overlap:
        advice += f" 诊断薄弱点“{overlap[0]}”也需同步复查。"
    return advice


def _basic_answer_text(value: str | None) -> str:
    """去空格、转半角、统一大小写，并去掉“答案：”前缀。"""
    if value is None:
        return ""
    text = str(value).strip().lower()
    text = "".join(
        chr(ord(char) - 0xFEE0) if 0xFF01 <= ord(char) <= 0xFF5E else char
        for char in text
    )
    text = text.replace("－", "-").replace("×", "*").replace("÷", "/").replace("＝", "=")
    return re.sub(r"^(答案|正确答案|答)[:：是为]?", "", text).strip()


def extract_choice_letter(value: str | None) -> str | None:
    """从 A / A. 题干 / (B) 等格式中只取选项字母。"""
    text = _basic_answer_text(value)
    match = re.match(r"^[（(]?\s*([a-d])\s*(?:[）.、:：\-]|\s|$)", text)
    return match.group(1).upper() if match else None


def normalize_answer(value: str | None) -> str:
    """填空题答案归一化：去空格、全半角、大小写和常见标点。"""
    text = _basic_answer_text(value)
    return re.sub(r"[\s，,。．、]", "", text)


def answers_match(user_answer: str | None, correct_answer: str | None) -> bool:
    """选择题只比较 A/B/C/D；填空题做归一化后比较。"""
    user_letter = extract_choice_letter(user_answer)
    correct_letter = extract_choice_letter(correct_answer)
    if user_letter or correct_letter:
        return bool(user_letter and correct_letter and user_letter == correct_letter)

    left = normalize_answer(user_answer)
    right = normalize_answer(correct_answer)
    if not left or not right:
        return False
    if left == right:
        return True
    try:
        return Decimal(left) == Decimal(right)
    except (InvalidOperation, ValueError):
        return False
