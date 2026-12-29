# RAG Knowledge Assistant

An agentic RAG chatbot for asking questions about your documents and the wider web. It runs locally with a FastAPI backend and a Streamlit chat UI.

Instead of always running retrieval first, a LangGraph agent picks the right tool for each question: document search, web search, Wikipedia, stock prices or a calculator. Documents are searched with a hybrid retriever (BM25 + Chroma vectors) and reranked with a cross encoder. Conversations are saved in SQLite, and every run is traced in LangSmith and Langfuse.

## What it does

- Reads PDF, CSV and TXT files and splits them into sentence-aware chunks (`CHUNK_SIZE=250`, overlap 50)
- Embeds with `all-MiniLM-L6-v2` into Chroma
- Combines cleaned-token BM25 and vector search, then reranks candidates with a cross encoder blended with keyword ranks
- Uses a LangGraph agent with five direct tools:
  - `search_documents` for the uploaded documents (hybrid + rerank)
  - `web_search` via Tavily for current information
  - `wikipedia_search` for encyclopedia lookups
  - `stock_price` via yfinance for ticker quotes
  - `calculator` for safe arithmetic
- Answers with Groq `openai/gpt-oss-120b`, temperature 0
- Persists conversation history in SQLite (`data/memory.sqlite`) with a session list, history and delete API
- Traces every run in LangSmith and Langfuse
- Streamlit UI with tool badges, latency badge, source cards, persistent session picker and New chat
- Fault-tolerant tools: argument validation, retries, timeouts and friendly error messages

## Setup

Python 3.12 is recommended. Install the local dependencies:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-local.txt
```

Copy `.env.example` to `.env` and fill in the keys:

```env
GROQ_API_KEY=your_groq_key
# optional extra keys from other Groq accounts for quota rotation
GROQ_API_KEY_2=
GROQ_API_KEY_3=
TAVILY_API_KEY=your_tavily_key
LANGSMITH_API_KEY=your_langsmith_key
LANGSMITH_PROJECT=rag-knowledge-assistant
LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com
LANGFUSE_PUBLIC_KEY=your_langfuse_public_key
LANGFUSE_SECRET_KEY=your_langfuse_secret_key
LANGFUSE_HOST=https://cloud.langfuse.com
```

`LANGSMITH_ENDPOINT` depends on your LangSmith region; use `https://aws.api.smith.langchain.com` or `https://eu.api.smith.langchain.com` if your key is regional.

For the free-tier Ragas evaluation, install a local judge model with Ollama:

```powershell
ollama pull qwen2.5:3b
```

## Running it

Backend:

```powershell
uvicorn backend.app:app --port 8000
```

UI, in a second terminal:

```powershell
streamlit run frontend/app.py
```

Open http://localhost:8501, upload a document from the sidebar, then ask questions. The API is browsable at http://localhost:8000/docs.

The command line version still works:

```powershell
python main.py
```

First run downloads the embedding and reranker models, so it takes a while.

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | status, document count and tracing configuration |
| POST | `/agent/chat` | ask the LangGraph agent; returns answer, sources, tools used, session id and latency |
| GET | `/sessions` | list saved conversations |
| GET | `/sessions/{session_id}/messages` | saved turns for a conversation |
| DELETE | `/sessions/{session_id}` | delete a conversation and its checkpoints |
| POST | `/chat` | legacy non-agent retrieval answer |
| POST | `/chat/stream` | legacy streamed answer |
| POST | `/documents` | upload and index a document |
| GET | `/documents` | list indexed documents |
| DELETE | `/documents/{doc_id}` | remove a document |

## Evaluation

The evaluation uses the Northwind handbook and a 37-question labeled gold set in `eval/gold_set.json`.

Retrieval benchmark (vector-only, BM25-only, hybrid, hybrid + rerank; 4 Ragas metrics judged by a local Ollama model by default):

```powershell
python -u -m eval.benchmark_retrieval
```

The script saves results after each config, so an interrupted run can continue with `python -u -m eval.benchmark_retrieval --resume`.

To use Groq as the Ragas judge instead (needs a higher Groq quota):

```powershell
$env:RAGAS_JUDGE_BACKEND = "groq"
python -u -m eval.benchmark_retrieval
```

Latency benchmark (37 document questions through the full agent; routes tool calls with `gpt-oss-20b`, writes final answers with `gpt-oss-120b` on free Groq quotas, paced to respect 8k tokens/minute):

