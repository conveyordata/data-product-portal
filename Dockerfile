# Combined single-image build: React frontend + FastAPI backend
# The backend serves the frontend via FastAPI StaticFiles (SERVE_FRONTEND=true).
#
# Build from the repository root:
#   docker build -f Dockerfile.combined -t data-product-portal .

ARG PLATFORM=linux/amd64

# ---------------------------------------------------------------------------
# Stage 1 – build the React frontend
# ---------------------------------------------------------------------------
FROM --platform=${PLATFORM} node:26-alpine@sha256:6bd9ab43c0ec0190ca7b2d193906cb8b7edf6e7f4afa43ddeccd6452710bffb5 AS frontend-build

WORKDIR /frontend
# Dependencies first, so a change to the frontend's code reuses the installed packages.
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY frontend/ ./
RUN npm run build:prd
# Vite outputs to /frontend/dist

ARG PLATFORM=linux/amd64
FROM --platform=${PLATFORM} python:3.14.10-slim-bookworm@sha256:516b51cb9db2ef061e465c803e50f64361b82cefd91e525b889b967b83e83527 AS python-base-image

# ---------------------------------------------------------------------------
# Stage 2 – install Python dependencies (Poetry)
# ---------------------------------------------------------------------------
FROM python-base-image AS python-build

ENV PYTHONFAULTHANDLER=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONHASHSEED=random \
    PIP_NO_CACHE_DIR=off \
    PIP_DISABLE_PIP_VERSION_CHECK=on \
    PIP_DEFAULT_TIMEOUT=100 \
    POETRY_NO_INTERACTION=1 \
    POETRY_VIRTUALENVS_CREATE=false \
    POETRY_CACHE_DIR='/var/cache/pypoetry' \
    POETRY_HOME='/usr/local'

RUN apt-get update && apt-get upgrade -y && apt-get install -y curl

COPY tools/poetry/requirements-poetry.txt .
RUN pip install -r requirements-poetry.txt --require-hashes

COPY backend/poetry.lock backend/pyproject.toml backend/alembic.ini backend/sample_data.sql /
COPY plugins /plugins
COPY sdk /sdk
RUN poetry install --no-root

# ---------------------------------------------------------------------------
# The embedding model, downloaded once its dependencies are in: a change to the
# backend's code doesn't download it again.
# ---------------------------------------------------------------------------
FROM python-build AS embedding-model

ENV FASTEMBED_CACHE_PATH=/fastembed
COPY backend/app/core/embed/model.py /embedding_model.py
RUN mkdir $FASTEMBED_CACHE_PATH && python -c "import embedding_model; embedding_model.warm_text_embedding_model()"

FROM python-build AS python-app

# pyproject declares readme = "README.md", so poetry-core reads it while
# building the package metadata.
COPY backend/README.md /README.md
COPY backend/app /app
RUN poetry install --only-root

# ---------------------------------------------------------------------------
# Stage 3 – final runtime image
# ---------------------------------------------------------------------------
FROM python-base-image

RUN apt-get update && apt-get upgrade -y && apt-get install -y curl

# Copy installed Python packages and tools from build stage
COPY --from=python-app /usr/local /usr/local

# portal_plugins is installed editable (path dependency), so the interpreter
# resolves it from this path at import time, not from site-packages.
COPY --from=python-app /plugins /plugins

# Copy backend application
COPY backend/app ./app
COPY backend/templates ./templates
COPY backend/alembic.ini ./alembic.ini
COPY backend/VERSION ./VERSION
COPY backend/sample_data.sql ./sample_data.sql

# Copy compiled frontend assets into the location the backend expects
COPY --from=frontend-build /frontend/dist ./frontend_dist

ENV FASTEMBED_CACHE_PATH=/fastembed
COPY --from=embedding-model /fastembed /fastembed

# Enable frontend serving
ENV SERVE_FRONTEND=true
ENV FRONTEND_DIST_DIR=/frontend_dist

EXPOSE 5050

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "5050"]
