# Vercel app

A serverless version of the app. It serves the chat page and the API from one function, with no torch and no local disk:

- Embeddings and reranking go to Cohere
- Vectors live in Upstash Vector
- Ingestion runs inside the upload request instead of a background task

That keeps the bundle around 40 MB, well under Vercel's 500 MB limit.

## What you need

1. A Groq API key, same as the local app.
2. A Cohere API key. The free trial covers embed and rerank.
3. An Upstash Vector index.

## Create the index

In the Upstash console, create a Vector index with:

- Type: dense
- Dimensions: 1024
- Distance: cosine

`embed-english-v3.0` returns 1024 numbers, so the index must match.

Copy the REST URL and REST token from the Connect panel.

## Deploy on Vercel

The repo root is the entry point. `main.py` re-exports the FastAPI app from this folder, and the root `requirements.txt` holds the small dependency set, so the deploy works without changing Root Directory.

1. Import the repository.
2. Add these environment variables for Production and Preview:

```
GROQ_API_KEY=...
COHERE_API_KEY=...
UPSTASH_VECTOR_REST_URL=https://...
UPSTASH_VECTOR_REST_TOKEN=...
API_TOKEN=some-long-random-string
MAX_UPLOAD_MB=4
```

3. Redeploy. Vercel uses the root `main.py` and root `requirements.txt`.
4. Open `https://your-project.vercel.app/health`. It should say `{"status":"ok","missing":[]}`.
5. Open `https://your-project.vercel.app/`. That is the chat UI. It is served by the same function as the API.

The page is plain HTML, CSS and JavaScript in `static/`, so there is no second host. The browser uses the same origin for `/documents` and `/chat`, and the API token is injected into the page when it is served.

If you set `API_TOKEN`, that token is visible in the page source. The UI is public either way, so the token only stops random scripts that do not load the page. Leave it unset if you do not want that tradeoff. `/docs` still works for testing the API directly.

If you prefer, you can still set Root Directory to `vercel`. That folder has its own `requirements.txt`, and `main.py` here adjusts its import path so it works either way.

## Run it locally

From the repo root:

```
pip install -r requirements.txt
uvicorn vercel.main:app --port 8000
```

Or from inside this folder:

```
cd vercel
pip install -r requirements.txt
uvicorn main:app --port 8000
```

Put the values in `vercel/.env` first.

## Point the Streamlit UI at it

The Vercel page already serves a chat UI, so Streamlit is optional. If you still want the Streamlit version, set these where the UI runs:

```
API_URL=https://your-project.vercel.app
API_TOKEN=the same token
```

The UI reads `st.secrets` first, then environment variables.

On Streamlit Community Cloud, create the app with `frontend/app.py` as the entrypoint and put the same two values in the app secrets:

```toml
API_URL = "https://your-project.vercel.app"
API_TOKEN = "the same token"
```

Community Cloud uses `frontend/requirements.txt`, so it never installs torch.

## Limits that come with Vercel

- Request bodies are capped at 4.5 MB, so `MAX_UPLOAD_MB` defaults to 4.
- Ingestion is synchronous. A very large PDF may hit the 300 second function limit.
- Upstash is eventually consistent. A new document can take a second to show in `/documents`.
- The free Upstash tier allows 10,000 queries and updates per day.
- Cohere trial keys are rate limited. Uploading many large documents in a row can hit that.
