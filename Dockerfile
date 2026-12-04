FROM python:3.13-slim

WORKDIR /srv/pollen

COPY pyproject.toml ./
COPY app ./app
COPY manage.py ./

RUN pip install --no-cache-dir '.[postgres]'

# Run as a non-root user; the app needs no filesystem writes when
# POLLEN_DB points at Postgres (the default in docker-compose.yml).
RUN useradd -r pollen
USER pollen

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
