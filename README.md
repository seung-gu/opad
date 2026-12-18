# OPAD (One Paragraph A Day)

OPAD is an AI-powered system that **transforms** current news articles into personalized educational reading materials for language learners using [crewAI](https://crewai.com).

**How it works:**
- 🔍 **Finding** - Searches for recent news articles on a specified topic
- 📰 **Selecting** - Chooses the best article based on topic relevance, difficulty, and educational value
- ✏️ **Transforming** - Adapts and transforms the selected article to match the target language level and length

## Purpose

OPAD provides language learners with:
- **Current, relevant content**: Real news articles instead of outdated textbook materials
- **Appropriate difficulty**: Content adapted to the learner's proficiency level
- **Complete source attribution**: Original source information preserved
- **Personalized learning**: Materials tailored to specific topics, languages, and levels

## Overview

OPAD uses a **3-service architecture** (Web/API/Worker) with asynchronous job processing:

- **Web (Next.js)**: User interface for generating and viewing articles
- **API (FastAPI)**: REST API for article CRUD operations and job queue management
- **Worker (Python)**: Background job processor that runs CrewAI to generate articles

**Data Storage:**
- **MongoDB**: Article metadata and content storage
- **Redis**: Job queue and status tracking

For detailed architecture documentation, see [ARCHITECTURE.md](./docs/ARCHITECTURE.md).

## Installation & Deployment

### Prerequisites

- Python >=3.10 <3.14
- Node.js >=18
- Docker (for containerized deployment)
- MongoDB and Redis (provided by Railway add-ons or local Docker)

### Local Development (Docker)

1. **Start dependencies** (MongoDB and Redis):
   ```bash
   docker-compose -f docker-compose.local.yml up -d
   ```

2. **Install dependencies**:
   ```bash
   # Python
   pip install uv
   uv pip install -e .

   # Node.js / monorepo
   pnpm install

   # Git hooks (ruff, API type regeneration) — once per clone
   git config --unset core.hooksPath   # only if this clone used the old Husky hook
   uv run pre-commit install
   ```

   > If you make backend API changes under `server/adapter/inbound/api`, regenerate the shared client types with:
   > ```bash
   > pnpm export:openapi
   > pnpm generate:types
   > ```

3. **Set environment variables**:
   ```bash
   export REDIS_URL=redis://localhost:6379
   export MONGO_URL=mongodb://localhost:27017/
   export OPENAI_API_KEY=your-key
   export SERPER_API_KEY=your-key

   # WorkOS sign-in (Required): the Client ID from the WorkOS dashboard → API Keys
   export WORKOS_CLIENT_ID=client_...

   # CORS (Optional, default: "*")
   export CORS_ORIGINS=http://localhost:8000
   ```

4. **Run services** (in separate terminals):
   ```bash
   # API (Terminal 1)
   PYTHONPATH=server uvicorn adapter.inbound.api.main:app --reload --port 8001
   
   # Worker (Terminal 2)
   PYTHONPATH=server uv run python -m adapter.inbound.worker.main
   
   # Web (Terminal 3)
   cd client/apps/web
   API_BASE_URL=http://localhost:8001 npm run dev
   ```

5. **Access**: Open [http://localhost:8000](http://localhost:8000)

For detailed local setup instructions, see [SETUP.md](./docs/SETUP.md).

### Railway Deployment

1. **Create Railway project** with 3 services:
   - `web` (Next.js) - Use `Dockerfile.web`
   - `api` (FastAPI) - Use `Dockerfile.api`
   - `worker` (Python) - Use `Dockerfile.worker`

2. **Add add-ons**:
   - MongoDB add-on (provides `MONGO_URL`)
   - Redis add-on (provides `REDIS_URL`)

3. **Configure environment variables**:
   
   **Web service:**
   ```
   API_BASE_URL=https://${{ api.RAILWAY_PUBLIC_DOMAIN }}
   WORKOS_CLIENT_ID=<WorkOS dashboard → API Keys>
   WORKOS_COOKIE_PASSWORD=<at least 32 random characters>
   NEXT_PUBLIC_WORKOS_REDIRECT_URI=https://${{ web.RAILWAY_PUBLIC_DOMAIN }}/callback
   ```

   **API service:**
   ```
   WORKOS_CLIENT_ID=<WorkOS dashboard → API Keys>
   AUTHKIT_DOMAIN=https://<name>.authkit.app
   BASE_URL=https://<public API address, the one MCP clients connect to>
   WEB_URL=https://${{ web.RAILWAY_PUBLIC_DOMAIN }}
   CORS_ORIGINS=https://${{ web.RAILWAY_PUBLIC_DOMAIN }}
   OPENAI_API_KEY=your-key
   SERPER_API_KEY=your-key
   ```

   **Worker service:**
   ```
   REDIS_URL=${{ api.REDIS_URL }}
   MONGO_URL=${{ api.MONGO_URL }}
   OPENAI_API_KEY=your-key
   SERPER_API_KEY=your-key
   ```

4. **Deploy**: Railway automatically builds and deploys from your repository

For detailed Railway deployment instructions, see [SETUP.md](./docs/SETUP.md).

## API Type Generation

This project uses an automated pipeline to generate TypeScript types from the FastAPI OpenAPI schema. All generation tools and artifacts are grouped in the `client/libs/api-types/` directory to maintain domain separation.

For detailed information on the pipeline architecture, see the **[API Types README](./client/libs/api-types/README.md)**.

### How It Works

1. **Export OpenAPI Schema**: The `sync_from_backend.py` script introspects the FastAPI application and exports the OpenAPI specification:
   ```bash
   pnpm export:openapi
   ```
   Generates: `client/libs/api-types/openapi.json`

2. **Generate TypeScript Types**: openapi-typescript converts the OpenAPI schema to TypeScript:
   ```bash
   pnpm generate:types
   ```
   Generates: `client/libs/api-types/api.generated.ts`

3. **Wrap Generated Types (Domain Models)**: We create domain-specific wrapper types (e.g., `Article`, `VocabularyCard`) based on the raw generated types (e.g., `ArticleResponse`, `VocabularyCardResponse`). This allows us to safely handle API nullability and maintain backward compatibility for frontend-specific Enums:
   ```typescript
   // Example from client/libs/types/article.ts
   import type { components } from '../api-types/api.generated';

   export type Article = components['schemas']['ArticleResponse'];
   
   ```

### Automatic Type Regeneration

A **pre-commit hook** (`.pre-commit-config.yaml`, installed with `uv run pre-commit install`) regenerates types when you modify API contracts:

```bash
# Triggered when modifying any of these files:
server/adapter/inbound/api/main.py
server/adapter/inbound/api/error.py
server/adapter/inbound/api/security.py
server/adapter/inbound/api/models/*.py
server/adapter/inbound/api/routes/*.py
server/adapter/inbound/api/dependencies.py
```

The hook runs:
```bash
pnpm export:openapi && pnpm generate:types
```

If the generated files change, the commit stops. Stage them with `git add` and commit again.

CI (`.github/workflows/ci.yml`) runs the same regeneration on every pull request and fails if the committed files are stale, so a clone without the hook is still caught.

### Manual Type Generation

Regenerate types at any time:
```bash
# Step 1: Export OpenAPI schema to JSON
pnpm export:openapi

# Step 2: Generate TypeScript types from the schema
pnpm generate:types

# Both steps together
pnpm export:openapi && pnpm generate:types
```

### Type Validation

Both web and mobile packages validate types during build:
```bash
pnpm --filter @opad/web exec tsc --noEmit
pnpm --filter @opad/mobile exec tsc --noEmit
```

## Contributing

Branch from `dev`. Name the branch `<type>/<issue number>-<short-description>` (e.g. `refactor/225-inbound-ports`). Maintenance without an issue uses `chore/<short-description>`, and docs without an issue use `docs/<short-description>`. Use lowercase letters, digits, `.`, `_`, `-` only.

| type | When |
| --- | --- |
| `feat` | Feature issue |
| `fix` | Bug issue |
| `refactor` | Task with the `refactor` label (same behavior, new structure) |
| `docs` | Task with the `documentation` label (no number if there is no issue) |
| `task` | Any other Task (config, infra, observability) |
| `chore` | Small maintenance without an issue (dependencies, config files) |

The PR check `Branch name` enforces this pattern:

```
^(feat|fix|refactor|task)/[0-9]+-[a-z0-9._-]+$|^(docs|chore)/[a-z0-9._-]+$
```

History is semi-linear: every PR starts from the tip of its target and closes with one merge commit.

| Target | How a PR gets in | Enforced by |
| --- | --- | --- |
| `dev` | Rebase the branch onto the tip of `dev`, then merge commit | Ruleset `dev` (merge commit only, branch must be up to date), PR check `No merge commits` |
| `main` | Merge commit, from `dev` only | Ruleset `main` (merge commit only), PR check `Branch name` |

- `No merge commits`: a PR branch to `dev` must not contain merge commits. Bring in `dev` with `git rebase origin/dev` and a force push (or "Update with rebase"), not with a merge.
- A PR to `main` from any branch other than `dev` fails `Branch name`.

## Documentation

- **[ARCHITECTURE.md](./docs/ARCHITECTURE.md)**: Detailed system architecture and design
- **[SETUP.md](./docs/SETUP.md)**: Comprehensive setup and deployment guide
- **[DEVLOG.md](./docs/DEVLOG.md)**: Development log and milestones
- **[REFERENCE.md](./docs/REFERENCE.md)**: API flow diagrams and reference documentation
- **[CLAUDE.md](./CLAUDE.md)**: AI agent pipeline and development guidelines
- **[CHANGELOG.md](./docs/CHANGELOG.md)**: Release history up to v0.20.0. Later releases: [GitHub Releases](https://github.com/seung-gu/opad/releases)

## License

This project is licensed under the MIT License - see the [LICENSE](./LICENSE) file for details.
