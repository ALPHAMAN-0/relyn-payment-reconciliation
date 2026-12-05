# syntax=docker/dockerfile:1

# runtime: the reconcile job and the API. test: the same plus the test suite and data.
FROM python:3.13.13-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
RUN useradd --uid 1000 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app

FROM base AS runtime
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable
USER app
CMD ["recon", "run", "--data", "/data", "--out", "/out"]

FROM base AS test
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project
COPY src ./src
RUN uv sync --frozen
COPY tests ./tests
COPY data ./data
COPY REPORT.md report.json ./
USER app
CMD ["pytest", "-q", "-p", "no:cacheprovider"]
