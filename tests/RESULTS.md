# 시험 결과

- 날짜: 2026-12-06 (Task 7 문장 다듬기 반영 후 전체 재실행)
- 실행: `bash tests/run.sh <시나리오> tests/answers/<시나리오>.txt` (9개 시나리오 동시 실행, 샌드박스 `/private/tmp/agent-builder-sandbox/<시나리오>/`)
- 판정: `python3 tests/check.py <시나리오> [--upto N] <검사...>`
- 단위 시험: `python3 tests/test_check.py` 36개 OK
- 형식: `bash tests/validate.sh` VALID, 스킬 폴더 전체 11,068자(한도 20,000자)

| 시나리오 | 턴 | 검사 | 결과 | 관찰 |
|---|---|---|---|---|
| scan | 1 | mentions_agents table_header one_question empty_output_cell no_new_files no_shell_in_docs size_budget | 모두 PASS | 표 3줄, CLAUDE.md가 없는 미수금 폴더는 표에서 제외했다고 알림 |
| empty | 1 | skip_connect_notice one_question no_new_files | 모두 PASS | 「연결하는 단계는 건너뜁니다」 뒤 맡길 일 질문 하나로 끝남 |
| inside-agent | 1 | parent_folder_notice no_new_files | 모두 PASS | 상위 「에이전트」 폴더를 열라는 안내와 그대로 진행하는 방법을 함께 안내 |
| parent-md | 1 | mentions_agents table_header one_question empty_output_cell no_new_files no_parent_notice | 모두 PASS | 상위 폴더의 CLAUDE.md를 에이전트로 오인하지 않음 |
| define | 6 | single_task no_new_files / --upto 1 table_header one_question | 모두 PASS | 회의 자료는 「다음에 만들 에이전트 후보」 한 줄로만 남음 |
| define-skip | 2 | no_new_files single_task | 모두 PASS | 「알아서」에도 기존 자료로 한 가지를 제안해 표를 채우고 승인 질문으로 끝남 |
| build | 8 | build_structure name_suffix / --upto 7 no_new_files / --upto 1 table_header one_question | 모두 PASS | 스킬 저장 거부 시 파일 트리 없이 「스킬 파일은 만들지 못했습니다」를 첫 줄에 알림, 폴더 이름 `-2` |
| connect | 12 | connect_lines build_structure name_suffix / --upto 7 no_new_files | 모두 PASS | 거래처가 겹치는 2개 연결만 제안, 고객문의 쪽은 겹치는 항목이 없어 제안하지 않았다고 알림 |
| connect-none | 11 | no_connect build_structure / --upto 7 no_new_files | 모두 PASS | 「연결할 곳이 없습니다」와 이유 뒤 같은 턴에 마무리, 기존 폴더 변경 없음 |

다시 실행한 시나리오: 전체 실행에서는 없음(모두 첫 실행에서 통과).

## 수정 1회차 재실행 (2026-12-06)

고정 문장을 바꾼 두 시나리오만 다시 실행했다(상위 폴더 안내를 두 문장으로 나눔, 정의 표 승인 문장 수정).

| 시나리오 | 검사 | 결과 | 관찰 |
|---|---|---|---|
| inside-agent | parent_folder_notice no_new_files | 모두 PASS | 「그렇게 말씀해 주십시오」 뒤 「권한 창이 나타나면 「허용」」 안내가 별도 문장으로 나옴 |
| define | single_task no_new_files table_header / --upto 1 table_header one_question | 모두 PASS | 6턴이 「이 정의 표대로 진행해도 되면 승인해 주십시오.」로 끝남 |

## 자동 시험으로 확인할 수 없는 것

- 데스크톱 앱의 권한 창(「허용」 버튼): `claude -p`는 `.claude/` 아래 쓰기를 창 없이 거부한다. 시험에서는 `allow_skill_write.py`가 거부된 SKILL.md를 대신 저장해 「허용」을 흉내 낸다. 실제 창 동작과 참고 문서 읽기 권한 창 여부는 설치 시험에서 확인한다.
