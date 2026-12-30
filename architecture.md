# SmartMove AI — Architecture

## Overview

SmartMove AI is a document intelligence platform built as a Python 3.14 monorepo. It exposes a FastAPI REST API backed by a LangChain ReAct agent, a ChromaDB (cloud) vector store, Redis-based caching and rate-limiting, and a multi-format document ingestion pipeline.

```
┌──────────────────────────────────────────────────────────────────┐
│                        External Clients                          │
│           curl / HTTP / Python SDK → HTTP :8000                  │
└──────────────────────────┬───────────────────────────────────────┘
                           │
┌──────────────────────────▼───────────────────────────────────────┐
│                   FastAPI (backend/run.py)                       │
│                                                                  │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │                  backend/app/main.py                      │   │
│  │  CORS middleware                                          │   │
│  │  Routers:                                                 │   │
│  │    GET  /                  → health check                 │   │
│  │    GET  /robots.txt        → robots exclusion             │   │
│  │    POST /api/v1/agent      → agent (cached + rate-limited)│   │
│  │    POST /api/v1/agent/stream → SSE stream (rate-limited)  │   │
│  │    POST /api/documents/chat → document chat               │   │
│  └───────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐   │
│  │ core/cache.py│  │core/rate_   │  │ core/config.py       │   │
│  │ Redis cache  │  │ limit.py    │  │ pydantic-settings    │   │
│  │ decorator    │  │ sliding-    │  │ from .env            │   │
│  │ per-request  │  │ window      │  │                      │   │
│  │ connection   │  │ 60 req/min  │  │                      │   │
│  └──────────────┘  └──────────────┘  └──────────────────────┘   │
│                                                                  │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │              chains/__init__.py                           │   │
│  │  create_chat_agent_chain() → SmartMoveAgent              │   │
│  │  create_streaming_agent_chain() → SmartMoveAgent         │   │
│  └───────────────────────────────────────────────────────────┘   │
└──────────────────────────┬───────────────────────────────────────┘
                           │
┌──────────────────────────▼───────────────────────────────────────┐
│                    src/ (AI & Document Core)                     │
│                                                                  │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │               src/ai_agent/                               │   │
│  │                                                           │   │
│  │  agent.py — SmartMoveAgent                                │   │
│  │    └── Wraps LangChain create_agent() (1.x API)           │   │
│  │    └── Tools: Search Documents, Add Document              │   │
│  │    └── process_query() / aexecute_stream()                │   │
│  │                                                           │   │
│  │  tools.py — Standalone Tool factories                     │   │
│  │    └── search_documents_tool()                            │   │
│  │    └── add_document_tool()                                │   │
│  │    └── list_documents_tool()                              │   │
│  │    └── get_default_tools()                                │   │
│  │                                                           │   │
│  │  document_analyzer.py — DocumentAnalyzer                  │   │
│  │    └── LLM-powered: classify, summarize, extract_entities │   │
│  │    └── Regex-powered: extract_structured (via detailed)   │   │
│  │    └── full_analysis() combines both                      │   │
│  └───────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │           src/langchain_components/                       │   │
│  │                                                           │   │
│  │  llm.py — LLM Router (with tenacity retry)                │   │
│  │    └── "gpt"/"o1"/"o3"  → ChatOpenAI                     │   │
│  │    └── "claude"          → ChatAnthropic                  │   │
│  │    └── else              → ChatOllama                     │   │
│  │                                                           │   │
│  │  embeddings.py — Embedding Router (with OOM guard)        │   │
│  │    └── "text-embedding"  → OpenAIEmbeddings               │   │
│  │    └── else              → HuggingFaceEmbeddings          │   │
│  │    └── Checks /proc/meminfo before loading local model    │   │
│  │                                                           │   │
│  │  vector_store.py — ChromaDB CloudClient wrapper           │   │
│  │    └── add_documents, similarity_search,                  │   │
│  │    └── token_limited_similarity_search,                   │   │
│  │    └── llm_enhanced_similarity_search (re-rank via LLM)   │   │
│  └───────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │         src/document_processing/                          │   │
│  │                                                           │   │
│  │  smart_document_processor.py                              │   │
│  │    └── Handler dispatch by file extension                 │   │
│  │    └── PDF → PyPDFReader (page-level)                     │   │
│  │    └── CSV → csv.DictReader (row-level)                   │   │
│  │    └── XLSX → openpyxl (sheet-level)                      │   │
│  │    └── DOCX → python-docx (paragraph-level)               │   │
│  │    └── TXT/MD/JSON → chunked text                         │   │
│  │    └── PNG/JPG/TIFF/BMP → pytesseract OCR                 │   │
│  │    └── S3 batch processing with metrics tracking          │   │
│  │                                                           │   │
│  │  detailed_analysis.py — Regex extraction                  │   │
│  │    └── Amounts, dates, PO numbers, suppliers              │   │
│  │    └── Custom pattern support                             │   │
│  │    └── Markdown/JSON report generation                    │   │
│  │                                                           │   │
│  │  process_documents.py — FastAPI /documents router         │   │
│  │    └── POST /api/documents/chat                           │   │
│  └───────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │            src/knowledge_base/                            │   │
│  │                                                           │   │
│  │  document_loader.py — S3 + local file loading             │   │
│  │    └── tenacity retry wrapper on s3.get_object            │   │
│  │    └── load_documents() / load_and_analyze()              │   │
│  │                                                           │   │
│  │  document_indexer.py — Batch indexer w/ analysis          │   │
│  │    └── index_file() / index_from_s3()                     │   │
│  │    └── Enriches metadata with regex extraction            │   │
│  │    └── Returns IndexRecord per file                       │   │
│  │                                                           │   │
│  │  knowledge_base_manager.py — High-level CRUD              │   │
│  │    └── add_documents, add_from_s3, add_from_local         │   │
│  │    └── search, list_documents, delete_document            │   │
│  └───────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ┌───────────────────────────────────────────────────────────┐   │
│  │               src/cli.py                                  │   │
│  │  argparse CLI for ingest and ingest-s3 subcommands        │   │
│  │  Usage: python -m src.cli ingest <path> [--analyze]       │   │
│  │         python -m src.cli ingest-s3 <bucket> [--prefix]   │   │
│  └───────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────┘
                           │
┌──────────────────────────▼───────────────────────────────────────┐
│                     External Services                            │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐   │
│  │ ChromaDB     │  │ Redis        │  │ LLM Providers        │   │
│  │ (Cloud)      │  │ (cache +     │  │ ┌─ OpenAI            │   │
│  │ Vector store │  │  rate-limit) │  │ ├─ Anthropic         │   │
│  │              │  │              │  │ └─ Ollama (local)    │   │
│  └──────────────┘  └──────────────┘  └──────────────────────┘   │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐                              │
│  │ S3 (boto3)   │  │ HuggingFace  │                              │
│  │ Document     │  │ Embeddings   │                              │
│  │ source       │  │ (local)      │                              │
│  └──────────────┘  └──────────────┘                              │
└──────────────────────────────────────────────────────────────────┘
```

