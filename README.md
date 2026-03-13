# Local RAG Manager

A self-hosted, local-first RAG (Retrieval-Augmented Generation) management system
with a Web UI and OpenClaw memory search integration.

## Features

- **Collection-based organization** -- group documents into themed collections
  (legal, projects, personal, etc.)
- **Multi-format document processing** -- PDF, DOCX, PPTX, XLSX, HTML, Markdown,
  CSV, TXT via Docling
- **Hybrid search** -- combines vector similarity (sqlite-vec) with keyword search
  (FTS5) using Reciprocal Rank Fusion
- **Modern Web UI** -- Vue.js dashboard for managing collections, uploading
  documents, and searching
- **OpenClaw integration** -- indexed documents auto-export as markdown for
  OpenClaw's builtin memory search
- **Fully local** -- SQLite database, no external services required (except
  embedding provider: Gemini, Ollama, or OpenAI)
- **Zero authentication** -- designed for local, personal use

## Quick Start

### Prerequisites

- Python 3.12+
- Pipenv
- Node.js 18+ (for frontend)
- Google Gemini API key (default) or Ollama for embeddings

### Setup

```bash
# Clone and enter
cd local-rag

# Backend
cp .env.example .env
pipenv install
pipenv install --dev  # for tests

# Frontend
cd frontend && npm install && cd ..

# Run backend
PYTHONPATH=src pipenv run uvicorn main:app --host 0.0.0.0 --port 8090

# Run frontend (separate terminal)
cd frontend && npm run dev
```

Visit http://localhost:5173 for the Web UI.

### Docker

```bash
cp .env.example .env
docker compose up -d
```

Visit http://localhost:8090.

### OpenClaw Integration

```bash
# Install mcporter (MCP CLI)
npm install -g mcporter

# Verify it works
mcporter list local-rag --schema
mcporter call local-rag.search_rag query="your question" k=5
```

See [docs/openclaw-integration.md](docs/openclaw-integration.md) for details.

## Configuration

All configuration via environment variables. See `.env.example`.

| Variable | Default | Description |
|----------|---------|-------------|
| DATABASE_PATH | ~/.local-rag/data/local_rag.sqlite | SQLite database path |
| EMBEDDING_PROVIDER | gemini | gemini, ollama, openai, openai_compatible |
| EMBEDDING_MODEL | gemini-embedding-001 | Embedding model name |
| GOOGLE_API_KEY | | Google API key (for gemini provider) |
| OLLAMA_HOST | http://localhost:11434 | Ollama server URL |
| API_HOST | 0.0.0.0 | API bind address |
| API_PORT | 8090 | API port |
| LOG_LEVEL | INFO | DEBUG, INFO, WARNING, ERROR |
| ENVIRONMENT | dev | dev, test, prod |

## Testing

```bash
PYTHONPATH=src pipenv run pytest -v
```

## Documentation

- [Architecture](docs/architecture.md)
- [API Reference](docs/api-reference.md)
- [OpenClaw Integration](docs/openclaw-integration.md)
