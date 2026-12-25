FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY app ./app
COPY main.py ./

ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uv", "run", "python", "main.py"]
