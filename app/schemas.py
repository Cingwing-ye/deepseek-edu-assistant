from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000, description="用户提问内容")
    user_id: int | None = Field(
        default=None, description="可选；传入后会将本次问答写入该用户的 messages 记录"
    )


class ChatResponse(BaseModel):
    reply: str = Field(..., description="DeepSeek 的回答")
    model: str = Field(..., description="实际使用的模型")
    usage: dict[str, int] | None = Field(default=None, description="token 用量")


class HealthResponse(BaseModel):
    status: str
    service: str
