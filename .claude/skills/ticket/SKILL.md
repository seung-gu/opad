---
name: ticket
description: OPAD 저장소에서 GitHub 이슈(티켓, 에픽, 하위 티켓)를 만들거나 고칠 때 읽는다. 채울 필드, 에픽과 하위 티켓 방식, 본문에 쓸 내용.
---

# 티켓

## 새 이슈에 채울 것
- 담당자 `seung-gu`, 라벨, 마일스톤
- 프로젝트 OPAD(#7)의 Status와 Iteration. 지금 하는 일이면 현재 스프린트에 넣고, 나중 일이면 어느 스프린트인지 사용자에게 묻는다
- 만든 뒤 값이 들어갔는지 조회해서 확인한다

```bash
gh issue create --assignee seung-gu --label <라벨> --milestone "<마일스톤>" --project OPAD --title "…" --body-file <파일>
gh project item-add 7 --owner seung-gu --url <이슈 주소> --format json --jq .id      # item id
gh project field-list 7 --owner seung-gu --format json                              # Status 선택지 id
gh project item-edit --project-id PVT_kwHOAmh_NM4BM385 --id <item id> \
  --field-id PVTSSF_lAHOAmh_NM4BM385zg8CDlQ --single-select-option-id <Status 선택지 id>
gh project item-edit --project-id PVT_kwHOAmh_NM4BM385 --id <item id> \
  --field-id PVTIF_lAHOAmh_NM4BM385zhqmsDQ --iteration-id <스프린트 id>
```
스프린트 id는 스프린트마다 다르다. GraphQL의 `ProjectV2IterationField.configuration.iterations`로 조회한다.

## 에픽과 하위 티켓
- 에픽: 유형(Type)을 Epic으로 두고, 제목은 `[M6.3] …`처럼 마일스톤만 붙인다
- 하위 티켓: 에픽에 하위 이슈로 연결하고 마일스톤만 정한다. 제목에 `[M6.3]`을 붙이지 않는다

```bash
gh api -X PATCH repos/seung-gu/opad/issues/<번호> -f type=Epic
gh api -X POST repos/seung-gu/opad/issues/<에픽 번호>/sub_issues -F sub_issue_id=<하위 이슈의 .id>   # 번호가 아니라 id
```

## 본문
- 에픽에는 목표, 이유, 사용자가 보는 동작, 진행만 쓴다. 구현 방법은 하위 티켓에 쓴다
- 의존성은 "이게 없으면 시작을 못 한다"가 확인된 것만 적는다
- 본문은 파일로 넣는다: `gh api -X PATCH repos/seung-gu/opad/issues/<번호> -F "body=@<파일>"`

## 티켓을 만들지 않는 경우
- 동작이 바뀌지 않는 단순 리팩터링은 별도 티켓으로 미루지 않고 지금 PR에서 한다
