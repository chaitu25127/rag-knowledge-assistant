import requests

from config import VECTOR_TOKEN, VECTOR_URL
from errors import UpstreamError


def _request(path, payload):
    if not VECTOR_URL or not VECTOR_TOKEN:
        raise UpstreamError("vector store is not configured")

    headers = {"Authorization": f"Bearer {VECTOR_TOKEN}"}
    try:
        response = requests.post(
            f"{VECTOR_URL}{path}", headers=headers, json=payload, timeout=60
        )
    except requests.RequestException as error:
        raise UpstreamError(str(error)) from error

    try:
        body = response.json()
    except ValueError as error:
        raise UpstreamError(f"{response.status_code}: {response.text[:300]}") from error

    if response.status_code >= 400 or "error" in body:
        detail = body.get("error") or response.text[:300]
        raise UpstreamError(f"{response.status_code}: {detail}")

    return body.get("result")


def upsert(records):
    if records:
        _request("/upsert-data", records)


def query(text, top_k=12):
    result = _request(
        "/query-data",
        {
            "data": text,
            "topK": top_k,
            "includeMetadata": True,
            "includeData": True,
        },
    )
    return result or []


def delete(expression):
    result = _request("/delete", {"filter": expression})
    if isinstance(result, dict):
        return int(result.get("deleted") or 0)
    return 0


def all_vectors(page_size=1000, max_pages=20):
    vectors = []
    cursor = "0"
    for _ in range(max_pages):
        result = _request(
            "/range",
            {
                "cursor": cursor,
                "limit": page_size,
                "includeMetadata": True,
                "includeVectors": False,
                "includeData": False,
            },
        ) or {}
        vectors.extend(result.get("vectors", []))
        cursor = result.get("nextCursor") or ""
        if not cursor:
            break
    return vectors


def documents():
    found = {}
    for vector in all_vectors():
        meta = vector.get("metadata") or {}
        doc_id = meta.get("doc_id")
        if not doc_id:
            continue
        entry = found.setdefault(
            doc_id,
            {
                "doc_id": doc_id,
                "filename": meta.get("filename", "?"),
                "chunks": 0,
                "status": "ready",
            },
        )
        entry["chunks"] += 1
    return sorted(found.values(), key=lambda row: row["filename"].lower())
