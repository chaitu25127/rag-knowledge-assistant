import hashlib
import json
import os
import re
import sys
import uuid
from pathlib import Path

# Works whether this file is imported as vercel.main or as a top-level module.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import Depends, FastAPI, File, Header, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse

import ai
import config
import store
from documents import load_pages, split_text
from errors import UpstreamError
from schemas import ChatRequest, ChatResponse, DocumentInfo, Source

ALLOWED = {".pdf", ".csv", ".txt"}
STATIC = Path(__file__).with_name("static")

app = FastAPI(title="RAG Knowledge Assistant")


def check_token(authorization: str | None = Header(default=None)):
    if not config.API_TOKEN:
        return
    if authorization != f"Bearer {config.API_TOKEN}":
        raise HTTPException(status_code=401, detail="invalid or missing token")


auth = Depends(check_token)


def require_config():
    missing = config.missing()
    if missing:
        raise HTTPException(
            status_code=500, detail=f"missing env: {', '.join(missing)}"
        )


def excerpt(text, question):
    text = " ".join(text.split())
    words = {word.lower().strip(".,:;!?()") for word in question.split()}
    words = {word for word in words if len(word) > 3}
    sentences = [
        part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()
    ]
    best = text
    if sentences and words:
        best = max(
            sentences,
            key=lambda line: sum(word in line.lower() for word in words),
        )
    return best[:240] + ("..." if len(best) > 240 else "")


def to_sources(ranked, question):
    sources = []
    for doc, score in ranked:
        meta = doc.get("metadata") or {}
        page = meta.get("page")
        sources.append(
            Source(
                filename=meta.get("filename"),
                page=page if isinstance(page, int) else None,
                snippet=excerpt(doc.get("text", ""), question),
                score=round(score * 100) if isinstance(score, (int, float)) else None,
            )
        )
    return sources


def retrieve(question, top_k):
    vector = ai.embed([question], "search_query")[0]
    hits = store.query(vector, top_k=12)

    docs = []
    for hit in hits:
        text = hit.get("data") or ""
        if not text:
            continue
        docs.append(
            {
                "text": text,
                "metadata": hit.get("metadata") or {},
                "score": float(hit.get("score") or 0),
            }
        )

    if not docs:
        return []

    ranked = ai.rerank(question, docs, top_k)
    if not ranked:
        ranked = [(doc, doc["score"]) for doc in docs[:top_k]]
    return ranked


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def root():
    page = (STATIC / "index.html").read_text(encoding="utf-8")
    page = page.replace('"__API_TOKEN__"', json.dumps(config.API_TOKEN))
    return HTMLResponse(page, headers={"Cache-Control": "no-store"})


@app.get("/api", include_in_schema=False)
def api_info():
    return {
        "service": "RAG Knowledge Assistant",
        "backend": "vercel",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/static/styles.css", include_in_schema=False)
def styles():
    return FileResponse(STATIC / "styles.css", media_type="text/css")


@app.get("/static/app.js", include_in_schema=False)
def script():
    return FileResponse(STATIC / "app.js", media_type="application/javascript")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


@app.get("/health")
def health():
    missing = config.missing()
    return {
        "status": "ok" if not missing else "unconfigured",
        "missing": missing,
        "backend": "vercel",
    }


@app.get("/documents", response_model=list[DocumentInfo], dependencies=[auth])
def list_documents():
    require_config()
    try:
        return store.documents()
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error


@app.post("/documents", status_code=201, dependencies=[auth])
def upload(file: UploadFile = File(...)):
    require_config()

    filename = file.filename or "document"
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(status_code=400, detail=f"unsupported file type: {suffix}")

    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(
            status_code=413, detail=f"file larger than {config.MAX_UPLOAD_MB} MB"
        )

    pieces = []
    for text, page in load_pages(filename, data):
        for chunk in split_text(text):
            pieces.append((chunk, page))
    if not pieces:
        raise HTTPException(status_code=400, detail="no readable text in this file")

    doc_id = uuid.uuid4().hex[:12]
    name_key = hashlib.sha256(filename.casefold().encode("utf-8")).hexdigest()[:16]

    try:
        vectors = ai.embed([chunk for chunk, _ in pieces], "search_document")
        records = []
        for index, ((chunk, page), vector) in enumerate(zip(pieces, vectors)):
            meta = {
                "doc_id": doc_id,
                "filename": filename,
                "name_key": name_key,
                "chunk": index,
            }
            if page:
                meta["page"] = page
            records.append(
                {
                    "id": f"{doc_id}-{index}",
                    "vector": vector,
                    "metadata": meta,
                    "data": chunk,
                }
            )

        for start in range(0, len(records), 100):
            store.upsert(records[start : start + 100])
    except UpstreamError as error:
        try:
            store.delete(f"doc_id = '{doc_id}'")
        except UpstreamError:
            pass
        raise HTTPException(status_code=502, detail=f"indexing failed: {error}") from error

    # Drop older copies of the same filename. Not fatal if it fails.
    try:
        store.delete(f"name_key = '{name_key}' AND doc_id != '{doc_id}'")
    except UpstreamError:
        pass

    return {
        "doc_id": doc_id,
        "filename": filename,
        "chunks": len(records),
        "status": "ready",
    }


@app.delete("/documents/{doc_id}", dependencies=[auth])
def delete_document(doc_id: str):
    require_config()
    try:
        chunks = store.delete(f"doc_id = '{doc_id}'")
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error
    return {"deleted": doc_id, "chunks": chunks}


@app.post("/chat", response_model=ChatResponse, dependencies=[auth])
def chat(request: ChatRequest):
    require_config()
    try:
        ranked = retrieve(request.question, request.top_k)
        if not ranked:
            return ChatResponse(answer="Nothing has been indexed yet.", sources=[])
        text = ai.answer(request.question, [doc["text"] for doc, _ in ranked])
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return ChatResponse(answer=text, sources=to_sources(ranked, request.question))


@app.post("/chat/stream", dependencies=[auth])
def chat_stream(request: ChatRequest):
    require_config()
    try:
        ranked = retrieve(request.question, request.top_k)
    except UpstreamError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    sources = [source.model_dump() for source in to_sources(ranked, request.question)]

    def events():
        yield json.dumps({"type": "sources", "sources": sources}) + "\n"
        if ranked:
            try:
                for token in ai.stream(
                    request.question, [doc["text"] for doc, _ in ranked]
                ):
                    yield json.dumps({"type": "token", "token": token}) + "\n"
            except UpstreamError as error:
                message = f"\n\nGeneration failed: {error}"
                yield json.dumps({"type": "token", "token": message}) + "\n"
        else:
            yield json.dumps(
                {"type": "token", "token": "Nothing has been indexed yet."}
            ) + "\n"
        yield json.dumps({"type": "done"}) + "\n"

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
