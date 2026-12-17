  파일: test_cases.py
  역할: 테스트 데이터 모음. 독일어(189건)/영어 테스트 케이스 (문장, 단어, 기대 lemma, 기대 related_words, 카테고리) 형식
  ────────────────────────────────────────
  파일: test_reduced_prompt.py
  역할: 1단계 reduced 프롬프트 정확도 테스트. lemma + related_words 추출 성능 측정
  ────────────────────────────────────────
  파일: test_definition_selection.py
  역할: [deprecated — benchmark_entry_selection.py로 대체됨]
    2단계 LLM definition 선택 prompt 비교. entries[0]의 senses만 대상으로 tag 기반 vs LLM 기반 정확도 비교.
    이슈 #92에서 전체 entries를 대상으로 하는 benchmark_entry_selection.py로 발전됨
  ────────────────────────────────────────
  파일: benchmark_entry_selection.py
  역할: 2단계 entry+sense+subsense 선택 벤치마크 (이슈 #92).
    Free Dictionary API의 전체 entries를 X.Y.Z(entry.sense.subsense) 포맷으로 LLM에게 제시하고,
    별도 grading agent(Claude Sonnet)가 선택 정확도를 채점. 96.2% 정확도 달성.
    Usage: PYTHONPATH=server uv run python scripts/benchmark_entry_selection.py
           PYTHONPATH=server uv run python scripts/benchmark_entry_selection.py --language German --limit 10
  ────────────────────────────────────────
  파일: benchmark_sense_selection.py
  역할: 2단계 sense 선택 벤치마크 (이슈 #246). 단어장이 sense(entry.sense) 단위로 묶을 때 LLM이 맞는 sense를 고르는지 확인.
    뜻이 여럿인 독일어 10개·영어 3개 단어의 문장 56개에 정답 sense를 붙여 두고, 실제 사전 API와 운영 모델로 select_best_sense를 불러 비교.
    정답률, 같은 sense 문장이 다른 sense로 간 경우, LLM 실패로 기본값을 쓴 횟수를 보여 줌. 사전 내용이 바뀌어 정답 번호가 틀어지면 알림.
    Usage: PYTHONPATH=server uv run python scripts/benchmark_sense_selection.py
  ────────────────────────────────────────
  파일: test_dictionary_agent.py
  역할: Agent 방식 벤치마크. LLM이 tool use로 사전 API를 직접 호출하는 접근법 테스트. 여러 모델(gemini/gpt/haiku) 비교, 로그 파일 생성. 이슈 #81 코멘트의
    벤치마크 결과가 이 스크립트에서 나온 것
  ────────────────────────────────────────
  파일: test_hybrid_dictionary.py
  역할: 하이브리드 조회 E2E 테스트. MongoDB에서 실제 vocabulary 데이터를 가져와서 reduced LLM → API → full fallback 전체 파이프라인 동작 확인
  ────────────────────────────────────────
  파일: test_token_usage.py
  역할: 토큰 사용량 추적 테스트. call_llm_with_tracking() 유틸이 prompt/completion 토큰을 제대로 기록하는지 확인하는 간단한 스크립트
  ────────────────────────────────────────
  파일: migrate_saved_words.py
  역할: 단어장 옮겨 적기 (이슈 #284). 카드(vocabulary_cards)와 나온 곳(vocabulary_occurrences)을 저장한 단어(saved_words) 한 컬렉션으로 옮김.
    나온 곳 하나가 저장한 단어 한 줄이 됨. 옛 두 컬렉션은 읽기만 하고 그대로 둠. 같은 자리(사용자, 기사, span)에 둘 이상이면 가장 최근 것만 옮김.
    새 API를 배포한 직후에 한 번 돌림. 다시 돌리면 그사이 지운 단어가 되살아남.
    Usage: PYTHONPATH=server uv run python scripts/migrate_saved_words.py --dry-run
           PYTHONPATH=server uv run python scripts/migrate_saved_words.py
  ────────────────────────────────────────
  파일: migrate_users_to_workos.py
  역할: 사용자를 WorkOS로 옮기기. users의 사용자마다 같은 이메일의 WorkOS 사용자를 찾거나 만들고(이름 그대로, 이메일 미인증),
    기사·저장한 단어·토큰 사용량의 user_id를 OPAD id에서 WorkOS 사용자 id로 바꿈. users는 읽기만 함.
    WorkOS 로그인을 쓰는 API를 배포한 직후에 한 번 돌림. 다시 돌려도 같은 WorkOS 사용자를 찾고 바꿀 것이 없음.
    확인이 끝나면 users 컬렉션과 이 스크립트를 지움. WORKOS_API_KEY, MONGO_URL이 필요함.
    Usage: PYTHONPATH=server uv run python scripts/migrate_users_to_workos.py --dry-run
           PYTHONPATH=server uv run python scripts/migrate_users_to_workos.py
  ────────────────────────────────────────
  요약하면 dictionary 서비스의 각 단계를 독립적으로 검증하는 구조:
  - test_reduced_prompt → 1단계 (lemma 추출)
  - benchmark_entry_selection → 2단계 (entry+sense+subsense 선택, X.Y.Z 포맷)
  - benchmark_sense_selection → 2단계 (단어장 카드 단위인 sense를 맞게 고르는지, 정답 비교)
  - test_hybrid_dictionary → 전체 파이프라인
  - test_dictionary_agent → 대안 아키텍처 비교
  - test_token_usage → 인프라 유틸 검증
