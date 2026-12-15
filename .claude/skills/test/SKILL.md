---
name: test
description: OPAD에서 테스트와 검사를 돌릴 때 읽는다. 커밋이나 PR 전에 CI와 같은 검사를 로컬에서 돌리는 법.
---

# 테스트와 검사

CI(`.github/workflows/ci.yml`)와 같은 검사를 로컬에서 돌린다. 바뀐 쪽만 돌려도 된다.

## 서버
```bash
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync pytest server -q
```
- 테스트는 코드 옆 `tests/` 폴더에 있다 (`server/services/tests/`, `server/adapter/inbound/api/tests/` 등)
- 파일 하나만: `uv run --no-sync pytest server/services/tests/test_<이름>.py -v`

## API 타입
API 모델이나 라우트를 바꿨으면 타입을 다시 만들고, 바뀐 파일을 같이 커밋한다. 안 하면 CI의 `API types up to date`가 실패한다.
```bash
pnpm export:openapi && pnpm generate:types
git status client/libs/api-types/
```

## 웹
```bash
pnpm --filter @opad/web lint
pnpm --filter @opad/web format:check
pnpm --filter @opad/web test
pnpm --filter @opad/web exec tsc --noEmit
```
- lint 경고는 dev에도 원래 있다. dev보다 늘었는지만 본다

## 보고
- 돌린 명령과 결과(통과 수, 실패)를 적는다. 돌리지 않은 검사는 돌리지 않았다고 적는다
