# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## Project Overview

OPAD (One Paragraph A Day) is an AI-powered system that transforms news articles into personalized educational reading materials for language learners using CrewAI.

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

## 작업별 규칙

해당 작업을 시작하기 전에 그 스킬을 먼저 읽는다.
- 이슈(티켓, 에픽)를 만들거나 고칠 때: `ticket` (`.claude/skills/ticket/SKILL.md`)
- 브랜치, 커밋, push, rebase, PR: `git` (`.claude/skills/git/SKILL.md`)
- 릴리스(main으로 가는 PR, 버전, 태그): `release` (`.claude/skills/release/SKILL.md`)
- 코드 리뷰를 돌리거나 결과를 정리할 때: `review` (`.claude/skills/review/SKILL.md`)
- 테스트와 검사를 돌릴 때: `test` (`.claude/skills/test/SKILL.md`)
- 코드 변경에 맞춰 문서를 고칠 때: `docs` (`.claude/skills/docs/SKILL.md`)

## 코드 규칙

- 코드 안의 글(docstring, 주석, CLI 메시지)은 영어로 쓴다
- 주석과 docstring에 이슈 번호를 쓰지 않고 이유를 적는다
- 에이전트의 입출력은 도메인 모델을 그대로 쓴다. 문자열을 손으로 조립한 메시지를 두지 않는다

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
# Dockerfile.api:    uv sync --locked --extra api      (torch from the PyTorch CPU index on Linux)
# Dockerfile.worker: uv sync --locked --extra worker   (both install exactly what uv.lock holds)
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
- MongoDB: `articles`, `saved_words`, `token_usage` collections
- Redis: Job queue (`opad:jobs`), job status (`opad:job:{id}`)
