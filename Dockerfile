FROM node:22-slim AS frontend-build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS backend
WORKDIR /app

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    libmagic1 libgomp1 libglib2.0-0 && \
    rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir pipenv

COPY Pipfile Pipfile.lock* ./
RUN pipenv install --deploy --system

COPY src/ ./src/
COPY --from=frontend-build /build/dist ./static/

ENV PYTHONPATH=/app/src
ENV DATABASE_PATH=/data/local_rag.sqlite
ENV API_HOST=0.0.0.0
ENV API_PORT=8090

VOLUME /data

EXPOSE 8090

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8090"]
