# Shortcuts for common tasks. Run from the project folder, e.g.:  make test
#
# "make" runs the commands under a name. Lines starting with a TAB are the
# commands; a line starting with @ isn't printed before it runs.

.PHONY: test test-backend test-frontend lint check

# Everything: backend tests, frontend tests, lint, and a schema check.
# Stops at the first failure.
test: test-backend test-frontend lint check
	@echo "\nAll checks passed."

test-backend:
	cd backend && .venv/bin/pytest -q

test-frontend:
	cd frontend && npm test --silent

lint:
	cd frontend && npm run lint --silent

# Fails if models.py changed without a matching Alembic migration.
check:
	cd backend && .venv/bin/alembic check

# A separate database full of made-up history, for trying the app or
# taking screenshots without showing your real monitors.
DEMO_DB_URL = postgresql+psycopg://localhost/api_monitor_demo

.PHONY: demo-db demo
demo-db:
	createdb api_monitor_demo 2>/dev/null || true
	cd backend && DATABASE_URL=$(DEMO_DB_URL) .venv/bin/python scripts/seed_demo.py

# Build the frontend and serve the whole app on the demo data at :8001
demo: demo-db
	cd frontend && npm run build --silent
	cd backend && DATABASE_URL=$(DEMO_DB_URL) .venv/bin/uvicorn app.main:app --port 8001
