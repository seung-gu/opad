# Changelog

릴리스마다 사용자가 알아챌 변화를 새것부터 적는다. 릴리스 PR(dev → main)을 머지하면 배포된다.

- **major**: 사용자가 뭔가 해야 한다 (다시 로그인, 앱 업데이트 필수). 또는 옛 웹·앱이 새 API와 돌지 않는다
- **minor**: 새 기능이 생기거나 화면·동작이 달라진다. 사용자가 할 일은 없다
- **patch**: 동작은 같은데 고쳐지거나 빨라지거나 가벼워졌다

0.18.0까지는 [Keep a Changelog](https://keepachangelog.com/en/1.0.0/) 형식으로 적었다. v0.19.0은 태그만 있고 항목이 없다.

## v0.20.0 · minor · 2026-12-15

- 단어장 카드가 뜻마다가 아니라 사전 항목마다 한 장이 되고, 카드에 그 단어를 만난 문장이 남는다.
- 카드는 문장에서 만난 뜻만 보여 주고, 나머지 뜻은 "Other senses"를 눌러 펼친다.
- 사전 팝업과 카드에 Wiktionary 출처와 라이선스가 작게 표시된다.
- 기사에서 저장한 단어를 다시 누르면 사전을 새로 찾지 않고 저장해 둔 내용을 바로 보여 준다.
- 카드 예문은 같은 문장과 뜻을 한 번만 보여 준다.

## [0.18.0] - 2026-02-23

### Added
- `Vocabulary.create()` factory method for consistent vocabulary object creation (mirrors Article.create pattern)
- `Vocabulary.check_ownership()` domain method for permission-based access control
- `PermissionDeniedError` exception for ownership validation failures
- Interactive hexagonal architecture diagram (GitHub Pages) with clickable modules for data flow visualization
- `article_submission_service.py` - dedicated service for article submission handling, separating concerns from article generation
- Aggregate query support in `VocabularyRepository` port: `count_by_lemma()` and `find_lemmas()` methods

### Changed
- Removed thin `vocabulary_service.py` layer - routes now directly use domain models and repositories (simplified architecture)
- `src/api/routes/vocabulary.py` refactored to directly compose `Vocabulary.create()` with repository operations instead of delegating to service
- `VocabularyRepository` port now handles both CRUD and aggregate queries (consolidated interface)
- `article_generation_service.py` split into two focused services: `article_submission_service.py` (submission only) and `article_generation_service.py` (generation only)
- Updated architecture documentation to reflect vocabulary_service removal and service layer reorganization
- Removed obsolete `VocabularyPort` - aggregate queries now part of `VocabularyRepository` protocol
- Interactive architecture diagram link added to ARCHITECTURE.md pointing to GitHub Pages
- ARCHITECTURE.md updated to document port-level exception handling (LLMTimeoutError, LLMRateLimitError, LLMAuthError)

### Removed
- `src/services/vocabulary_service.py` - thin service layer eliminated in favor of direct domain + repository composition
- `src/port/vocabulary.py` - redundant port consolidated into `VocabularyRepository`
- Unused diagram files: `service_diagram.drawio`, `service_diagram_layers.drawio`

### Fixed
- REFERENCE.md stale references: updated `VocabularyPort` → `VocabularyRepository`, corrected service split documentation

## [0.9.0] - 2026-02-02

### Added
- Centralized CSS variable theming system in `globals.css` for consistent design across all components
- Semantic color groups: vocab, system, danger, accent, warn for standardized component styling
- Reusable button classes (btn-primary, btn-outline) with modifier support for consistent button styling
- Enhanced `styleHelpers.ts` to use CSS variables for CEFR level colors (A1-C2 range)
- Improved ArticleStatusBadge component documentation

### Changed
- Removed duplicate CSS variables (accent2, accent3, mid) in favor of centralized semantic system
- Fixed Tailwind configuration duplication across component configs
- Updated 22+ component files to use centralized CSS variables for consistent theming
- Refactored color system for improved maintainability and type safety

## [0.8.1] - 2026-02-01

### Fixed
- CrewAI template variable error: ensure `vocabulary_list` is always set with default empty string to avoid "Missing required template variable" errors during article generation
- Correct parameter type in GET function for article usage API endpoint

## [0.8.0] - 2026-01-31

### Added
**Phase 1: LLM Abstraction Layer**
- LiteLLM integration for provider-agnostic LLM calls supporting OpenAI, Anthropic, and Google
- `call_llm_with_tracking()` function with automatic cost calculation using LiteLLM's completion_cost()
- TokenUsageStats dataclass for tracking token consumption and associated costs
- `parse_json_from_content()` utility for flexible JSON extraction from LLM responses
- `get_llm_error_response()` function for consistent error handling across LLM operations
- Support for multiple LLM providers: OpenAI (gpt-4.1-mini, gpt-4.1), Anthropic (claude-4.5-sonnet), Google (gemini-2.0-flash)

**Phase 2: MongoDB Storage Layer**
- token_usage collection in MongoDB for persisting token usage records
- `save_token_usage()` function to persist token usage records with user and operation tracking
- `get_user_token_summary()` function with MongoDB aggregation pipeline for:
  - Total tokens consumed and associated costs
  - Breakdown by operation type (dictionary_search, article_generation, etc.)
  - Daily usage statistics for trend analysis
- `get_article_token_usage()` function for article-specific token consumption queries
- 4 MongoDB indexes for optimized token usage queries:
  - Compound index on (user_id, created_at) for user-specific queries
  - Sparse index on article_id for article-specific lookups
  - Index on created_at for time-based range queries
  - Compound index on (operation, created_at) for operation analysis
- Index conflict resolution helpers (_create_index_safe, _resolve_index_conflict) for safe schema migrations

**Phase 3: API Endpoints**
- Token usage tracking API: automatic token consumption logging on dictionary search operations
- New endpoint: `GET /usage/me` - retrieve user's token usage summary with daily and operation breakdown
- New endpoint: `GET /usage/articles/{article_id}` - query token usage records for specific articles
- TokenUsageSummary model with daily usage breakdown and operation-specific metrics
- TokenUsageRecord model for detailed token consumption per operation
- OperationUsage and DailyUsage models for granular usage analytics
- New route module: `src/api/routes/usage.py` for token usage endpoints
- Comprehensive test coverage for token usage API endpoints in `src/api/tests/test_usage_routes.py`
- Unit tests for token usage utilities in `src/utils/tests/test_token_usage.py`

**Phase 4: Dictionary Integration**
- `src/api/routes/dictionary.py` - Token usage tracking on dictionary search operations
- Token usage saved with word and language metadata for analytics

**Phase 5: Article Generation (Worker/CrewAI)**
- `src/utils/token_usage.py` - Token usage utilities with LiteLLM cost calculation
  - `calculate_cost()`: Calculate LLM costs using LiteLLM's pricing database
  - `save_crew_token_usage()`: Save per-agent token usage to MongoDB with model information
- `src/crew/main.py` - Added `CrewResult` wrapper class with `get_agent_usage()` method
- `src/worker/processor.py` - Integrated token tracking after CrewAI execution using native CrewAI metrics
- Per-agent token usage tracking for all CrewAI agents during article generation

**Phase 6: Frontend Dashboard**
- `src/web/app/usage/page.tsx` - Token usage dashboard with period selector (7/30/90/365 days)
- `src/web/components/UsageSummary.tsx` - Reusable component for displaying token usage statistics
- `src/web/types/usage.ts` - TypeScript types (TokenUsageRecord, TokenUsageSummary, OperationUsage, DailyUsage)
- Token usage display on article detail page showing per-operation costs
- Agent name display (Article Search, Article Selection, Article Rewrite)

**Development Infrastructure**
- `.claude/hooks/check-complexity.sh` - Automatic radon complexity checker for Python file edits
- Updated `.claude/agents/code-reviewer.md` with complexity guidelines and thresholds

### Changed
- `src/worker/processor.py` - Simplified token tracking to use CrewAI's native `agent.llm.get_token_usage_summary()`
  - Switched from LiteLLM callbacks to CrewAI's native token tracking (resolves CrewAI callback limitation)
  - Token usage now saved only for authenticated users to optimize database storage
- Token cost calculation refactored to use `litellm.cost_per_token()` which returns TOTAL cost (not per-token rate)
- Added agent name field to CrewAI agents config (`src/crew/config/agents.yaml`) for better operation identification
- `src/web/app/articles/[id]/page.tsx` - Enhanced to display token usage with agent breakdown
- `src/web/components/MarkdownViewer.tsx` - Improved event handling for better performance and stability
- Migrated web linting from ESLint to Biome for faster linting and formatting
- Refactored `src/utils/llm.py` to use LiteLLM for multi-provider LLM support
- Dictionary search endpoint (`POST /dictionary/search`) now records token usage to database
- Enhanced `src/api/models.py` with TokenUsageSummary, TokenUsageRecord, OperationUsage, and DailyUsage data models

### Fixed
- Token tracking stability: Non-fatal error handling ensures token tracking failures don't crash job processing
- Scroll issue when clicking words (caused by controlled details element re-render)
- Details expand state preservation during token usage updates
- Fixed test_processor.py mock locations for correct module path resolution

### Removed
- `src/worker/job_tracker.py` - JobTracker coordinator class (replaced by native CrewAI tracking)
- `src/worker/token_tracker.py` - ArticleGenerationTokenTracker class (replaced by CrewAI built-in tracking)
- `src/worker/tests/test_job_tracker.py`, `test_token_tracker.py` - Tests superseded by token_usage tests
- OpenAI-specific code from `src/utils/llm.py`

## [0.7.1] - 2026-01-30

### Fixed
- Vocabulary button not appearing in article detail view (fixed firstElementChild DOM reference)
- Stale closure issue in MarkdownViewer word click handler (ref-based callback storage for event delegation)
- React DOM mismatch error on content change (key prop pattern for component remount)

### Security
- XSS vulnerability in MarkdownViewer: replaced innerHTML with escapeHtml utility and DOM API methods
- Escaped all user-provided data in HTML attributes (word, lemma, definition, sentence)
- Protected against script injection in vocabulary definitions and word forms

### Changed
- MarkdownViewer key prop pattern: `key={${articleId}-${content.length}}` for forcing remount on content change

## [0.7.0] - 2026-01-29

### Added
- Part of speech (pos) field to vocabulary data model for grammatical classification
- Grammatical gender field support for gendered languages (German, French, Spanish)
- Verb conjugations support (present, past, perfect tense forms) for verbs
- CEFR proficiency level (A1-C2) for vocabulary items to aid language learning progression
- 70 comprehensive tests covering security, functionality, and edge cases for vocabulary endpoints
- Color-coded CEFR level badges in UI (A1=green, B1=yellow, C1=red)
- POS badges and gender display in vocabulary list and article detail views
- Conjugation forms display for verb entries in frontend
- Utility functions: `formatters.ts` (formatDate, formatDateShort, formatDateTime) for consistent date formatting
- Utility functions: `styleHelpers.ts` (getLevelColor, getLevelLabel) for CEFR level styling
- API utility: `parseErrorResponse` in `api.ts` for centralized error handling
- Components: `ErrorAlert` for consistent error messaging across pages
- Components: `EmptyState` for consistent empty state UI patterns
- Hooks: `useAsyncFetch` for simplified async data fetching with loading/error states
- Hooks: `usePagination` for unified pagination logic across list pages
- Hooks: `useStatusPolling` for job status polling with configurable intervals
- Tailwind safelist configuration for CEFR level colors to prevent CSS purging
- Web testing infrastructure: Vitest 4.0.18 with jsdom, @testing-library/react, and @vitest/ui
- Test files for hooks (usePagination, useStatusPolling) and utilities (api, formatters, styleHelpers)
- Coverage thresholds: 80% for lines, functions, branches, and statements
- Conjugations.__bool__() method for truthiness checking of verb conjugation forms
- VocabularyRequest.field_validator for automatic Conjugations-to-dict conversion

### Changed
- Renamed DefineRequest/Response to SearchRequest/SearchResponse for API semantic clarity
- Enhanced VocabularyRequest and VocabularyResponse models with new grammatical fields
- Updated POST /api/dictionary/search to return pos, gender, conjugations, and level fields
- Refactored vocabulary page to use new utility functions and components for improved maintainability
- Refactored articles page to use `usePagination` hook for consistent pagination behavior
- Refactored article detail page to use `useStatusPolling` hook for job status tracking
- Updated all pages to use centralized utility functions and shared components
- Improved code organization with ~420 lines of duplicate code eliminated
- Simplified Conjugations API model handling with `__bool__` method for automatic falsy value detection
- Enhanced VocabularyRequest with field validator for automatic dictionary-to-model conversion

### Fixed
- Fixed regex injection vulnerability in vocabulary search by adding re.escape() to prevent malicious input
- Preserved German noun capitalization by removing inappropriate lemma.lower() call
- Fixed missing fields in get_vocabularies() and get_vocabulary_by_id() return values
- Conjugations type conversion bug in dictionary API for proper verb form handling
- Tailwind CSS purge issue with dynamic CEFR level classes (added safelist configuration)
- Vocabulary POST endpoint path parameter validation bug

## [0.6.0] - 2026-01-28

### Added
- 3 new post-QA agents: version-release-agent, changelog-agent, docs-agent
- Parallel execution workflow for release automation
- Structured agent instructions in `.claude/agents/`
- RESTful API restructuring with clear resource hierarchy
- New endpoint: `GET /articles/{id}/vocabularies` for article-specific vocabularies
- `POST /dictionary/search` with authentication to prevent API abuse
- Pagination support for vocabulary lists (skip, limit parameters)
- Comprehensive tests for vocabulary API endpoints
- TypeScript types: VocabularyCount with count and article_ids fields

### Changed
- Updated CLAUDE.md with new agent pipeline visualization
- Synchronized version across all services to 0.6.0
- `POST /dictionary/define` → `POST /dictionary/search` (semantic clarity)
- `POST /dictionary/vocabularies` → `POST /dictionary/vocabulary` (singular)
- `GET /dictionary/vocabularies` now always returns aggregated data (removed conditional logic)
- Vocabulary page UI: fixed article link positioning using flex-col with mt-auto
- Removed conditional endpoint behavior based on query parameters

### Fixed
- Vocabulary page article links: show only most recent article
- Consistent card height on vocabulary list page
- JSON type mismatch in vocabulary page (VocabularyCount vs VocabularyCount[])

### Removed
- `GET /dictionary/stats` HTML endpoint (duplicate functionality)
- Conditional article_id logic from `/dictionary/vocabularies` endpoint

## [0.2.1] - Previous Release

### Added
- Initial vocabulary management system
- Basic article generation
- User authentication foundation

## [0.1.0] - Project Initialization

### Added
- 3-service architecture (Web/API/Worker)
- MongoDB and Redis integration
- Basic user model
- Article storage structure
