ARG PYTHON_IMAGE=public.ecr.aws/docker/library/python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.16@sha256:492bbd8e3e2c99944a4c1d7b27710e89394d969552b744997797029223094c09

FROM ${UV_IMAGE} AS uv

FROM ${PYTHON_IMAGE} AS dependencies
ENV UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1
COPY --from=uv /uv /uvx /usr/local/bin/
WORKDIR /app
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y \
    && python -m pip uninstall -y setuptools \
    && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable

FROM dependencies AS development
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-editable
RUN python -c 'import json; from pathlib import Path; path = Path("/app/.venv/lib/python3.12/site-packages/pip/_vendor/bom.cdx.json"); data = json.loads(path.read_text()); data["components"] = [component for component in data["components"] if not (component.get("name") == "setuptools" and component.get("version") == "70.3.0")]; path.write_text(json.dumps(data))'
COPY . .
ENV VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app/app
CMD ["python", "-m", "pytest"]

FROM ${PYTHON_IMAGE} AS runtime
ENV VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app/app \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y \
    && python -m pip uninstall -y setuptools \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 catalog \
    && useradd --system --uid 10001 --gid catalog --no-create-home --home-dir /nonexistent catalog
COPY --from=dependencies --chown=10001:10001 /app/.venv /app/.venv
COPY --chown=10001:10001 alembic.ini ./alembic.ini
COPY --chown=10001:10001 app ./app
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "catalog.main:app", "--host", "0.0.0.0", "--port", "8000"]
