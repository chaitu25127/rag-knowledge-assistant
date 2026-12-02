# Vercel backend

A serverless version of the API. It keeps the same routes as `backend/`, but it has no torch and no local disk:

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

1. Import the repository.
2. In the project, open Settings, General, Root Directory, and set it to `vercel`. Save.
3. Add these environment variables for Production and Preview:

```
GROQ_API_KEY=...
COHERE_API_KEY=...
UPSTASH_VECTOR_REST_URL=https://...
UPSTASH_VECTOR_REST_TOKEN=...
API_TOKEN=some-long-random-string
MAX_UPLOAD_MB=4
```

4. Redeploy. Vercel detects `main.py` and `requirements.txt` inside `vercel/`.
5. Open `https://your-project.vercel.app/health`. It should say `{"status":"ok","missing":[]}`.
6. Open `/docs` to try upload and chat from the FastAPI page.

## Point the Streamlit UI at it

Locally, set these where the UI runs:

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

## Run it locally

```
cd vercel
pip install -r requirements.txt
uvicorn main:app --port 8000
```

Put the values in `vercel/.env` first.
