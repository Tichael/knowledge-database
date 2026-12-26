FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir . \
    && mkdir -p /data/originals /data/app-state

# The image has usable defaults, while either value can be overridden with a
# bind-mounted config or the corresponding environment variable.
COPY config.example.yaml ./config.yaml
ENV CONFIG_PATH=/app/config.yaml \
    ORIGINALS_DIR=/data/originals \
    APP_STATE_DIR=/data/app-state

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
