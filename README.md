# PulseGuard

**Detects fraud-driven transaction bursts in a merchant's payment stream, without flagging ordinary flash sales.**

A card-testing attack and a legitimate sales rush both look like a sudden jump in volume. A simple volume alarm fires on both, or on neither. PulseGuard learns the merchant's normal hourly and weekly rhythm, then raises an incident only when **two independent signals agree**: the transaction count is statistically unusual for that time slot, **and** the distribution of order values has changed shape.

> Defense-only: it is a merchant-side detector. It consumes transactions and produces a risk score, an incident and an explanation.

## Key features

- **Seasonality-aware count model.** Expected volume per 5-minute window is fit on hour-of-day and day-of-week (cyclic features). It auto-selects Poisson or Negative Binomial using a Pearson dispersion check, and scores each window by tail probability rather than a fixed threshold.
- **Value-distribution shift test.** A two-sample Kolmogorov-Smirnov test compares each window's order values with a trailing baseline of earlier transactions.
- **Dual-gate decision.** An alert needs `tail probability < 0.01` and `KS p-value < 0.05`. The 0-100 risk score is `100 × min(count component, value component)`, so one strong signal alone cannot produce a high score.
- **Incident workflow.** Incidents have severity, status (`NEW`, `ACKNOWLEDGED`, `RESOLVED`, `FALSE_POSITIVE`) and an audit trail.
- **Evidence-only explanations.** A deterministic template explains every incident from its stored numbers. Optionally, Anthropic, OpenAI or Gemini rephrases the same evidence. The model never makes the fraud decision and any failure falls back to the template.
- **Live dashboard.** Celery tasks publish events to Redis pub/sub, and a FastAPI WebSocket relays them to the browser, which reconnects automatically.
- **Evaluation harness.** Chronological train/validation/test split, ground-truth injected events, ablation against two baselines, and a configurable cost-of-errors estimate.
- **Simulators.** Buttons that inject a fraud burst or a flash sale into the live stream.

## Results

Synthetic stress test: 21 days of generated traffic, chronological 60/20/20 split, model fit on the training period only. 8 fraud bursts and 5 legitimate spikes were injected into the **test period only**. Seed `7`, single run.

| Model | Precision | Recall | False-positive rate | Alerts |
|---|---:|---:|---:|---:|
| Global threshold (mean + 3σ, no seasonality) | 0.228 | 0.836 | 0.135 | 202 |
| Seasonal count anomaly only | 0.207 | 0.909 | 0.166 | 242 |
| **Seasonal count + value shift (PulseGuard)** | **0.468** | **0.800** | **0.043** | **94** |

F1 0.591, PR-AUC 0.382, average detection delay 4.25 minutes (offline replay, not live latency). Confusion counts: 44 TP, 50 FP, 11 FN across 1,210 test windows.

