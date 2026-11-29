FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=7860 \
    CATALOG_DB_PATH=/home/user/app/app/data/wines.sqlite \
    USER_DB_PATH=/data/userdata.sqlite

WORKDIR /home/user/app

# Set up non-root user (Hugging Face Spaces runs as UID 1000)
RUN useradd -m -u 1000 user \
 && mkdir -p /data /home/user/data \
 && chown -R user:user /data /home/user

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY --chown=user:user . /home/user/app

USER user
EXPOSE 7860

# Default port 7860 for Hugging Face Spaces (overridable with $PORT)
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1 --proxy-headers"]
