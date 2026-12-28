# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
# dependencies first so source edits do not invalidate this layer
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY podpak ./podpak
COPY data ./data
RUN useradd --create-home --uid 10001 app && mkdir -p /app/index && chown -R app /app
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "podpak.api:get_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
