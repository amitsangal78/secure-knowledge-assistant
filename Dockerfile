FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY data/knowledge/documents ./data/knowledge/documents
ENV HF_HOME=/app/.cache/huggingface
RUN pip install --no-cache-dir . \
 && python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

ENV CORPUS_DIR=/app/data/knowledge/documents
EXPOSE 8000
CMD ["uvicorn", "ska.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
