---
name: git
description: OPAD 저장소에서 git을 쓸 때 읽는다. 브랜치 만들기, 커밋, push, dev 따라잡기(rebase), PR 올리기.
---

# git

## 브랜치
- 이름: `feat|fix|refactor|task/<이슈 번호>-<설명>` 또는 `chore|docs/<설명>`. CI의 `Branch name`이 검사한다
- `dev`에서 `--no-track`으로 만든다. 빼먹으면 upstream이 `origin/dev`가 되어, 동기화 한 번에 dev로 바로 push된다

```bash
git switch --no-track -c <브랜치> origin/dev
```

## 커밋
- 제목: `<종류>(<범위>): <무엇을 바꿨는지>`. 영어로, 소문자로 시작하고 마침표를 찍지 않는다
  - 종류: feat, fix, refactor, chore, ci, docs, test, build
  - 범위는 바뀐 곳(web, api, services, adapters, domain, scripts). 여러 곳에 걸치면 뺀다
  - 예: `feat(web): collapse the other senses on a vocabulary card`
- 본문은 한국어로 쓴다
- 커밋할 때 pre-commit이 `ruff check --fix`, `ruff format`, API 타입 생성을 돌린다. 파일이 바뀌어 커밋이 멈추면 그 파일을 `git add`하고 다시 커밋한다. `--no-verify`로 건너뛰지 않는다

## push
- 첫 push: `git push -u origin <브랜치>`
- 커밋을 고쳐 쓴 뒤(amend, rebase)에는 `git push --force-with-lease`. `--force`는 쓰지 않는다

## dev 따라잡기
PR 브랜치가 dev보다 뒤처지면 merge하지 않고 rebase한다. PR 브랜치 안에는 merge 커밋을 두지 않는다 (CI의 `No merge commits`가 검사한다).

```bash
git fetch origin
git rebase origin/dev
git push --force-with-lease
```

## 머지 방식
| 대상 | 방식 |
|---|---|
| `dev` | rebase한 브랜치를 merge commit으로 |
| `main` | `dev`에서 오는 PR만, merge commit으로 |

## PR
- 제목은 영어로 써도 된다. 본문은 한국어로 `.github/pull_request_template.md`를 채운다
- 이슈가 이 PR로 끝나면 `Closes #`, 남은 일이 있으면 `Refs #`. dev로 머지되면 CI가 `Closes`에 적힌 이슈를 닫는다

## 릴리스 PR (`dev` → `main`)
- `release` 스킬(`.claude/skills/release/SKILL.md`)을 따른다. 버전 고르기, CHANGELOG와 버전을 올리는 PR, 제목 `Release vX.Y.Z: dev to main`, 머지 뒤 태그까지 그 스킬에 있다
