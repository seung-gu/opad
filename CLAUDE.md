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

## 코드 리뷰

diff만 보고 리뷰하지 않는다. 먼저 이 프로젝트의 구조를 여러 방향에서 파악하고, 그 위에서 이 프로젝트에 필요한 것만 짚는다.

**먼저 파악할 것**
1. 입구: 바뀐 코드를 누가 부르나 (웹, 앱, MCP, 워커). 지금 실제로 부르는 곳이 있나
2. 흐름: 들어온 값이 어디에 저장되고, 나중에 어디서 읽히나 (사전, 화면, 워커)
3. 규칙의 자리: 모든 입구에 걸려야 하는 규칙은 서비스나 도메인에, 한 입구에만 걸리는 규칙은 그 입구에 둔다. 예: MCP는 서비스를 바로 부르므로 API 요청 모델의 검사를 거치지 않는다
4. 정해 둔 설계: `docs/ARCHITECTURE.md`, `docs/REFERENCE.md`, `.claude/plans/`, 관련 이슈. 일부러 그렇게 만든 것은 문제로 짚지 않는다
5. 다른 티켓의 일: 이미 다른 티켓에 있는 일은 이 변경의 문제로 올리지 않는다

**짚는 것**
1. 이 프로젝트에서 실제로 생기는 버그. 어떤 값이 어느 입구로 들어와 무엇이 틀어지는지 적을 수 있어야 한다
2. 필요한데 빠진 것. 이 변경이 맡은 범위인데 빠진 연결, 테스트, 문서

**짚지 않는 것**
- 일반론. "검사를 더 하면 안전하다" 같은 모범 사례는, 이 프로젝트에서 문제가 되는 근거가 있을 때만 짚는다
- 부르는 곳이 없거나 생길 수 없는 경우를 막는 방어 코드
- 원래 있던 문제. 짚더라도 따로 한 줄로만 적는다

**리뷰 결과를 받는 쪽**
리뷰가 붙인 등급(important 등)을 그대로 믿지 않는다. 위 1~5로 다시 확인하고, 남은 것만 사용자에게 올린다.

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
- MongoDB: `articles`, `vocabulary_cards`, `vocabulary_occurrences`, `users` collections
- Redis: Job queue (`opad:jobs`), job status (`opad:job:{id}`)
