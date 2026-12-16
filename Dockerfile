FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 RAG_DATA_DIR=/var/data TRUST_PROXY=1
WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

# Download the embedding model at build time so the first request is fast
RUN python -c "from chromadb.utils.embedding_functions import DefaultEmbeddingFunction as E; E()(['warm up'])" || true
COPY . .
COPY --from=frontend /build/dist ./frontend/dist
RUN useradd --create-home app && mkdir -p /var/data && chown -R app /var/data /home/app /app
USER app

EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','10000'))"
CMD gunicorn app:app --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 4 --timeout 120
