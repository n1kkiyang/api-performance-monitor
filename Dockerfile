# Build instructions for the whole app, used by Render (or any Docker host).
# Two stages: first build the React app with Node, then run it all with Python.

# ---------- Stage 1: build the React frontend ----------
FROM node:22-slim AS frontend
WORKDIR /app/frontend
# Copy only the package files first, so Docker can reuse the installed
# packages when only the source code changes (faster rebuilds).
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---------- Stage 2: the Python backend that serves everything ----------
FROM python:3.13-slim
WORKDIR /app/backend
ENV PYTHONUNBUFFERED=1
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
# Bring in ONLY the built files from stage 1 (no Node, no node_modules).
COPY --from=frontend /app/frontend/dist /app/frontend/dist

# Render tells the app which port to use via $PORT.
# One worker on purpose: more would start several checkers that duplicate work.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
