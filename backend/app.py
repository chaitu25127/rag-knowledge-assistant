import json
import math
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from backend.config import API_TOKEN, MAX_UPLOAD_MB, UPLOAD_DIR
from backend.schemas import ChatRequest, ChatResponse, DocumentInfo, Source
from backend.services.generate import generate_answer, stream_answer
from backend.services.rerank import rerank_scored
from backend.state import kb

ALLOWED = {".pdf", ".csv", ".txt"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    kb.open()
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


def confidence(score):
    # cross-encoder output is a logit, squash it into 0..100
    return round(100 / (1 + math.exp(-score)))


def excerpt(text, question):
    text = " ".join(text.split())
    words = {word.lower().strip(".,:;!?()") for word in question.split()}
    words = {word for word in words if len(word) > 3}
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]
    best = text
    if sentences and words:
        best = max(sentences, key=lambda line: sum(w in line.lower() for w in words))
    return best[:240] + ("..." if len(best) > 240 else "")


def to_sources(scored, question):
    sources = []
    for doc, score in scored:
        page = doc.metadata.get("page")
        sources.append(
            Source(
                filename=doc.metadata.get("filename"),
                page=page + 1 if isinstance(page, int) else None,
                snippet=excerpt(doc.page_content, question),
                score=confidence(score),
            )
        )
    return sources


@app.get("/health")
def health():
    return {
        "status": "ok",
        "documents": len(kb.documents()),
        "ready": kb.retriever is not None,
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


@app.post("/chat", response_model=ChatResponse, dependencies=[auth])
def chat(request: ChatRequest):
    top = rerank_scored(kb.search(request.question), request.question, top_n=request.top_k)
    if not top:
        return ChatResponse(answer="Nothing has been indexed yet.", sources=[])
    try:
        answer = generate_answer(request.question, [doc for doc, _ in top])
    except Exception as error:
        raise HTTPException(status_code=502, detail=f"LLM request failed: {error}") from error
    return ChatResponse(answer=answer, sources=to_sources(top, request.question))


@app.post("/chat/stream", dependencies=[auth])
def chat_stream(request: ChatRequest):
    top = rerank_scored(kb.search(request.question), request.question, top_n=request.top_k)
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
