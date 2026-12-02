# RAG Knowledge Assistant

Ask questions about your documents and get answers from them, instead of scrolling through 40 pages looking for one paragraph.

It loads a file, cuts it into chunks, and does keyword plus vector search before handing the best chunks to an LLM. If the answer isn't in the document, it says so.

## What it does

- Reads PDF, CSV and TXT
- Splits text into 1000 character chunks with 200 overlap
- Embeds with `all-MiniLM-L6-v2` and stores the vectors in Chroma
- Searches with BM25 and vector search together, then reranks the hits with a cross encoder
- Answers with `openai/gpt-oss-20b` on Groq, temperature 0
- Ships a FastAPI backend and a Streamlit chat UI

## Setup

Python 3.10 or newer, and a Groq API key.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in the key:

```
GROQ_API_KEY=your_key_here
```

## Running it

Backend:

```
uvicorn backend.app:app --port 8000
```

UI, in a second terminal:

```
streamlit run frontend/app.py
```

Open http://localhost:8501, upload a document from the sidebar, then ask questions. The API is browsable at http://localhost:8000/docs.

The command line version still works:

```
python main.py
```

First run downloads the embedding and reranker models, so it takes a while.

## Files

- `backend/` is the API and the retrieval pipeline
- `frontend/app.py` is the Streamlit UI
- `main.py` is the command line version
- `vercel/` is a serverless version of the API for Vercel
- `chroma_db/` holds the vectors, created on first run
- `.env` holds the API key and is not committed

## Deploying

The main backend needs torch and a writable disk, so it runs on Railway, Render or Fly.io with a volume.

For Vercel, use the separate app in `vercel/`. It swaps torch and Chroma for Cohere and Upstash, so the bundle stays small and nothing is written to disk. Setup is in `vercel/README.md`.

Vercel hosts the API only. Streamlit needs a long-running server, so the UI goes on Streamlit Community Cloud:

1. Deploy the Vercel project with Root Directory set to `vercel` and the env vars from `vercel/README.md`.
2. On share.streamlit.io, create an app from this repo with `frontend/app.py` as the entrypoint.
3. In the app secrets, set `API_URL` to the Vercel URL and `API_TOKEN` to the same token.

Community Cloud reads `frontend/requirements.txt`, so it installs Streamlit and requests only, not torch.

## Known issues

- BM25 uses k=20 but the vector retriever defaults to k=4, so the 50/50 blend leans towards keywords
- Scanned PDFs return nothing, there is no OCR
- No conversation memory, each question is answered on its own
- No tests
