from openai import OpenAI

from ..config import Settings

DEFAULT_SYSTEM_PROMPT = (
    "你是一位专业、耐心的教育助手。请用清晰易懂的语言回答学生的问题，"
    "必要时分步骤讲解并给出例子；不确定的内容请如实说明。"
)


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