These numbers come from generated data whose fraud pattern was designed to be detectable. They show that the detection logic works, not how it would perform on real merchants. See [Limitations](#limitations).

## System architecture

```mermaid
flowchart LR
    SIM[Simulators and seed script] -->|transactions| API
    UI[React dashboard] -->|REST| API[FastAPI]
    API -->|enqueue task| BROKER[(Redis)]
    BROKER --> WORKER[Celery worker]
    WORKER --> ENGINE

    subgraph ENGINE[Detection engine]
        direction TB
        W[5-minute windowing] --> S[Seasonality baseline<br/>Poisson or Negative Binomial]
        W --> K[KS test vs trailing baseline]
        S --> G{Dual gate}
        K --> G
    end

    ENGINE -->|results, incidents, audit log| PG[(PostgreSQL)]
    ENGINE -->|window counters, events| BROKER
    BROKER -->|pub/sub| WS[WebSocket /ws/live]
    WS --> UI
    API -->|explanation| EXP[Explainer<br/>deterministic or LLM]
    PG --> API
```

**Request flow for a simulated fraud burst:** the API dispatches a Celery task and waits for the result (up to 120 s). The task inserts the generated transactions, bumps the per-window Redis counters, scores any windows not yet scored, writes incidents, and publishes `incident_created` and `detection_run_complete` events. The browser receives them over the WebSocket and refreshes.

**Design choices**

- **Count model plus distribution test, not one anomaly score.** The two signals answer different questions (how much traffic, and what kind), and requiring both is what separates a flash sale from a card-testing burst.
- **Redis for two things:** Celery broker and result backend, plus live pub/sub and per-window rolling counters for the dashboard.
- **PostgreSQL is the system of record** for transactions, window results, incidents and audit entries.
- **Celery eager mode** (`CELERY_EAGER=true`) runs tasks inline so the app can be hosted on free tiers that do not offer background workers. See [DEPLOY.md](DEPLOY.md).

## Tech stack

| Layer | Technology | Role |
|---|---|---|
| Language | Python 3.12, TypeScript | Backend and detection engine, frontend |
| Backend | FastAPI, Pydantic, SQLAlchemy 2 | REST API, validation, ORM |
| Statistics | statsmodels, SciPy, pandas, NumPy, scikit-learn | GLM fits, KS test, windowing, PR curve and AUC |
| Async | Celery, Redis | Background detection and simulation tasks, pub/sub, counters |
| Database | PostgreSQL 16 | Persistent storage |
| Frontend | React 18, Vite, Tailwind CSS, Recharts, React Router | Dashboard |
| Infrastructure | Docker Compose, nginx | Local stack, static serving and `/api` and `/ws` proxy |
| Optional | Anthropic, OpenAI, Gemini APIs | Rephrasing incident explanations |
| Testing | pytest | Unit and API tests |

## Project structure

```
.
├── backend/
│   ├── app/
│   │   ├── api/             # FastAPI routers (incidents, detection, simulation, evaluation, websocket, ...)
│   │   ├── ml/              # windowing, seasonality model, KS value shift, dual-gate detector,
│   │   │                    #   synthetic data generator, evaluation harness
│   │   ├── services/        # detection, evaluation, explainer, simulation, model cache
│   │   ├── workers/         # Celery app and tasks
│   │   ├── models/orm.py    # SQLAlchemy models
│   │   ├── schemas/api.py   # Pydantic response models
│   │   └── database/        # session and Redis helpers
│   └── tests/               # 25 tests
├── frontend/src/            # pages, components, live-events hook, API client
├── scripts/seed_demo.py     # generates demo data, runs detection and evaluation
├── data/                    # model cache and optional Kaggle CSV (git-ignored)
├── docker-compose.yml
├── render.yaml              # free-tier deployment blueprint
└── DEPLOY.md
```

## Getting started

### Option A: Docker Compose

Requires Docker with Compose.

```bash
git clone https://github.com/pragyaraw/PulseGuard.git
cd PulseGuard
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
docker compose up -d --build
docker compose ps             # wait until the backend is healthy
docker compose exec backend python scripts/seed_demo.py
```

- Dashboard: http://localhost:3000
- API docs (Swagger): http://localhost:8000/docs
- Host ports: PostgreSQL on `5433`, Redis on `6379`

The seed script generates about 21 days of transactions with injected flash sales and fraud bursts, runs detection, and stores one evaluation run. It refuses to run twice on the same database. To start over: `docker compose down -v`.

### Option B: Without Docker

Requires Python 3.12, Node 20, a running PostgreSQL and a running Redis.

```bash
# backend (from the repo root)
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r backend/requirements.txt
export DATABASE_URL=postgresql+psycopg2://pulseguard:pulseguard_dev@localhost:5432/pulseguard
export REDIS_URL=redis://localhost:6379/0
python scripts/seed_demo.py                           # creates tables and seeds data
cd backend
celery -A app.workers.celery_app worker --loglevel=info &
uvicorn app.main:app --port 8000

# frontend (second terminal)
cd frontend && npm install && npm run dev             # http://localhost:5173, proxies /api and /ws to :8000
```

## Configuration

Copy `.env.example` to `.env`. Never commit `.env`; it is git-ignored.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | local Postgres | SQLAlchemy URL (`postgresql+psycopg2://...`) |
| `REDIS_URL` | `redis://localhost:6379/0` | Broker, result backend, pub/sub, counters. Use `rediss://` for TLS providers |
| `DEFAULT_MERCHANT_ID` / `DEFAULT_MERCHANT_NAME` | `acme-commerce` / `Acme Commerce` | Demo merchant |
| `WINDOW_MINUTES` | `5` | Window size |
| `CELERY_EAGER` | `false` | Run tasks inline, no worker needed |
| `LLM_PROVIDER` | `none` | `none`, `anthropic`, `openai` or `gemini` |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` | empty | Only needed for the matching provider |
| `CORS_ORIGINS` | localhost dev origins | JSON array, for example `["https://app.example.com"]` |
| `DATA_DIR` | `<repo>/data` | Where the model cache and optional CSV live |

Frontend build variables for separate hosting: `VITE_API_BASE_URL`, `VITE_WS_BASE_URL`.

## API

Interactive docs at `/docs`. All endpoints take an optional `merchant_id` query parameter. There is no authentication.

| Method | Route | Description |
|---|---|---|
| GET | `/api/health` | Liveness check, returns `{"status": "ok"}` |
| GET | `/api/dashboard/summary` | Transaction count, active incidents, latest precision and false-positive rate |
| GET | `/api/transactions` | Recent transactions (`since`, `limit` ≤ 5000) |
| POST | `/api/detection/run` | Score all windows not yet scored |
| GET | `/api/detection-results` | Per-window scores (`since`, `limit`) |
| GET | `/api/incidents` | List incidents (`status`, `limit`) |
| GET | `/api/incidents/{id}` | Incident with gate results and audit trail |
| PATCH | `/api/incidents/{id}` | Set status, body `{"status": "RESOLVED"}` |
| GET | `/api/incidents/{id}/explanation` | Explanation, cached on first request |
| POST | `/api/simulation/fraud-spike` | Inject a card-testing burst and run detection |
| POST | `/api/simulation/legitimate-spike` | Inject a flash sale and run detection |
| POST | `/api/simulation/start` | Append one hour of ordinary traffic |
| GET | `/api/evaluation`, `/metrics`, `/pr-curve` | Evaluation results |
| WS | `/ws/live` | Live events from Redis pub/sub |

Example, after a simulated burst:

```bash
curl http://localhost:8000/api/incidents/PG-66A2CB/explanation
```
```json
{
  "incident_id": "PG-66A2CB",
  "explanation": "Volume reached 12 transactions versus an expected 3 for this time window (4.6x). Median order value dropped from ₹1,454 to ₹46 (KS statistic 0.96), a real shift in order value distribution. Both detection gates passed: volume anomaly and value distribution shift. That produced a CRITICAL fraud spike alert with a risk score of 96 out of 100.",
  "source": "deterministic"
}
```

## Data model

```mermaid
erDiagram
    MERCHANT ||--o{ TRANSACTION : has
    MERCHANT ||--o{ DETECTION_RESULT : scored_for
    MERCHANT ||--o{ INCIDENT : raised_for
    MERCHANT ||--o{ EVALUATION_RUN : evaluated_for
    DETECTION_RESULT ||--o| INCIDENT : triggers
    INCIDENT ||--o{ AUDIT_LOG : records
```

- `detection_results` stores every scored window with its raw evidence (expected and observed counts, tail probability, KS statistic and p-value, both gate flags, risk score, model family).
- `incidents` copy that evidence so an incident stays explainable on its own. Only windows where both gates passed become incidents.
- Tables are created with `Base.metadata.create_all` at startup. Alembic is listed in the requirements, but no migrations exist yet.

## Testing

```bash
docker compose exec backend python -m pytest tests/ -v      # in Docker
cd backend && pytest tests/ -v                               # local venv
```

25 tests, all passing:

- **Detection engine (13):** window gap filling, Negative Binomial selection on overdispersed data, tail probabilities, KS behaviour on tiny samples, severity bands, and that fraud bursts are mostly flagged while flash sales mostly are not.
- **Evaluation (3):** the split has no time overlap, and the dual gate beats both baselines on precision.
- **API (9):** health, dashboard, detection idempotency on re-run, fraud simulation creating a critical incident, status updates with audit trail, deterministic explanations, 404s.

The API tests use an in-memory SQLite database and Celery in eager mode, but **they need a reachable Redis** (events and counters). Coverage has not been measured.

## Engineering decisions and trade-offs

- **The risk score uses the KS statistic, not `1 - p`.** The first version used `1 - p_value`. Under no real shift, p-values are uniform, so the score jumped around on windows the gate correctly ignored. The KS statistic is an effect size and does not have that problem.
- **Fast batch scoring.** Per-window filtering of the whole dataframe was too slow for threshold sweeps. `score_all` sorts once and slices with `np.searchsorted`, which brought a full evaluation run to a few seconds (about 5 s on a 21-day stream here).
- **Honest evaluation.** The first harness only injected fraud bursts, which made the volume-threshold baseline look good. Adding legitimate spikes to the test period exposed its false positives.
- **A tuning attempt that was rejected.** A grid search over the two significance levels improved validation F1 (0.64 vs 0.59) but lowered test F1 (0.52 vs 0.59). With about 10 validation events it was fitting noise, so the conventional levels (0.01 and 0.05) are kept.
- **Celery tasks look up the session factory at call time.** Importing `SessionLocal` directly bound tasks to the production engine, so tests wrote to the wrong database.
- **Incremental, idempotent detection.** Each run only scores windows after the last stored one, so repeated runs do not create duplicate incidents.
- **LLM output is advisory.** The prompt contains only stored evidence, and the decision is already made before any model is called.
- **Trade-off, synchronous task calls.** Endpoints dispatch a task and block on `.get(timeout=120)`. This keeps the code simple and works in eager mode, but ties up a request while detection runs.
- **Trade-off, evaluation is separate from live data.** The `/evaluation` page runs its own fixed-seed synthetic experiment (cached for 5 minutes in process). It does not score the transactions in your database.

## Limitations

- Evaluated on synthetic data only. The Kaggle credit card track is implemented (`data/raw/creditcard.csv`) but has not been run.
- Injected fraud amounts (uniform ₹5 to ₹120) differ sharply from normal orders (median about ₹1,500), which favours the KS test. Harder attack shapes are untested.
- The live model is fit on the first 60% of stored history, which in the demo data includes injected events.
- The precision-recall curve ranks windows by risk score, which is not the same rule as the two-gate decision, so the headline operating point does not sit on that curve.
- The trailing value baseline is the previous 10,080 transactions (live) or 2,000 (evaluation), not a time-based window.
- The fitted model is cached with `pickle` in `data/processed/`. Only load files this app wrote.
- One seeded merchant, no authentication, no rate limiting, no migrations.

## Possible improvements

Not implemented:

- Run the real-label Kaggle track and report it next to the synthetic one
- Harder synthetic attacks, and results averaged over many seeds
- Add an Isolation Forest baseline for comparison
- API authentication and rate limiting
- Alembic migrations
- GitHub Actions CI running the test suite with a Redis service

## Deployment

The project runs locally with Docker Compose (see [Getting started](#getting-started)). [DEPLOY.md](DEPLOY.md) documents a free-tier path (Vercel for the frontend, Render for the API, Neon for PostgreSQL, Upstash for Redis) that uses `CELERY_EAGER=true` instead of a separate worker. There is no public demo at the moment.

## License

No license file is included in this repository.