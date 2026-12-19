from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000, description="用户提问内容")
    user_id: int | None = Field(
        default=None, description="可选；传入后会将本次问答写入该用户的 messages 记录"
    )
    session_id: int | None = Field(
        default=None, description="可选；对应的学情诊断 id，作为后续答疑上下文"
    )


class ChatResponse(BaseModel):
    reply: str = Field(..., description="DeepSeek 的回答")
    model: str = Field(..., description="实际使用的模型")
    usage: dict[str, int] | None = Field(default=None, description="token 用量")
    session_id: int | None = Field(default=None, description="本次问答所属会话 id")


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


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64, description="用户名")
    password: str = Field(..., min_length=1, max_length=128, description="密码")


class RegisterResponse(BaseModel):
    message: str
    username: str


class DiagnosisRequest(BaseModel):
    grade: str = Field(..., min_length=1, max_length=32, description="年级，如初一/初二/初三")
    weak_points: str = Field(default="", max_length=1000, description="数学薄弱知识点，可留空")
    help_goal: str = Field(default="", max_length=1000, description="希望获得什么帮助，可留空")


class DiagnosisResponse(BaseModel):
    id: int
    grade: str
    weak_points: str
    help_goal: str
    content: str = Field(..., description="DeepSeek 生成的 Markdown 诊断报告")
    created_at: str | None = None


class SessionItem(BaseModel):
    id: int
    title: str
    diagnosis_id: int | None = None
    created_at: str | None = None


class SessionMessage(BaseModel):
    id: int
    role: str
    content: str
    is_mistake: bool = False


class MistakeItem(BaseModel):
    id: int
    session_id: int | None = None
    role: str
    content: str
    is_mistake: bool
    created_at: str | None = None


class MistakeRecord(BaseModel):
    id: int
    exercise_set_id: int
    exercise_title: str
    question_id: int
    question: str
    user_answer: str
    correct_answer: str
    analysis: str
    knowledge_point: str
    created_at: str | None = None
    repractice_status: str = "pending"
    repractice_set_ids: list[int] = Field(default_factory=list)
    consolidated: bool = False


class MistakeSetStat(BaseModel):
    exercise_set_id: int
    title: str
    count: int


class MistakeDayStat(BaseModel):
    date: str
    count: int


class MistakeStats(BaseModel):
    total: int
    recent_count: int
    exercise_count: int
    by_set: list[MistakeSetStat]
    by_day: list[MistakeDayStat]


class LearningContextResponse(BaseModel):
    mistake_count: int
    knowledge_points: list[str]
    question_points: list[str]
    summary: str


class PracticeAccuracyItem(BaseModel):
    practice_id: int
    created_at: str | None = None
    correct_count: int
    total: int
    accuracy: float


class KnowledgeDistributionItem(BaseModel):
    knowledge_point: str
    count: int


class LatestDiagnosisSummary(BaseModel):
    grade: str
    weak_points: list[str] = Field(default_factory=list)
    weak_points_raw: str | None = None
    created_at: str | None = None
    summary: str


class LearningReportResponse(BaseModel):
    accuracy_trend: list[PracticeAccuracyItem] = Field(default_factory=list)
    knowledge_distribution: list[KnowledgeDistributionItem] = Field(default_factory=list)
    latest_diagnosis: LatestDiagnosisSummary | None = None
    recent_practice_count: int = 0
    recent_mistake_count: int = 0
    next_step_advice: str
    advice_source: str = "rule"


class ExerciseGenerateRequest(BaseModel):
    grade: str = Field(..., min_length=1, max_length=32, description="年级")
    count: int = Field(default=5, ge=1, le=10, description="题目数量")
    focus_points: list[str] = Field(default_factory=list, description="指定重点知识点")


class RepracticeRequest(BaseModel):
    mistake_ids: list[int] = Field(default_factory=list, description="要再练的错题记录 id")
    count: int = Field(default=5, ge=1, le=10, description="再练题目数量")


class ExerciseQuestionItem(BaseModel):
    id: int
    order_index: int
    question: str
    options: list[str] | None = None
    answer_type: str
    knowledge_point: str
    user_answer: str | None = None
    correct_answer: str | None = None
    analysis: str | None = None
    is_correct: bool | None = None
    has_attempt: bool = False
    attempt_id: int | None = None
    attempted_at: str | None = None


class ExerciseSetItem(BaseModel):
    id: int
    title: str
    grade: str
    source: str
    diagnosis_id: int | None = None
    created_at: str | None = None
    question_count: int
    answered_count: int
    target_knowledge_points: list[str] = Field(default_factory=list)
    target_mistake_ids: list[int] = Field(default_factory=list)


class ExerciseSetDetail(BaseModel):
    id: int
    title: str
    grade: str
    source: str
    diagnosis_id: int | None = None
    created_at: str | None = None
    total: int = 0
    correct_count: int = 0
    submitted: bool = False
    questions: list[ExerciseQuestionItem]
    target_knowledge_points: list[str] = Field(default_factory=list)
    target_mistake_ids: list[int] = Field(default_factory=list)


class SubmitAnswersRequest(BaseModel):
    answers: dict[int, str] = Field(..., description="question_id 到用户答案的映射")


class ExerciseAnswerResult(BaseModel):
    question_id: int
    question: str
    user_answer: str
    correct_answer: str
    is_correct: bool
    analysis: str
    knowledge_point: str


class ExerciseSubmitResponse(BaseModel):
    set_id: int
    correct_count: int
    total: int
    results: list[ExerciseAnswerResult]
