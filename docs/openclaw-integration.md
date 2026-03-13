# OpenClaw Integration Guide

## Overview

The Local RAG system integrates with OpenClaw via **MCP** (Model Context Protocol)
through the `mcporter` CLI. The MCP server exposes three tools that query the
same SQLite database (sqlite-vec + FTS5) as the Web UI -- giving the agent
direct access to hybrid vector + keyword search over your indexed documents.

OpenClaw's existing session memory remains completely untouched.

## How It Works

```
OpenClaw Agent
    |
    | exec: mcporter call local-rag.search_rag
    v
mcporter (MCP CLI)
    |
    | stdio transport
    v
local_rag.mcp_server (Python)
    |
    | direct Python import
    v
HybridQueryEngine -> SQLite (sqlite-vec + FTS5)
    ^
    | same database file
    |
FastAPI backend <-- Web UI
```

The agent calls `mcporter call local-rag.<tool>` via the exec tool. mcporter
spawns the Python MCP server over stdio. The MCP server shares the same core
library and database as the FastAPI backend -- collections and documents
managed via the Web UI are immediately searchable by the agent.

## Available MCP Tools

| Tool | Description |
|------|-------------|
| `search_rag` | Hybrid vector + keyword search across indexed documents |
| `list_rag_collections` | List all available RAG collections with status |
| `get_rag_document_info` | Get metadata and chunk summary for a document |

## Setup

### 1. Install mcporter

```bash
npm install -g mcporter
```

### 2. Register the MCP server

This was already done. The config lives at `~/.mcporter/mcporter.json`:

```json
{
  "mcpServers": {
    "local-rag": {
      "command": "/path/to/virtualenv/bin/python",
      "args": ["-m", "local_rag.mcp_server"],
      "cwd": "/path/to/local-rag",
      "env": {
        "PYTHONPATH": "/path/to/local-rag/src",
        "DATABASE_PATH": "~/.local-rag/data/local_rag.sqlite",
        "EMBEDDING_PROVIDER": "gemini",
        "EMBEDDING_MODEL": "gemini-embedding-001",
        "GOOGLE_API_KEY": "your-key"
      }
    }
  }
}
```

### 3. Verify

```bash
# List available tools
mcporter list local-rag --schema

# Test a search
mcporter call local-rag.search_rag query="your question" k=5

# List collections
mcporter call local-rag.list_rag_collections
```

### 4. Restart OpenClaw

Restart the OpenClaw gateway so the mcporter skill picks up the new server.

## Usage

Once configured, the OpenClaw agent can search your RAG knowledge base directly.
Example prompts:

- "Search my legal documents for NDA clauses"
- "What do my project docs say about the API authentication?"
- "List my RAG collections"

The agent uses the `mcporter` bundled skill to call the tools via exec.

## Reverting

```bash
# Remove the MCP server registration
mcporter config remove local-rag

# Or restore the backup OpenClaw config
cp ~/.openclaw/openclaw.json.backup.pre-local-rag ~/.openclaw/openclaw.json
```

## Troubleshooting

**mcporter skill shows as "missing":**
- Install mcporter: `npm install -g mcporter`

**MCP server won't start:**
- Test directly: `mcporter list local-rag`
- Check the virtualenv python path matches: `pipenv --py` in the local-rag dir
- Ensure `DATABASE_PATH` exists

**Search returns "GOOGLE_API_KEY required":**
- Ensure the env section in `~/.mcporter/mcporter.json` has the API key

**No results returned:**
- Verify collections exist: `mcporter call local-rag.list_rag_collections`
- Verify documents are indexed (status = "indexed") in the Web UI

**Embedding dimension mismatch:**
- Ensure `EMBEDDING_PROVIDER` and `EMBEDDING_MODEL` match the Web UI config
- If you change models, re-index existing documents
