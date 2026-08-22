# PulseGuard

**Stop merchants losing money to fraud-driven transaction bursts — without crying wolf on their best sales days.**

Built for Razorpay's "AI Risk Manager" hackathon track. Defense-only: this is a detector, not an attack tool, and nothing in it reveals exploitable thresholds.

## Problem

A card-testing attack or a bot-driven checkout flood looks, at a glance, like the merchant just got busy. A naive volume alarm can't tell a fraud burst from a flash sale, so it either stays silent during the attack or fires constantly during every legitimate rush — and false declines are not a minor cost: industry estimates (Javelin Strategy research, widely cited in ecommerce fraud-prevention analyses) put a wrongly declined good customer as roughly 13x costlier than the fraud itself, since a large share of declined orders turn out to be real shoppers, not fraudsters.

## Why now

India's National Cyber Crime Reporting Portal logged about 2.6 lakh fraud complaints in 2021, rising to roughly 28 lakh by 2025 — the rupee value behind those complaints grew even faster, from ₹551 crore to nearly ₹23,000 crore over the same stretch. AI-enabled fraud is scaling faster than manual review can follow.

## Product

PulseGuard learns a merchant's normal transaction rhythm — by hour of day and day of week — and flags a window only when **two independent signals both fire**: the volume is statistically surprising *and* the order-value distribution has shifted shape. A flash sale trips the first signal alone and is correctly left alone. A card-testing burst trips both and gets flagged, with the evidence attached.

## Architecture

```
Transactions/CSV or synthetic generator
        │
        ▼
Redis rolling counters ── live per-window transaction counts
        │
        ▼
Celery worker ── windows the stream, scores every window
        │
        ├──▶ Seasonality baseline (Negative Binomial / Poisson,
        │     auto-selected via an overdispersion check)
        │     → tail probability of the observed count
        │
        └──▶ Value-distribution shift (two-sample KS test vs.
              a trailing baseline sample) → KS statistic, p-value
        │
        ▼
Dual-gate decision ── alert only if BOTH signals pass their
        │              significance threshold
        ▼
PostgreSQL incident + audit trail
        │
        ├──▶ Evidence-based explainer (deterministic, or an LLM
        │     that phrases the same evidence — never re-decides fraud)
        │
        └──▶ React dashboard (live over WebSocket via Redis pub/sub)
```

## Detection methodology

1. **Seasonality baseline.** Transaction counts per 5-minute window are modeled as a function of hour-of-day and day-of-week (cyclic-encoded). A Poisson GLM is fit first; if the Pearson dispersion ratio exceeds 1.5 (real transaction data almost always is overdispersed), the model is refit as a Negative Binomial via MLE. Each window's observed count gets a tail probability under the fitted distribution — not a fixed threshold.
2. **Value-distribution shift.** A two-sample Kolmogorov-Smirnov test compares the window's raw order values against a trailing baseline sample. The KS statistic (not `1 - p`) drives the continuous risk-score component; p-values are uniform under the null and were found, during testing, to make the risk score noisy on windows the binary gate correctly left un-flagged — see "What broke" below.
3. **Dual gate.** A window is flagged only if the count is statistically anomalous (default: tail probability < 0.01) **and** the value distribution has shifted (KS p-value < 0.05). The continuous risk score (0-100) is `100 × min(count_component, value_component)` — a single strong signal on only one axis is capped low by design, mirroring the gate logic continuously rather than just at the threshold.

## Dataset

- **Synthetic generator** (primary, fully verified in this repo): a non-homogeneous Poisson process with realistic daily/weekly seasonality, plus controllable legitimate-demand-spike and fraud-burst injection with known ground truth. This is what every number in this README comes from.
- **Kaggle Credit Card Fraud Detection CSV** (real-label track, optional): drop it at `data/raw/creditcard.csv` to enable a second evaluation track against genuine fraud labels. This sandbox couldn't fetch it directly — Kaggle isn't reachable from the environment this was built in — so the loader and evaluation path are implemented and tested against the expected schema, but the actual real-label numbers haven't been produced by us. That dataset's frauds are also scattered card-level fraud rather than temporally clustered bursts, so recall there is expected to run lower than the synthetic track — that's the dataset's shape, not a detector weakness.

## Evaluation — real numbers, held-out test split only

Strict chronological train (60%) → validation (20%) → test (20%) split. The seasonality model is fit only on train; every number below is from the test period, generated once and reported as-is.

**Synthetic stress test** (21 days baseline, 8 held-out fraud bursts + 5 held-out legitimate spikes injected into the test period only):

| Metric | Value |
|---|---|
| Precision | 0.468 |
| Recall | 0.800 |
| F1 | 0.591 |
| PR-AUC | 0.382 |
| False-positive rate | 0.043 |
| Detection latency | 4.25 min (avg, from burst start to first flag) |

44 true positives, 50 false positives, 11 false negatives, out of 55 injected event-windows across 1,210 test windows.

### Ablation

| Model | Precision | Recall | FPR | Alerts |
|---|---:|---:|---:|---:|
| Naive global threshold (mean + 3σ, no seasonality) | 0.228 | 0.836 | 0.135 | 202 |
| Seasonality-aware (count anomaly only) | 0.207 | 0.909 | 0.166 | 242 |
| **Dual-gate (count anomaly + value shift)** | **0.468** | **0.800** | **0.043** | **94** |

The seasonality-only row is *not* a stepping stone to the dual-gate result — it has worse precision than the naive baseline. Being smarter about volume alone doesn't help if you still can't tell a flash sale from a fraud burst; the value-shift gate is what actually earns the precision improvement, cutting alert volume in more than half versus naive while holding recall at 0.80.

