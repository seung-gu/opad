---
name: release
description: OPAD를 main으로 릴리스할 때 읽는다. 지난 릴리스 뒤 바뀐 것으로 다음 버전을 고르고, 릴리스 PR(dev → main), 머지 뒤 Action이 만드는 GitHub Release와 태그까지. 릴리스, 릴리즈, 버전, 태그, main PR을 말할 때.
---

# 릴리스

릴리스 PR(`dev` → `main`)을 머지하면 Railway가 배포한다. 버전과 변경 내용은 GitHub Release와 그 태그에만 둔다. 릴리스 때 저장소 파일은 고치지 않는다. dev와 main은 PR 없이 push할 수 없어서, 파일을 고치면 PR이 하나 더 생긴다.

| 곳 | 예 |
|---|---|
| 릴리스 PR 제목 | `Release v0.21.0: dev to main` |
| GitHub Release와 태그 | `v0.21.0`, main 머지 커밋에 |
| API `/` 응답의 `version` | 배포된 커밋 앞 7자리 (Railway가 넣는 `RAILWAY_GIT_COMMIT_SHA`) |

`pyproject.toml`의 `version`은 `0.0.0`에 고정이다. 릴리스 버전이 아니다.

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
3. 버전, 레벨, 한 줄 이유, 변경 내용을 사용자에게 보이고 허락을 받는다
4. 릴리스 PR(dev → main)을 올린다. 제목은 `Release vX.Y.Z: dev to main` 그대로 쓴다 (Action이 여기서 버전을 읽는다). 본문 순서:
   - `## 버전`: 번호, 레벨, 이유
   - `## 변경 사항`: 아래 "변경 내용" 형식, 영어로. 머지 뒤 Action이 이 글을 GitHub Release 본문으로 쓴다. 제목 `## 변경 사항`은 Action이 찾는 표시라 그대로 쓴다
   - 들어가는 PR, 배포하면 바뀌는 것, 배포 직후 할 일
5. 릴리스 PR이 머지되면 `.github/workflows/release.yml`이 main 머지 커밋에 GitHub Release와 태그를 만든다
   - PR 제목에서 버전을, 본문 `## 변경 사항`에서 Release 본문을 읽고, 그 아래에 지난 태그 뒤 머지된 PR 목록을 GitHub가 붙인다
   - 제목이 `Release vX.Y.Z: dev to main`이 아니거나, 버전이 지난 태그보다 높지 않거나, `## 변경 사항`이 비었으면 Release를 만들지 않고 실패한다
6. Release가 생겼는지 확인한다 (`gh release view vX.Y.Z`). 배포가 끝나면 API `/` 응답의 `version`이 main 머지 커밋 앞 7자리인지 본다
7. Action이 실패했으면 원인을 고친 뒤 같은 일을 손으로 한다
   ```bash
   git fetch origin --tags
   gh release create vX.Y.Z --target "$(git rev-parse origin/main)" --title vX.Y.Z \
     --notes "$(cat <변경 내용 파일>)" --generate-notes --notes-start-tag <지난 태그>
   ```
   - `--notes-start-tag`가 없으면 GitHub가 지난 Release부터 세어, Release가 없던 태그 뒤로는 PR 목록이 너무 길어진다

손으로 만들 때는 `.claude/hooks/check_release_tag.py`가 `gh release create v…`와 `git tag v…`를 막는다: 세 자리가 아닐 때, 지난 릴리스보다 높지 않을 때.

## 변경 내용
영어로 쓴다. 레벨과 한 줄 이유, 그 아래 사용자가 알아챌 변화마다 한 줄. 전과 무엇이 달라졌는지 쓴다. 커밋 해시, 파일 이름, PR 번호는 쓰지 않는다 (PR 목록은 GitHub가 붙인다).

```
**minor**: Vocabulary cards and the article view work differently.

- One vocabulary card per dictionary entry instead of one per sense. Each card keeps the sentences where you met the word.
```
