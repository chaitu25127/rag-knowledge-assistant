# RAG Knowledge Assistant

A local retrieval-augmented generation (RAG) assistant. Point it at a document, ask questions in plain English, and get grounded answers with hybrid search and cross-encoder reranking.

## Features

- **Multi-format ingestion** — PDF, CSV, and TXT documents
- **Semantic chunking** — recursive splitting at 1,000 characters with 200-character overlap
- **Local embeddings** — `all-MiniLM-L6-v2` via Hugging Face, no API calls for vectorization
- **Persistent vector store** — ChromaDB saved to `./chroma_db`
- **Hybrid retrieval** — BM25 keyword search fused with dense vector search (50/50)
- **Cross-encoder reranking** — `ms-marco-MiniLM-L-6-v2` narrows results to the top 5
- **Grounded answers** — Groq-hosted `openai/gpt-oss-20b` at temperature 0; replies "I don't know" when the context lacks the answer

## Tech Stack

| Layer | Tool |
| --- | --- |
| Orchestration | LangChain (`langchain`, `langchain-classic`) |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` |
| Vector store | ChromaDB |
| Keyword search | BM25 (`rank-bm25`) |
| Reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| LLM | Groq — `openai/gpt-oss-20b` |
| Runtime | Python 3.12 |

## How It Works

1. **Load** — the file is parsed with `PyPDFLoader`, `CSVLoader`, or `TextLoader`.
2. **Chunk** — text is split into overlapping passages so context survives boundaries.
3. **Embed** — each chunk is converted into a 384-dimension vector locally.
4. **Index** — vectors are written to Chroma in `./chroma_db`.
5. **Retrieve** — BM25 (`k=20`) and vector search results are merged by `EnsembleRetriever`.
6. **Rerank** — the cross-encoder scores every `(query, chunk)` pair and keeps the best 5.
7. **Generate** — the top chunks become context for the LLM, which answers strictly from that context.

## Project Structure

```
RAG Knowledge Assistant/
├── main.py          # loader, chunker, indexer, retriever, reranker, LLM chain
├── .env             # API key (git-ignored)
├── .gitignore
├── README.md
└── chroma_db/       # created automatically on first run
```

## Prerequisites

- Python 3.10+
- A [Groq API key](https://console.groq.com/keys)

## Installation

```powershell
python -m venv .venv
.venv\Scripts\activate

pip install langchain langchain-classic langchain-community langchain-groq `
  langchain-huggingface langchain-text-splitters chromadb sentence-transformers `
  rank-bm25 python-dotenv pypdf
```

The embedding and reranker models are downloaded from Hugging Face on first run, so the initial startup takes longer.

## Configuration

Create a `.env` file in the project root:

```env
API_KEY=your_groq_api_key_here
```

The script exits with an error if the key is missing.

## Usage

```powershell
python main.py
```

```
Enter the file path: C:\docs\handbook.pdf

Ask a question (type exit to quit): What is the leave policy?
```

Type `exit` to quit. Supported extensions: `.pdf`, `.csv`, `.txt`.

## Known Limitations

- Only one document is ingested per session.
- Re-running on the same file re-indexes it, so chunks accumulate in the `chroma_db` collection.
- The vector retriever uses its default `k=4` while BM25 uses `k=20`, which skews the 50/50 blend toward keyword search.
- `.docx` loading is imported but not wired up; it also requires the `docx2txt` package.
- No test suite or evaluation harness yet.

## License

Not specified yet.
