# Optional custom Dockerfile for Cloud Run.
# The recommended path is `adk deploy cloud_run --with_ui ./customer_support`,
# which builds the image for you. Use this Dockerfile only if you need a custom
# build (extra system deps, etc.) with `gcloud run deploy`.

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY customer_support ./customer_support

# Serve the agent's REST API plus the bundled ADK dev UI.
# `adk api_server` (no UI) is the alternative if you only want the API.
CMD ["sh", "-c", "adk web --host 0.0.0.0 --port ${PORT} ."]
