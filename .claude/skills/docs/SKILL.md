---
name: docs
description: OPAD에서 코드 변경에 맞춰 문서(docs/)를 고칠 때 읽는다. 어떤 변경이면 어느 문서를 고치는지와 쓰는 법.
---

# 문서

## 어느 문서를 고치나
| 바뀐 것 | 문서 |
|---|---|
| API 엔드포인트, 요청과 응답 모양 | `docs/REFERENCE.md` |
| 구조, 데이터 흐름, 저장 구조, 폴더 | `docs/ARCHITECTURE.md` |
| 환경 변수, 실행 명령, 배포 설정 | `docs/SETUP.md` |

## 쓰는 법
- 지금 시스템이 어떤지만 쓴다. 이슈 번호와 바뀐 내력은 쓰지 않는다
- 폴더 구조는 `ls`로 실제 모양을 보고 쓴다
- 흐름이 바뀌면 Mermaid 그림도 같이 고친다
- 웹 컴포넌트나 함수를 새로 만들거나 바꾸면 JSDoc을 단다

## 헥사고날 다이어그램 (`docs/architecture-hexagonal.html`)
- 노드 위치를 마음대로 정하지 않는다. 사용자가 브라우저에서 노드를 끌어 놓고 "Export Positions"로 복사하면, `pbpaste`로 읽어 HTML에 반영한다
