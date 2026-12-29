# RAG Knowledge Assistant

An AI assistant that answers questions from your own documents — and from the web when needed. Built with a LangGraph agent, Groq LLMs, hybrid search and full tracing.

## Key Features

- **Smart agent**: picks the right tool for every question instead of always searching documents.
- **Five tools**: document search, web search (Tavily), Wikipedia, stock prices (yfinance) and calculator.
- **Better document search**: combines keyword search (BM25) with semantic vector search (Chroma), then reranks the best results with a cross encoder.
- **Document support**: upload PDF, CSV and TXT files.
- **Saved conversations**: chat history persists across restarts using SQLite.
- **Visible reasoning**: the UI shows which tools were used, how long the answer took and the source passages.
- **Observability**: every run is traced in LangSmith and Langfuse.
- **Reliable tools**: invalid input, slow calls and errors are handled gracefully.

## Tech Stack

| Area | Tools |
|---|---|
| Backend | Python, FastAPI |
| Frontend | Streamlit (dark chat UI) |
| Agent | LangGraph, Groq `openai/gpt-oss-120b` |
| Retrieval | Chroma, BM25, cross-encoder reranker, MiniLM embeddings |
| Memory | SQLite |
| Evaluation | Ragas, 37-question gold set, local Ollama judge |
| Tracing | LangSmith, Langfuse |

## Results at a Glance

**Speed — 37 document questions through the full agent**

- **p50 latency: 1046 ms** (target: under 1100 ms)
- Mean: 1147 ms, p95: 1792 ms
- All 37 runs chose document search and were verified in LangSmith and Langfuse
- Report: `reports/latency_benchmark.md`

**Search quality — 37 labeled questions, 4 retrieval setups**

| Setup | Labeled precision | Recall@5 | Ragas context precision | Ragas context recall |
|---|---|---|---|---|
| Vector only (baseline) | 0.8829 | 1.0 | 0.8806 | 0.9358 |
| BM25 only | 0.9820 | 1.0 | 0.9482 | 0.9363 |
| Hybrid | 0.9797 | 1.0 | 0.9459 | 0.9358 |
| **Hybrid + rerank (final)** | **1.0000** | **1.0** | **0.9775** | **0.9595** |

- Final setup ranks the correct source passage first for **all 37 questions**.
- Ragas also scores faithfulness and answer relevancy; full results are in `reports/retrieval_benchmark.md`.
- **Honest note**: Ragas was judged locally with `qwen2.5:3b` because free Groq limits could not cover ~1,200 judge calls. The small judge adds some noise, so Ragas precision is 0.9775 rather than 1.0. Production answers still use Groq `openai/gpt-oss-120b`.

## How It Works

1. Upload a document — it is split into small chunks, embedded and stored in Chroma.
2. Ask a question in the chat UI.
3. The LangGraph agent decides which tool to use.
4. For document questions, hybrid search finds candidates and the cross encoder reranks them.
5. The best passages are passed to Groq `gpt-oss-120b` to write a short answer with sources.
6. The conversation is saved in SQLite and the run is traced in LangSmith and Langfuse.

## Quick Start

Requires Python 3.12 and API keys for Groq, Tavily, LangSmith and Langfuse.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-local.txt
```

Copy `.env.example` to `.env` and fill in the keys. At minimum:

```env
GROQ_API_KEY=your_groq_key
TAVILY_API_KEY=your_tavily_key
```

Optional: add `GROQ_API_KEY_2`, `GROQ_API_KEY_3` for quota rotation, and LangSmith/Langfuse keys for tracing.

Start the backend:

```powershell
uvicorn backend.app:app --port 8000
```

Start the UI in a second terminal:

```powershell
streamlit run frontend/app.py
```

Open http://localhost:8501, upload a document from the sidebar and ask a question.

## Main API Endpoints

| Method | Path | What it does |
|---|---|---|
| POST | `/agent/chat` | Ask the agent; returns answer, sources, tools used and latency |
| GET | `/sessions` | List saved conversations |
| GET | `/sessions/{id}/messages` | Show a conversation's messages |
| DELETE | `/sessions/{id}` | Delete a conversation |
| POST | `/documents` | Upload and index a document |
| GET | `/documents` | List indexed documents |
| DELETE | `/documents/{id}` | Remove a document |
| GET | `/health` | Service status and tracing setup |

## Project Structure

```
backend/    API, agent, tools, retrieval, memory, tracing
frontend/   Streamlit chat interface
eval/       Gold question set and benchmark scripts
reports/    Final latency and retrieval reports
vercel/     Original serverless deployment (untouched)
main.py     Command line entry point
```

## Reproduce the Benchmarks

Download the local judge model once:

```powershell
ollama pull qwen2.5:3b
```

Run both benchmarks:

```powershell
python -u -m eval.benchmark_retrieval
python -u -m eval.benchmark_latency
```

The retrieval run takes ~90 minutes on a 4 GB GPU; add `--resume` to continue after an interruption. The latency benchmark uses `gpt-oss-20b` for tool routing and `gpt-oss-120b` for final answers to fit free Groq quotas.

The original Vercel app is unchanged; deployment notes are in `vercel/README.md`.

## Known Limitations

- Scanned PDFs are not supported (no OCR).
- Free Groq keys allow only ~100 requests/day and 8,000 tokens/minute per account.
- The local evaluation judge is slower and noisier than a paid hosted judge.
- The evaluation handbook is small (4 chunks), so recall@5 is 1.0 for every setup; the improvement shows up in ranking precision.
- No automated test suite yet.
