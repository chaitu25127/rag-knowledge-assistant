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
pip install -r requirements-local.txt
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

- `backend/` is the local API and retrieval pipeline
- `frontend/app.py` is the Streamlit UI
- `main.py` is the command line version and the Vercel entry point
- `vercel/` is the serverless API used by Vercel
- `vercel/static/` is the chat page served by Vercel
- `requirements.txt` is the small dependency set Vercel installs
- `requirements-local.txt` is the full set for running everything locally
- `chroma_db/` holds the vectors, created on first run
- `.env` holds the API key and is not committed

## Deploying

The simplest path is Vercel alone. One project serves the chat page and the API at the same URL, so there is nothing to run on your machine.

1. Import the repo in Vercel and leave Root Directory empty, or set it to the repo root.
2. Add the env vars listed in `vercel/README.md`.
3. Redeploy and open `https://your-project.vercel.app/`.

The repo root is the entry point. `main.py` exposes the FastAPI app from `vercel/main.py`, the root `requirements.txt` holds only the light serverless dependencies, and `vercel/static/` holds the page. The app uses Cohere for embeddings and reranking, Upstash for vectors, and Groq for answers.

The Streamlit UI still works if you prefer it. It needs a long-running server, so it goes on Streamlit Community Cloud:

1. On share.streamlit.io, create an app from this repo with `frontend/app.py` as the entrypoint.
2. In the app secrets, set `API_URL` to the Vercel URL and `API_TOKEN` to the same token.

Community Cloud reads `frontend/requirements.txt`, so it installs Streamlit and requests only, not torch.

## Known issues

- BM25 uses k=20 but the vector retriever defaults to k=4, so the 50/50 blend leans towards keywords
- Scanned PDFs return nothing, there is no OCR
- No conversation memory, each question is answered on its own
- No tests
