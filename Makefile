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
