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


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64, description="用户名")
    password: str = Field(..., min_length=1, max_length=128, description="密码")


class LoginResponse(BaseModel):
    token: str = Field(..., description="JWT 格式的访问令牌")
    access_token: str = Field(..., description="与 token 相同，兼容常见的客户端字段名")
    token_type: str = Field(default="bearer", description="令牌类型")