## Request Lifecycle

### Agent Query (POST /api/v1/agent)

```
Client
  │ POST /api/v1/agent {"query": "..."}
  ▼
RateLimiter (Redis sliding-window, 60 req/min per IP)
  │
  ▼
cache_response decorator (Redis key: SHA256(func+args), TTL: 30s)
  │
  ▼
create_chat_agent_chain() → SmartMoveAgent
  │
  ├─► get_llm() → ChatOpenAI / ChatAnthropic / ChatOllama
  ├─► VectorStore(ChromaDB CloudClient)
  │      └─ Tools: Search Documents, Add Document
  │
  ▼
SmartMoveAgent.process_query()
  └─► create_agent(model, tools, system_prompt)
       └─► agent.ainvoke({"messages": [HumanMessage(query)]})
            │
            ├─► LLM generates response
            └─► Optionally calls tools:
                  ├─► search_documents → VectorStore.similarity_search
                  │    └─► llm_enhanced_similarity_search (re-rank)
                  └─► add_document → VectorStore.add_documents
                        └─► ChromaDB CloudClient._collection.add()
```

### Streaming Agent (POST /api/v1/agent/stream)

Same flow, but creates a **new LLM instance** with `streaming=True` and yields SSE events via `aexecute_stream()` → `agent.astream(stream_mode="messages")`.

### Document Ingestion

```
CLI (make ingest) or Python API
  │
  ▼
SmartDocumentProcessor.process_local_file() / process_from_s3()
  │
  ├─► Detect handler by file extension
  ├─► Parse file (PyPDF, csv, openpyxl, python-docx, pytesseract, etc.)
  ├─► Chunk text (overlapping chunks, default 4000 chars / 200 overlap)
  │
  ▼
DocumentIndexer.index_file() (optional --analyze flag)
  │
  ├─► detailed_analysis.analyze_document() → regex extraction
  │    └─► Enriches metadata: amounts, dates, PO numbers, suppliers
  │
  ▼
VectorStore.add_documents()
  │
  ├─► Clean text, enforce metadata size limit (40KB)
  ├─► Hash content → MD5 document ID
  ├─► Embed via get_embeddings() → OpenAI / HuggingFace
  └─► ChromaDB CloudClient._collection.add(ids, documents, metadatas)
```

## Layer Diagram

```
┌─────────────────────────────────────┐
│           API Layer                 │
│  FastAPI routes + middleware        │
│  backend/app/api/v1/agent.py       │
│  backend/app/core/cache.py         │
│  backend/app/core/rate_limit.py    │
│  backend/app/core/config.py        │
├─────────────────────────────────────┤
│         Agent Layer                │
│  SmartMoveAgent + DocumentAnalyzer │
│  src/ai_agent/agent.py             │
│  src/ai_agent/document_analyzer.py │
│  src/ai_agent/tools.py             │
├─────────────────────────────────────┤
│      LangChain Components          │
│  LLM, Embeddings, VectorStore      │
│  src/langchain_components/*.py     │
├─────────────────────────────────────┤
│     Document Processing            │
│  Parsing, Analysis, Indexing       │
│  src/document_processing/*.py      │
│  src/knowledge_base/*.py           │
├─────────────────────────────────────┤
│       External Services            │
│  ChromaDB Cloud, Redis, S3, LLMs   │
└─────────────────────────────────────┘
```

## Key Design Decisions

- **LLM routing** — Model name conventions determine the provider; no hardcoded provider config per environment.
- **ChromaDB Cloud** — Uses `CloudClient()` with API key/tenant/database instead of a local HTTP client.
- **Redis per-request connections** — Both cache and rate-limiter create a new `Redis()` instance per request (no pooling).
- **Streaming** — Creates a separate LLM instance with `streaming=True` rather than reusing the main agent's LLM.
- **Dual text storage** — VectorStore stores text in both ChromaDB's document field and `metadatas["text"]` for retrieval.
- **OOM guard** — Local HuggingFace embeddings check `/proc/meminfo` before loading and provide clear remediation instructions.

## Deployment

- **Docker** — `Dockerfile` uses `python:3.14-slim` with `pipenv --system --deploy` and runs uvicorn.
- **Render** — `render.yaml` defines a web service (Docker) and a managed Redis instance. Required env vars: `CHROMA_API_KEY`, `CHROMA_TENANT`, `CHROMA_DATABASE`, `OPENAI_API_KEY`.
