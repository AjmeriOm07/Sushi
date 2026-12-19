FROM python:3.11-slim

ENV FASTEMBED_CACHE_PATH=/opt/fastembed_cache \
    OLLAMA_BASE_URL=http://ollama:11434 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements-prod.txt .
RUN pip install --no-cache-dir -r requirements-prod.txt \
    && python -c "from fastembed import SparseTextEmbedding, TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5'); SparseTextEmbedding(model_name='Qdrant/bm25')"

COPY . .

EXPOSE 10000

CMD ["sh", "-c", "uvicorn app.sushi_server:app --host 0.0.0.0 --port ${PORT:-10000}"]
