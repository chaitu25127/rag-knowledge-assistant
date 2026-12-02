# RAG Knowledge Assistant

Ask questions about a document and get answers from it, instead of scrolling through 40 pages looking for one paragraph.

It loads a file, cuts it into chunks, and does keyword plus vector search before handing the best chunks to an LLM. If the answer isn't in the file, it says so.

## What it does

- Reads PDF, CSV and TXT
- Splits text into 1000 character chunks with 200 overlap
- Embeds with `all-MiniLM-L6-v2` and stores the vectors in Chroma
- Searches with BM25 and vector search together, then reranks the hits with a cross encoder
- Answers with `openai/gpt-oss-20b` on Groq, temperature 0

## Setup

Python 3.10 or newer, and a Groq API key.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install langchain langchain-classic langchain-community langchain-groq langchain-huggingface langchain-text-splitters chromadb sentence-transformers rank-bm25 python-dotenv pypdf
```

Put the key in `.env`:

```
API_KEY=your_key_here
```

## Running it

```
python main.py
```

It asks for a file path, then you can keep asking questions until you type `exit`. First run downloads the embedding and reranker models, so it takes a while. Later runs start faster.

## Files

- `main.py` is the whole pipeline
- `.env` holds the API key and is not committed
- `chroma_db/` gets created on the first run

## Known issues

- One file per run
- Running it again on the same file adds the chunks a second time
- BM25 uses k=20 but the vector retriever defaults to k=4, so the 50/50 blend leans towards keywords
- `docx` is imported but not handled in `load_document`, and it needs the `docx2txt` package anyway
- No tests
