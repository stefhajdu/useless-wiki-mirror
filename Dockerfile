FROM python:3.14-slim-trixie
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
COPY ./pyproject.toml ./uv.lock ./.python-version /app/

RUN uv sync --frozen --no-install-project --no-dev

COPY ./app /app/app

RUN uv sync --frozen --no-dev

WORKDIR /app/app
CMD ["uv", "run", "fastapi", "run", "main.py"]