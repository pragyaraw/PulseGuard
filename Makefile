.PHONY: demo up down logs seed test

# Full demo from a cold start: build + start every service, wait for the
# backend to be healthy, then seed ~21 days of transaction history (with
# known legit spikes and fraud bursts) and run detection + evaluation once,
# so the dashboard has real data the moment you open it.
demo:
	docker compose up -d --build
	@echo "Waiting for backend to become healthy..."
	@until curl -sf http://localhost:8000/api/health > /dev/null 2>&1; do sleep 2; done
	docker compose exec backend python scripts/seed_demo.py
	@echo ""
	@echo "Dashboard:  http://localhost:3000"
	@echo "API docs:   http://localhost:8000/docs"

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

seed:
	docker compose exec backend python scripts/seed_demo.py

test:
	docker compose exec backend python -m pytest tests/ -v
