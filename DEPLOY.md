# Deploying PulseGuard for free

Docker Compose (the setup in the main README) is the right way to run this
locally. It is not how you get a public URL for free — every host we
checked (Render, Railway, Fly.io) gives away free request/response "web
services" but charges for continuously-running "background workers," which
is what a Celery worker container is. There is no genuinely free way to run
the exact 5-service Docker Compose stack as-is.

This guide uses a different, genuinely free path instead: one backend web
service with Celery running in-process (`CELERY_EAGER=true`, see
`backend/app/workers/celery_app.py`) instead of a separate worker, plus
three free managed services for the pieces that used to be containers.

| Piece | Where | Why |
|---|---|---|
| Frontend | Vercel | Free forever for a static build, no spin-down |
| Backend | Render (free web service) | Free, but sleeps after 15 min idle; ~30-60s cold start on the first request after that |
| Postgres | Neon | Free tier, does not get deleted after a few weeks the way Render's free Postgres does |
| Redis | Upstash | Free tier, serverless-friendly, works fine for this app's light pub/sub use |

Total cost: $0. Trade-off: the backend cold-starts after idle time, and the
Kaggle real-label evaluation track won't work here (see Limitations below).

## Prerequisite: push this repo to GitHub

Render and Vercel both deploy from a git repository. This project already
has a local git history (`git log` to see it). Create an empty repo on
GitHub, then from the project root:

```bash
git remote add origin https://github.com/<your-username>/<repo-name>.git
git push -u origin main
```

## 1. Postgres — Neon

1. Sign up at neon.tech (free, no card required for the free tier).
2. Create a project. Note the connection string it gives you — it looks
   like `postgresql://user:password@ep-xxxx.region.aws.neon.tech/dbname`.
3. Add `?sslmode=require` to the end of it. You'll need the full string
   with `postgresql+psycopg2://` as the scheme (swap `postgresql://` for
   `postgresql+psycopg2://`) for `DATABASE_URL` in step 3.

## 2. Redis — Upstash

1. Sign up at upstash.com (free).
2. Create a Redis database (any region close to where you'll put Render).
3. Copy the connection string using the **`rediss://`** scheme (TLS) —
   Upstash shows this directly in their console. This is your `REDIS_URL`.

## 3. Backend — Render

1. Sign up at render.com, connect your GitHub account.
2. New → Blueprint → pick this repo. Render will read `render.yaml` at the
   project root and propose one service, `pulseguard-backend`.
3. Before deploying, fill in the env vars marked `sync: false` in
   `render.yaml`:
   - `DATABASE_URL`: your Neon string from step 1, with
     `postgresql+psycopg2://` as the scheme
   - `REDIS_URL`: your Upstash `rediss://` string from step 2
   - `CORS_ORIGINS`: leave a placeholder like `["http://localhost:5173"]`
     for now — you'll update this after step 5, once you know your Vercel URL
4. Deploy. First build takes a few minutes. Once live, note the URL Render
   gives you — something like `https://pulseguard-backend.onrender.com`.
5. Confirm it's actually up: `curl https://pulseguard-backend.onrender.com/api/health`

## 4. Seed the database

The seed script talks to Postgres directly — run it from your own machine,
pointed at Neon instead of a local database:

```bash
cd backend
DATABASE_URL="postgresql+psycopg2://...your neon string..." \
REDIS_URL="rediss://...your upstash string..." \
python scripts/seed_demo.py
```

(Use your local venv, or `pip install -r requirements.txt` into a fresh one
first, if you haven't already set that up locally.)

## 5. Frontend — Vercel

1. Sign up at vercel.com, connect GitHub, import this repo.
2. Framework preset: Vite. Root directory: `frontend`.
3. Add two environment variables before deploying:
   - `VITE_API_BASE_URL` = your Render backend URL from step 3
     (e.g. `https://pulseguard-backend.onrender.com`), no trailing slash
   - `VITE_WS_BASE_URL` = the same host, `wss://` instead of `https://`
     (e.g. `wss://pulseguard-backend.onrender.com`)
4. Deploy. Note the URL Vercel gives you, e.g. `https://pulseguard.vercel.app`.

## 6. Close the loop: update CORS

Go back to Render, edit the `CORS_ORIGINS` env var to your real Vercel URL
as a JSON array — `["https://pulseguard.vercel.app"]` — and redeploy the
backend so it actually accepts requests from your frontend's origin.

## You're done

Visit your Vercel URL. First load after any idle period will be slow while
Render wakes the backend up — that's expected on the free tier, not a bug.

## Limitations of this deployment path specifically

- **Cold starts.** The backend sleeps after 15 minutes of no traffic. Hit
  `/api/health` a minute before a live demo to wake it up first.
- **No persistent worker.** Detection and simulation calls run inline in
  the request instead of being dispatched to a background worker, so
  `/simulation/fraud-spike` and similar calls take a bit longer to respond
  than they did locally. Same detection code either way.
- **Ephemeral disk.** The cached seasonality model
  (`data/processed/*.pkl`) doesn't persist across Render restarts on the
  free tier — it refits automatically on first use after a cold start,
  which costs a couple of seconds, not correctness.
- **Real-label (Kaggle) evaluation track won't populate here** — that
  needs `data/raw/creditcard.csv` sitting on disk, which doesn't survive
  Render's free-tier ephemeral filesystem either. The synthetic stress
  track (the one with real, verified numbers in the main README) works
  fully; this only affects the optional secondary track.
- **This is a demo deployment, not a production one.** No auth on the API,
  free-tier databases have modest storage caps, and none of this was
  verified end-to-end by me — I can't sign up for third-party accounts
  from where this was built. Follow the steps, and if something errors,
  share the exact message and I'll help debug it.