```powershell
python -u -m eval.benchmark_latency
```

## Results

Both benchmark reports are committed under `reports/` and were produced with the commands above.

### Latency (37 document-QA agent runs)

- End-to-end p50: **1046.33 ms** (target <= 1100 ms)
- Mean: 1146.95 ms, p95: 1791.66 ms, min: 757.4 ms, max: 3359.5 ms
- All 37 runs selected `search_documents` and completed retrieval + rerank + final answer through the full LangGraph agent
- Router model: `openai/gpt-oss-20b`; answer model: `openai/gpt-oss-120b` (the app default stays `gpt-oss-120b` for both)
- 37/37 runs verified in LangSmith; 37 Langfuse trace ids recorded
- Runs were paced 9 seconds apart to stay under the free-tier 8k tokens/minute limit; the pacing wait is outside the measured per-run latency
- Full table: `reports/latency_benchmark.md`

### Retrieval (37 labeled questions, 4 configurations)

| Config | Ragas context precision | Ragas context recall | Faithfulness | Answer relevancy | Labeled rank precision | Recall@5 |
|---|---|---|---|---|---|---|
| vector | 0.8806 | 0.9358 | 0.9189 | 0.3962 | 0.8829 | 1.0 |
| bm25 | 0.9482 | 0.9363 | 0.9189 | 0.4090 | 0.9820 | 1.0 |
| hybrid | 0.9459 | 0.9358 | 0.9054 | 0.4028 | 0.9797 | 1.0 |
| hybrid_rerank | 0.9775 | 0.9595 | 0.8649 | 0.4174 | 1.0000 | 1.0 |

- Vector-only baseline to hybrid + rerank: Ragas context precision **0.8806 -> 0.9775**, Ragas context recall **0.9358 -> 0.9595**, labeled rank precision **0.8829 -> 1.0000**, labeled recall@5 stays **1.0000**
- The free-tier run used local Ollama `qwen2.5:3b` as both the Ragas judge and answer LLM; the production chat model remains `openai/gpt-oss-120b`
- In `hybrid_rerank` the labeled gold chunk is ranked first for all 37 questions. The remaining Ragas gap comes from the small local judge's verdicts (for example marking extra chunks relevant or scoring a short answer like "No." as low relevance), not from retrieval misses; per-question scores are in `reports/retrieval_benchmark.json`
- LangSmith run id: `01a2c2b0-7ef3-7472-90ba-d5e2e6693c46`; Langfuse trace id: `086e859f5447384038a84fca6611f77a`
- Full table: `reports/retrieval_benchmark.md`

## Observability

- LangSmith project: `rag-knowledge-assistant` (set `LANGSMITH_ENDPOINT` to your regional endpoint)
- Langfuse: traces and latency scores per benchmark run
- `GET /health` returns whether both tracing backends are configured

## Files

- `backend/` local API, retrieval pipeline, agent, tools, memory and observability
- `frontend/app.py` Streamlit UI
- `eval/` gold set and benchmark scripts
- `reports/` benchmark result files
- `main.py` command line version and Vercel entry point
- `vercel/` serverless API used by Vercel (unchanged)
- `requirements.txt` small dependency set Vercel installs
- `requirements-local.txt` full local dependency set
- `chroma_db/` vector index, created on first run
- `data/memory.sqlite` saved conversations
- `.env` API keys (not committed)

## Deploying to Vercel

The `vercel/` app and root `main.py` entry point are kept working as before:

1. Import the repo in Vercel and leave Root Directory empty or set it to the repo root.
2. Add the env vars listed in `vercel/README.md`.
3. Redeploy and open `https://your-project.vercel.app/`.

The Streamlit UI can still be hosted on Streamlit Community Cloud with `frontend/app.py` as the entrypoint, setting `API_URL` and `API_TOKEN` in app secrets.

## Known issues

- Scanned PDFs return nothing (no OCR)
- Free Groq tiers are limited to ~100 requests/day and 8k tokens/minute per account; add extra keys or upgrade for heavy use
- The local Ollama Ragas judge is slower and noisier than a hosted API judge
- With the 4-chunk evaluation handbook and `top_k=5`, every retrieval mode returns all chunks, so labeled recall@5 is 1.0 even for the baseline; precision/ranking differences come from context ordering and the judge's relevance verdicts
- No automated test suite yet
