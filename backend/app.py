import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from backend import memory
from backend.agent.graph import (
    delete_agent_session,
    get_agent_graph,
    get_session_messages,
    run_agent,
)
from backend.config import API_TOKEN, MAX_UPLOAD_MB, UPLOAD_DIR
from backend.observability import tracing_status
from backend.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    ChatRequest,
    ChatResponse,
    DocumentInfo,
    SessionDetail,
    SessionInfo,
    SessionMessage,
    Source,
)
from backend.services.generate import generate_answer, stream_answer
from backend.services.sources import scored_to_sources
from backend.state import kb

ALLOWED = {".pdf", ".csv", ".txt"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    kb.open()
    get_agent_graph()
    # load the reranker and embedding models before the first question arrives
    if kb.bundle:
        try:
            kb.retrieve("warmup", top_k=1)
        except Exception:
            pass
    yield


app = FastAPI(title="RAG Knowledge Assistant", lifespan=lifespan)


def check_token(authorization: str | None = Header(default=None)):
    if not API_TOKEN:
        return
    if authorization != f"Bearer {API_TOKEN}":
        raise HTTPException(status_code=401, detail="invalid or missing token")


auth = Depends(check_token)


def save_upload(file: UploadFile, dest: Path):
    limit = MAX_UPLOAD_MB * 1024 * 1024
    size = 0
    with dest.open("wb") as handle:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                handle.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413, detail=f"file larger than {MAX_UPLOAD_MB} MB"
                )
            handle.write(chunk)


def to_sources(scored, question):
    return [Source(**item) for item in scored_to_sources(scored, question)]


@app.get("/health")
def health():
    return {
        "status": "ok",
        "documents": len(kb.documents()),
        "ready": kb.retriever is not None,
        "tracing": tracing_status(),
    }


@app.get("/documents", response_model=list[DocumentInfo], dependencies=[auth])
def list_documents():
    return kb.documents()


@app.post("/documents", status_code=202, dependencies=[auth])
def upload(tasks: BackgroundTasks, file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(status_code=400, detail=f"unsupported file type: {suffix}")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    doc_id = uuid.uuid4().hex[:8]
    dest = UPLOAD_DIR / f"{doc_id}{suffix}"
    save_upload(file, dest)

    kb.mark_pending(doc_id, file.filename)
    tasks.add_task(kb.add, doc_id, file.filename, dest)
    return {"doc_id": doc_id, "filename": file.filename, "status": "processing"}


@app.delete("/documents/{doc_id}", dependencies=[auth])
def delete_document(doc_id: str):
    kb.remove(doc_id)
    return {"deleted": doc_id}


@app.post("/agent/chat", response_model=AgentChatResponse, dependencies=[auth])
def agent_chat(request: AgentChatRequest):
    try:
        result = run_agent(request.question, session_id=request.session_id)
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"Agent request failed: {error}") from error
    return AgentChatResponse(**result)


@app.get("/sessions", response_model=list[SessionInfo], dependencies=[auth])
def list_sessions():
    return memory.list_sessions()


@app.get("/sessions/{session_id}/messages", response_model=SessionDetail, dependencies=[auth])
def session_messages(session_id: str):
    sessions = {row["session_id"]: row for row in memory.list_sessions()}
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="session not found")
    turns = [SessionMessage(**turn) for turn in get_session_messages(session_id)]
    return SessionDetail(
        session_id=session_id,
        title=sessions[session_id]["title"],
        messages=turns,
    )


@app.delete("/sessions/{session_id}", dependencies=[auth])
def delete_session(session_id: str):
    delete_agent_session(session_id)
    return {"deleted": session_id}


@app.post("/chat", response_model=ChatResponse, dependencies=[auth])
def chat(request: ChatRequest):
    top = kb.retrieve(request.question, top_k=request.top_k)
    if not top:
        return ChatResponse(answer="Nothing has been indexed yet.", sources=[])
    try:
        answer = generate_answer(request.question, [doc for doc, _ in top])
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"LLM request failed: {error}") from error
    return ChatResponse(answer=answer, sources=to_sources(top, request.question))


@app.post("/chat/stream", dependencies=[auth])
def chat_stream(request: ChatRequest):
    top = kb.retrieve(request.question, top_k=request.top_k)
    sources = [source.model_dump() for source in to_sources(top, request.question)]

    def events():
        yield json.dumps({"type": "sources", "sources": sources}) + "\n"
        if top:
            for token in stream_answer(request.question, [doc for doc, _ in top]):
                yield json.dumps({"type": "token", "token": token}) + "\n"
        else:
            yield json.dumps({"type": "token", "token": "Nothing has been indexed yet."}) + "\n"
        yield json.dumps({"type": "done"}) + "\n"

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
