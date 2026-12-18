import re
from collections import Counter
from decimal import Decimal, InvalidOperation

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
