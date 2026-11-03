# Deployment notes

Target: frontend on **Vercel or Netlify**, API on **Render or Railway**, database on **Neon or Supabase** (managed
PostgreSQL with pgvector). Nothing here has been deployed yet; these are the steps.

## 1. Database (Neon or Supabase)

1. Create a project in an Indian or nearby region (Supabase: Mumbai `ap-south-1`; Neon: Singapore).
2. Both support `vector`, `pg_trgm`, `pgcrypto` and `citext`; the migration runs `CREATE EXTENSION IF NOT EXISTS`
   for each. On Supabase, extensions may need enabling once in *Database → Extensions* if the role lacks rights.
3. Check the database ctype is UTF-8 aware (`SELECT datctype FROM pg_database WHERE datname = current_database();`
   should be `C.UTF-8` or `en_US.UTF-8`, not `C`); otherwise Assamese trigram search returns nothing (DECISIONS D-19).
4. Use the **direct** (non-pooled) connection string for migrations, and the pooled one for the API if available.
   SQLAlchemy URL form: `postgresql+psycopg://USER:PASSWORD@HOST:5432/DB?sslmode=require`.
5. From your machine: `DATABASE_URL=... alembic upgrade head`, then `python -m scripts.seed` and
   `python -m scripts.seed_demo_cohort`.

## 2. API (Render or Railway)

* Build: `pip install -r backend/requirements.txt` (root directory `backend`). Start:
  `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
* Environment: `DATABASE_URL`, `JWT_SECRET` (long random), `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL_FAST`,
  `LLM_MODEL_SMART`, `EMBEDDINGS_BACKEND=e5`, `CORS_ORIGINS=https://<your-frontend-domain>`, optional `REDIS_URL`,
  `XLIT_URL`. Secrets go in the platform's secret store, never in the repo.
* Memory: the e5 model needs about 1.5 GB RAM, so choose an instance with at least 2 GB. Install CPU-only torch
  (`pip install torch --index-url https://download.pytorch.org/whl/cpu`) before the requirements to keep the image small.
  The model downloads on first start (about 1.1 GB); mount a persistent disk at `~/.cache/huggingface` or bake it into the image.
* Health check path: `/api/v1/health`.
* One worker is fine for the demo (in-process rate limit). With several workers set `REDIS_URL`.

## 3. IndicXlit (optional)

Deploy `services/xlit` (Dockerfile) as a second private service on Render/Railway (about 1 GB RAM), and set
`XLIT_URL` on the API. Without it, transliteration uses the curated dictionary, then the LLM, then built-in rules.

## 4. Frontend (Vercel or Netlify)

* Root `frontend`, build `npm run build`, output `dist`.
* Environment: `VITE_API_URL=https://<api-domain>/api/v1`.
* SPA fallback: Netlify `_redirects` with `/* /index.html 200`; Vercel `vercel.json` with
  `{"rewrites": [{"source": "/(.*)", "destination": "/index.html"}]}`.

## 5. After deploying

Run the browser check against the deployed site: `E2E_BASE=https://<frontend> python -m tests.e2e_browser`.

## 6. Offline fallback (no deployment, no internet)

Everything runs on one laptop:

```bash
cd backend
.venv/Scripts/python -m scripts.load_demo_cache        # recorded answers from db/seeds/demo_cache.json
# .env: LLM_DEMO_CACHE=replay
.venv/Scripts/python -m scripts.start_all --demo       # Postgres, API and the production build on 127.0.0.1:4173
```

Recorded demo inputs are answered with zero API calls; anything else uses the labelled template fallbacks.

## 7. Notes added for the upgrade

* Migrations now go to `0003_progress_market_runs`; run `alembic upgrade head` after pulling.
* The API process needs about 1.5 GB RAM for the embedding model. `GET /api/v1/health` reports `embeddings_ready`;
  point the platform's health check at it, or allow about a minute after start.
* Market refresh runs in a FastAPI background task inside the API process; on a multi-worker deployment the run is
  still recorded in `market_runs` and visible to every worker.
* Optional keys: `OPENROUTER_API_KEY` + `OPENROUTER_MODELS` (last-resort LLM), `ADZUNA_APP_ID` + `ADZUNA_APP_KEY`
  (job API source for market refresh). Without them those features say so and stay off.
