from openai import OpenAI

from ..config import Settings

DEFAULT_SYSTEM_PROMPT = (
    "你是一位专业、耐心的初中数学辅导老师。请用清晰易懂的语言回答学生的问题，"
    "必要时分步骤讲解并给出例子；不确定的内容请如实说明。"
)

DIAGNOSIS_SYSTEM_PROMPT = """你是「智数课堂」的初中数学学情诊断助手。请根据学生填写的信息，用中文 Markdown 输出以下四个部分，标题严格保持一致：

## 一、{grade}数学核心知识点梳理
## 二、针对薄弱点的学习建议
## 三、3 道针对性练习题（含答案与解析）
## 四、推荐学习资源类型

要求：
1. 第一部分按模块梳理该年级初中数学核心知识点；
2. 如果薄弱知识点为空，第二部分给出该年级通用学习建议，第三部分给出该年级常见综合题；
3. 第三部分必须给出 3 道题，每题都要写清题目、答案和解析；
4. 第四部分只推荐资源类型（如课本、练习册、视频课、错题本等），不要编造具体链接；
5. 语言适合初中生，简洁清晰，不要出现其他学科内容。
"""

FIRST_QUESTION_PROMPT = (
    "这是学生在本次会话中首次提问。请先给出简要解析：直接说明思路和结论，"
    "控制在 3-5 句以内，不要一次性展开完整分步讲解。"
    "结尾必须明确提示：'如需更详细步骤可继续追问'。"
)

FOLLOWUP_PROMPT = (
    "这是学生基于上一轮回答的追问。你必须给出比上一轮更细的分步讲解："
    "拆分为清晰步骤，补充公式依据、关键推导、易错点，必要时举例说明。"
    "不要重复上一轮的原答案，也不要原样复述已经给出的结论，直接深化和展开。"
)


def build_chat_system_prompt(
    history: list[dict[str, str]],
    *,
    diagnosis_content: str | None = None,
) -> str:
    """按首问/追问拼接系统提示词与会话上下文。"""
    parts = [DEFAULT_SYSTEM_PROMPT]
    if diagnosis_content:
        parts.append(
            "请结合以下学情诊断结果回答该学生的问题：\n" + diagnosis_content[:4000]
        )

    if history:
        parts.append(FOLLOWUP_PROMPT)
        lines = [
            f"{'学生' if item['role'] == 'user' else '老师'}：{item['content']}"
            for item in history[-8:]
        ]
        parts.append("以下是本次会话的历史对话，供你延续上下文：\n" + "\n".join(lines))
    else:
        parts.append(FIRST_QUESTION_PROMPT)

    return "\n\n".join(parts)


class DeepSeekService:
    """通过 OpenAI 兼容协议调用 DeepSeek 官方 API。"""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = OpenAI(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
            timeout=settings.deepseek_timeout,
        )

    def chat(
        self, message: str, system_prompt: str = DEFAULT_SYSTEM_PROMPT
    ) -> tuple[str, str, dict[str, int] | None]:
        response = self.client.chat.completions.create(
            model=self.settings.deepseek_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": message},
            ],
            stream=False,
        )

        reply = response.choices[0].message.content or ""
        usage = None
        if response.usage is not None:
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }
        return reply, response.model, usage

    def generate_diagnosis(
        self, grade: str, weak_points: str = "", help_goal: str = ""
    ) -> tuple[str, str, dict[str, int] | None]:
        """根据学生填写的学情信息生成 Markdown 诊断报告。"""
        response = self.client.chat.completions.create(
            model=self.settings.deepseek_model,
            messages=[
                {
                    "role": "system",
                    "content": DIAGNOSIS_SYSTEM_PROMPT.format(grade=grade),
                },
                {
                    "role": "user",
                    "content": (
                        f"年级：{grade}\n"
                        f"数学薄弱知识点：{weak_points or '未提供'}\n"
                        f"希望获得的帮助：{help_goal or '未提供'}"
                    ),
                },
            ],
            stream=False,
        )

        content = response.choices[0].message.content or ""
        usage = None
        if response.usage is not None:
            usage = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }
        return content, response.model, usage
