import threading

from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document

from backend.config import CHROMA_DIR, UPLOAD_DIR
from backend.services.chunking import chunk_documents
from backend.services.embeddings import get_embeddings
from backend.services.loaders import load_document
from backend.services.retrieval import RetrieverBundle


class KnowledgeBase:
    def __init__(self):
        self.vector_store = None
        self.retriever = None
        self.bundle = None
        self.pending = {}
        self.lock = threading.Lock()

    def open(self):
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        self.vector_store = Chroma(
            persist_directory=CHROMA_DIR,
            embedding_function=get_embeddings(),
        )
        self._rebuild()

    def _rebuild(self):
        data = self.vector_store.get(include=["documents", "metadatas"])
        docs = [
            Document(page_content=text, metadata=meta or {})
            for text, meta in zip(data["documents"], data["metadatas"])
        ]
        if docs:
            self.bundle = RetrieverBundle(self.vector_store, docs)
            self.retriever = self.bundle.hybrid
        else:
            self.bundle = None
            self.retriever = None

    def documents(self):
        data = self.vector_store.get(include=["metadatas"])
        found = {}
        for meta in data["metadatas"]:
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

        rows = list(found.values()) + list(self.pending.values())
        return sorted(rows, key=lambda row: (row["status"], row["filename"].lower()))

    def mark_pending(self, doc_id, filename):
        self.pending[doc_id] = {
            "doc_id": doc_id,
            "filename": filename,
            "chunks": 0,
            "status": "processing",
        }

    def add(self, doc_id, filename, path):
        try:
            with self.lock:
                # re-uploading a file replaces it instead of stacking duplicates
                existing = self.vector_store.get(
                    where={"filename": filename}, include=["metadatas"]
                )
                old_ids = {
                    meta.get("doc_id")
                    for meta in existing["metadatas"]
                    if meta.get("doc_id")
                }
                self.vector_store.delete(where={"filename": filename})
                for old in old_ids:
                    if old != doc_id:
                        self._delete_files(old)

                chunks = chunk_documents(load_document(path))
                for index, chunk in enumerate(chunks):
                    chunk.metadata.update(
                        {"doc_id": doc_id, "filename": filename, "chunk": index}
                    )
                self.vector_store.add_documents(chunks)
                self._rebuild()
            self.pending.pop(doc_id, None)
            return len(chunks)
        except Exception:
            if doc_id in self.pending:
                self.pending[doc_id]["status"] = "failed"
            self._delete_files(doc_id)
            raise

    def remove(self, doc_id):
        with self.lock:
            self.vector_store.delete(where={"doc_id": doc_id})
            self._rebuild()
        self._delete_files(doc_id)
        self.pending.pop(doc_id, None)

    def _delete_files(self, doc_id):
        for path in UPLOAD_DIR.glob(f"{doc_id}.*"):
            path.unlink(missing_ok=True)

    def search(self, query):
        if not self.retriever:
            return []
        return self.retriever.invoke(query)

    def retrieve(self, query, top_k=5, mode="hybrid_rerank"):
        """Return (document, score) pairs using the chosen retrieval mode."""
        if not self.bundle:
            return []
        return self.bundle.search(query, mode=mode, top_k=top_k)


kb = KnowledgeBase()
