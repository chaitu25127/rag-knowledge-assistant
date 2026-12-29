from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=10)


class Source(BaseModel):
    filename: str | None = None
    page: int | None = None
    snippet: str
    score: int | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]


class DocumentInfo(BaseModel):
    doc_id: str
    filename: str
    chunks: int
    status: str


class AgentChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=64)


class AgentChatResponse(BaseModel):
    answer: str
    session_id: str
    sources: list[Source] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    latency_ms: float


class SessionInfo(BaseModel):
    session_id: str
    title: str
    created_at: str
    updated_at: str


class SessionMessage(BaseModel):
    role: str
    content: str
    tools_used: list[str] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)


class SessionDetail(BaseModel):
    session_id: str
    title: str
    messages: list[SessionMessage] = Field(default_factory=list)
