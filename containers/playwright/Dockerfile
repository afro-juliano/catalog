ARG PLAYWRIGHT_IMAGE=mcr.microsoft.com/playwright/python:v1.65.3-noble@sha256:480ed4660a817474a498c4d4f8cd58871a6d4354e57aa048d8ed53c3f2cc17f6
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.16@sha256:492bbd8e3e2c99944a4c1d7b27710e89394d969552b744997797029223094c09

FROM ${UV_IMAGE} AS uv

FROM ${PLAYWRIGHT_IMAGE} AS runtime
ENV UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIRTUAL_ENV=/opt/catalog/.venv \
    PATH="/opt/catalog/.venv/bin:$PATH"
COPY --from=uv /uv /uvx /usr/local/bin/
WORKDIR /opt/catalog
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-editable \
    && groupadd --system --gid 10001 playwright \
    && useradd --system --uid 10001 --gid playwright --create-home --home-dir /home/playwright playwright \
    && rm /usr/local/bin/uv /usr/local/bin/uvx
USER 10001:10001
WORKDIR /workspace
CMD ["python", "-m", "pytest"]
