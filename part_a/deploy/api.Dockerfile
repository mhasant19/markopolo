# The production image of the API, built from the folder part_a/api. Development does not use
# it: see dev/compose/app.yaml.

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS dependencies

WORKDIR /build
# The virtual environment lives outside the app folder.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev


# The same Python as above, because the virtual environment points at it.
FROM python:3.13-slim-bookworm

WORKDIR /app
ENV PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1
COPY --from=dependencies /opt/venv /opt/venv
COPY alembic.ini cli.py ./
COPY migrations ./migrations
COPY src ./src

# The app writes no files, so it needs no rights.
USER 65534:65534
EXPOSE 8000

# One process only: it also runs the refund worker. The migrations bring every tenant that
# exists up to date before the first request.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn src.main:app --host 0.0.0.0 --port 8000"]
