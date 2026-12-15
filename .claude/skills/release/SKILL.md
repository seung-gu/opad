---
name: release
description: OPAD를 main으로 릴리스할 때 읽는다. 지난 릴리스 뒤 바뀐 것으로 다음 버전을 고르고, CHANGELOG와 버전을 올리는 PR, 릴리스 PR(dev → main), 머지 뒤 태그까지. 릴리스, 릴리즈, 버전, 태그, main PR을 말할 때.
---

# 릴리스

릴리스 PR(`dev` → `main`)을 머지하면 Railway가 배포한다. 버전은 네 곳에 같은 값으로 적는다.

| 곳 | 예 |
|---|---|
| 릴리스 PR 제목 | `Release v0.20.0: dev to main` |
| `docs/CHANGELOG.md` | `## v0.20.0 · minor · 2026-12-15` |
| `pyproject.toml`, `client/apps/web/package.json`의 `version` | `0.20.0`. API는 이 값을 `/` 응답과 API 문서에 보여 준다 |
| main 머지 커밋의 태그 | `v0.20.0` |

## 버전 고르기
Semantic Versioning. 코드를 얼마나 바꿨는지가 아니라 사용자가 무엇을 알아채는지로 정한다. 지난 릴리스 뒤 main에 들어갈 PR을 모두 읽고, 그중 가장 높은 레벨을 고른다.

| 레벨 | 언제 |
|---|---|
| major (x.0.0) | 사용자가 뭔가 해야 한다 (다시 로그인, 앱 업데이트 필수). 또는 API가 바뀌어 옛 웹·앱이 돌지 않는다 |
| minor (0.x.0) | 새 기능이 생기거나 화면·동작이 달라진다. 사용자가 할 일은 없다 |
| patch (0.0.x) | 동작은 같은데 고쳐지거나 빨라지거나 가벼워졌다. 동작이 그대로인 내부 정리는 크기와 상관없이 patch |
| 릴리스 안 함 | 문서와 `.claude/`만 바뀌었다 |

윗자리를 올리면 아랫자리는 0이 된다: 0.20.3 → 0.21.0. 한 번 나간 버전은 바꾸지 않는다. 고친 것은 새 번호로 낸다.

## 순서
1. 지난 릴리스와 들어갈 PR을 찾는다
   ```bash
   git fetch origin --tags
   git tag -l 'v*.*.*' --sort=-v:refname | head -1                       # 지난 릴리스
   git log --first-parent --format='%h %s' <지난 태그>..origin/dev | grep 'Merge pull request'
   ```
2. PR을 하나씩 읽고 레벨을 정한다. 문서와 `.claude/`만 바뀌었으면 릴리스가 필요 없다고 알리고 멈춘다
3. 버전, 레벨, 한 줄 이유, CHANGELOG 항목을 사용자에게 보이고 허락을 받는다. 허락 전에는 아무것도 쓰지 않는다
4. 릴리스 준비 PR을 dev로 올린다. 브랜치는 `chore/release-vX.Y.Z`, 커밋은 하나 (`chore: release vX.Y.Z`)
   - `docs/CHANGELOG.md`: 맨 위 항목 위에 새 항목
   - `pyproject.toml`과 `client/apps/web/package.json`의 `version`
   - `uv lock`: lock에도 프로젝트 버전이 있다. 안 하면 `uv sync --locked`가 실패한다
   - API 문서의 버전: `pnpm export:openapi && pnpm generate:types`. 안 하면 CI의 `API types up to date`가 실패한다
5. 준비 PR이 머지되면 릴리스 PR(dev → main)을 올린다. 제목은 `Release vX.Y.Z: dev to main`. 본문 첫머리 `## 버전`에 번호, 레벨, 이유를 쓰고, 그 아래는 들어가는 PR, 배포하면 바뀌는 것, 배포 직후 할 일
6. 릴리스 PR이 머지되면 main의 머지 커밋에 태그를 단다
   ```bash
   git fetch origin
   git tag -a vX.Y.Z -m "<CHANGELOG 항목 첫 줄을 줄인 것>" origin/main
   git push origin vX.Y.Z
   ```
7. 배포가 끝나면 API `/` 응답의 `version`이 새 버전인지 확인한다

`.claude/hooks/check_release_tag.py`는 `git tag v…`를 막는다: 세 자리가 아닐 때, 지난 릴리스보다 높지 않을 때, 태그를 다는 커밋의 CHANGELOG에 항목이 없을 때, `pyproject.toml`이나 웹 `package.json`의 버전이 다를 때.

## CHANGELOG 항목
제목 한 줄, 사용자가 알아챌 변화마다 한 줄. 전과 무엇이 달라졌는지 쓴다. 커밋 해시, 파일 이름, PR 번호는 쓰지 않는다. 날짜는 릴리스하는 날이다.

```
## v0.20.0 · minor · 2026-12-15

- 단어장 카드가 뜻마다가 아니라 사전 항목마다 한 장이 된다.
```
