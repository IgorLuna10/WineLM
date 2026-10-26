FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8080 \
    CATALOG_DB_PATH=/srv/app/data/wines.sqlite \
    USER_DB_PATH=/data/userdata.sqlite

WORKDIR /srv

RUN useradd --create-home --uid 1000 app \
 && mkdir -p /data && chown app:app /data

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

USER app
EXPOSE 8080

# One worker: SQLite is single-writer.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1 --proxy-headers"]
