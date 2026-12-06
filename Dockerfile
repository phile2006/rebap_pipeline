FROM python:3.13.10-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/

WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-install-project --no-dev

COPY src/rebap_pipeline/scripts/rebap_pipeline.py rebap_pipeline.py

ENTRYPOINT ["python", "rebap_pipeline.py"]