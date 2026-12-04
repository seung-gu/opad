# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## Project Overview

OPAD (One Paragraph A Day) is an AI-powered system that transforms news articles into personalized educational reading materials for language learners using CrewAI.

## Agent Pipeline

**For Advisory/Questioning Intent:**
```
code-suggester
    ↓ Analyzes and suggests improvements
    ↓ When ready to implement → code-modifier
```

**For Direct Code Modification Commands:**
```
code-modifier
    ↓ Modifies code directly
    ↓
code-reviewer
    ↓ Reviews for quality, security, performance
    ↓
unittest-agent
    ↓ Creates test files (test_{filename}.py)
    ↓
qa-agent
    ↓ Runs tests and validates quality
    ↓
    ├─→ version-release-agent (parallel)
    │   └─ Updates version, creates git tag
    │
    ├─→ changelog-agent (parallel)
    │   └─ Updates CHANGELOG.md with changes
    │
    └─→ docs-agent (parallel)
        └─ Updates REFERENCE.md, ARCHITECTURE.md, SETUP.md
```

**Post-QA Agents** (Run in parallel after qa-agent passes):
- **version-release-agent**: Semantic versioning, git tagging, version sync across services
- **changelog-agent**: Automatic CHANGELOG.md updates with categorized changes
- **docs-agent**: Updates API docs, architecture, setup guides, JSDoc comments. NEVER automatically stage, commit, or push files - only update documentation.

See `.claude/agents/` for detailed agent instructions.

## Commands

### Running Services (Local Development)

Start dependencies first:
```bash
docker-compose -f docker-compose.local.yml up -d  # MongoDB + Redis
```

Run in 3 separate terminals:
```bash
# API (FastAPI) - port 8001
PYTHONPATH=server uvicorn adapter.inbound.api.main:app --reload --port 8001

# Worker (CrewAI processor)
PYTHONPATH=server uv run python -m adapter.inbound.worker.main

# Web (Next.js) - port 8000
cd client/apps/web && API_BASE_URL=http://localhost:8001 pnpm dev
```

### Testing

```bash
# Python tests
uv run pytest server/adapter/inbound/api/tests/ -v
uv run pytest server/adapter/inbound/worker/tests/ -v

# With coverage
uv run pytest --cov=server --cov-report=term-missing
```

### Python Dependencies

Dependencies are split by service in `pyproject.toml`:
```bash
# Local development (install all)
uv pip install -e ".[api,worker]"

# Docker (service-specific)
# Dockerfile.api:  pip install -e ".[api]"
# Dockerfile.worker: uv sync --locked --extra worker   (installs exactly what uv.lock holds)
```

### Python Commands

Always use `uv run` for Python commands, never `python3` or `python`.

## Architecture

**3-Service Microservices:**
- **Web** (Next.js, port 8000): UI + API proxies
- **API** (FastAPI, port 8001): REST endpoints, job queue management
- **Worker** (Python): Polls Redis queue, runs CrewAI, saves to MongoDB

**Data Flow:**
1. Web → API: HTTP request
2. API → Redis: RPUSH job to queue
3. Worker → Redis: BLPOP from queue
4. Worker → CrewAI: Process article (2-5 minutes)
5. Worker → MongoDB: Save content, update status
6. Web: Poll `/jobs/{job_id}` for status

**Data Storage:**
- MongoDB: `articles`, `vocabularies`, `users` collections
- Redis: Job queue (`opad:jobs`), job status (`opad:job:{id}`)
