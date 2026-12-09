# Optional Docker deployment (Docker is NOT required for local OpenFlow usage)
FROM python:3.11-slim AS api-base
WORKDIR /app

RUN pip install --no-cache-dir uv

COPY apps/api/pyproject.toml apps/api/uv.lock ./apps/api/
COPY apps/api/alembic.ini ./apps/api/
COPY apps/api/alembic ./apps/api/alembic
COPY apps/api/openflow ./apps/api/openflow
COPY packages/extension-sdk ./packages/extension-sdk
COPY extensions ./extensions
COPY templates ./templates

WORKDIR /app/apps/api
RUN uv sync --frozen --no-dev

ENV OPENFLOW_HOST=0.0.0.0
ENV OPENFLOW_PORT=8000
ENV OPENFLOW_DATA_DIR=/data
ENV OPENFLOW_AUTH_REQUIRED=true

VOLUME ["/data"]
EXPOSE 8000

CMD ["sh", "-c", "uv run alembic upgrade head && uv run uvicorn openflow.main:app --host 0.0.0.0 --port 8000"]