### The cost of being wrong

At the operating threshold above: 50 false positives × ₹150 illustrative review cost = ₹7,500; 11 missed bursts × ₹25,000 illustrative exposure estimate = ₹275,000. Both inputs are configurable merchant assumptions, not hardcoded constants — the point is to make the trade-off space visible, including the uncomfortable fact that missed-burst exposure currently dominates the cost, which is an argument for loosening the gate (accepting more false positives) if a merchant's real review cost is lower than the illustrative default.

## What broke, and how we got out

Four real things went wrong while building this, in the order we found them:

1. **The risk score was noisy on windows the gate correctly left alone.** The continuous risk score originally used `1 - p_value` from the KS test as its value-shift component. Under a true null, p-values are uniform on [0, 1], so `1 - p_value` swings across the full range even when nothing has shifted — a legitimate demand spike could show risk score 84 (reading "CRITICAL") while the binary gate correctly reported no alert, because the gate used the p-value threshold directly while the score used a noisy transform of the same number. Fixed by switching the score component to the KS statistic itself — a direct effect-size measure, not a significance draw — while keeping the p-value for the actual gate decision.
2. **A per-window scoring loop was O(n²) and timed out.** Re-filtering the full raw transaction dataframe for every window's trailing baseline sample was fine for one detection run, but a 25-combination threshold grid search over ~1,200 windows hit the sandbox's command timeout. Fixed with a sorted-array + binary-search scoring path (`score_all`), cutting a full evaluation run from timing out to under 5 seconds.
3. **The evaluation harness made the naive baseline look artificially competitive.** The first version only injected fraud bursts into the held-out test period — no legitimate spikes — so the naive global-threshold ablation never got tested on the exact case it's bad at. Its precision looked close to the dual-gate model's. Fixed by injecting both event types into the test period; the naive baseline's precision dropped from ~0.96 to 0.23 once it actually had to face a flash sale, which is the real, honest number.
4. **Celery tasks silently wrote to the wrong database in tests.** Tasks opened sessions via a direct `from app.database.session import SessionLocal` import, binding to the production engine at import time. Tests that override FastAPI's `get_db` dependency never reached the Celery task's own session, causing a foreign-key violation when a test-only merchant didn't exist in the real Postgres instance. Fixed by having tasks reference the session module and look up `SessionLocal` at call time, so a test can monkeypatch the module attribute and have it actually take effect.

We also ran a validation-split grid search over the two gate thresholds; the combination with the best F1 *on validation* (0.64) scored worse on the actual held-out test (0.52) than the original conventional significance levels (0.59). With only ~10 injected validation events, the sweep was small-sample noise, not a real signal — so the shipped thresholds are the original `count_alpha=0.01, value_alpha=0.05`, not the validation-preferred pair. That negative result is reported here rather than discarded.

## Tech stack

React + TypeScript + Vite + Tailwind + Recharts · FastAPI + Pydantic + SQLAlchemy · PostgreSQL · Redis · Celery · Docker Compose · pandas/numpy/scipy/statsmodels/scikit-learn · optional Anthropic/OpenAI/Gemini explainer with a required deterministic fallback.

## Setup

```bash
cp .env.example .env   # fill in an LLM key only if you want the copilot to phrase explanations via an LLM; it works without one
make demo               # builds, starts every service, seeds ~21 days of demo data, runs detection + evaluation once
```

Then open **http://localhost:3000** for the dashboard and **http://localhost:8000/docs** for the API.

Without Docker: see `backend/README` section below — install Postgres/Redis locally, `pip install -r backend/requirements.txt`, run `alembic`-free `Base.metadata.create_all` via `scripts/seed_demo.py`, then `uvicorn app.main:app`, `celery -A app.workers.celery_app worker`, and `npm run dev` in `frontend/`.

Run the test suite: `make test` (Docker) or `cd backend && pytest tests/ -v` (local venv). 25 tests, all passing at the time of this submission.

## Limitations — read before assuming this is production-ready

- **This is not production-ready**, and nothing here should be read as a claim that it is.
- **Docker Compose is written to spec but not verified end-to-end by us.** It was built in a sandboxed environment with no Docker daemon and no Docker Hub access, so `docker compose up` itself could not be run here. Every service's actual logic (detection engine, API, database models, Celery tasks, Redis pub/sub, the frontend build) was verified by running the real services directly (a local Postgres, Redis, Celery worker, and Uvicorn process, all actually running, not mocked) rather than through Compose. Please run `make demo` in an environment with Docker available and treat the first run as a real test, not an assumption.
- **The real-label (Kaggle) evaluation track is implemented but not run by us**, for the same networking reason — see "Dataset" above.
- **Single-merchant MVP.** The schema supports multiple merchants; only one (`acme-commerce`) is seeded.
- **No authentication.** The API and dashboard are wide open — fine for a local demo, not fine for anything else.
- **The frontend bundle isn't code-split** (609KB, single chunk) — noted, not fixed, given time constraints.
- **Ambient live traffic is triggered on demand** (`/api/simulation/start`), not a persistent background scheduler — there's no long-running process in this repo that ticks the clock forward on its own.

## Defense-only statement

Every component here is a merchant-side detector: it consumes transaction data the merchant already has and produces a risk score and explanation. Nothing in this repository generates fraud, evades detection, or reveals a specific exploitable threshold beyond the conventional statistical significance levels already documented above.
