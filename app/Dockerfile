FROM python:3.14-slim

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /bin/

COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

ENV PATH="/app/.venv/bin:$PATH"

COPY . .

RUN useradd --system app
USER app

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && exec fastapi run main.py --port 8000"]
