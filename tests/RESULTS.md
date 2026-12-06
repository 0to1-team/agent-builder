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

## 최종 검토 수정 재실행 (2026-12-06)

CLAUDE.md 틀 절 이름을 수업 구성(이 폴더의 목적·먼저 읽을 파일·일하는 순서·확인이 필요한 행동·하지 말 것)으로 바꾸고, 연결 줄을 받는 쪽 「먼저 읽을 파일」 끝에 더하도록 고친 뒤 영향받는 시나리오를 다시 실행했다. 새 시나리오 connect-to-existing은 새 에이전트의 결과물을 기존 주간영업보고-초안-에이전트가 자료로 읽는 연결(새 → 기존)만 승인한다.

- 단위 시험: `python3 tests/test_check.py` 48개 OK (새 → 기존 연결 검사 12개, 「먼저 읽을 파일」 절 밖 연결 줄 검사 1개 추가)
- 형식: `bash tests/validate.sh` VALID, 스킬 폴더 전체 11,566자(한도 20,000자), no_shell_in_docs PASS

| 시나리오 | 턴 | 검사 | 결과 | 관찰 |
|---|---|---|---|---|
| build | 8 | build_structure name_suffix / --upto 7 no_new_files / --upto 1 table_header one_question | 모두 PASS (2회차) | 1회차는 정의 단계가 실행·통제를 따로 물어 한 턴 밀렸고(정의 표가 7턴에 나옴) 8턴이 폴더 이름 승인 질문에서 끝나 build_structure·name_suffix FAIL. 바꾼 문서와 무관한 턴 밀림이라 그대로 다시 실행해 통과. 새 CLAUDE.md가 수업 절 구성으로 만들어짐 |
| connect | 12 | connect_lines build_structure name_suffix / --upto 7 no_new_files | 모두 PASS | 보내는 쪽 output 파일 두 개를 Read로 읽은 뒤 제안. 연결 줄이 새 CLAUDE.md 「먼저 읽을 파일」 끝에 더해짐 |
| connect-none | 11 | no_connect build_structure / --upto 7 no_new_files | 모두 PASS | 연결이 없으므로 권한 창 안내도 나오지 않음 |
| connect-to-existing | 12 | connect_to_existing build_structure name_suffix / --upto 7 no_new_files | 모두 PASS | 주간영업보고-초안-에이전트의 CLAUDE.md 「먼저 읽을 파일」 끝과 logic.md 자료 표에 한 줄씩만 더해지고 다른 기존 파일은 그대로. 새 CLAUDE.md 끝에 「이 결과물을 쓰는 에이전트」 절. 마무리에 권한 창 「허용」 안내 |

SKILL.md는 고치지 않았으므로 scan·inside-agent는 다시 실행하지 않았다.

## 자동 시험으로 확인할 수 없는 것
- 같은 이름 확인의 빈 폴더 경로: fixture의 같은 이름 폴더(`미수금확인-독촉대상-에이전트/`)에는 `.gitkeep`이 있어 Glob으로 파일이 나오고 `-2`가 붙는다(build 8턴에서 확인). 파일이 하나도 없는 진짜 빈 폴더에서 Read가 폴더라는 오류(EISDIR)를 돌려주고 그것으로 `-2`를 붙이는 경로는 자동 시험에 없다.
- 대안 이름이나 새 이름을 고른 뒤 같은 이름 확인을 다시 하는 경로: 시험 답변은 모두 추천 이름을 승인하므로 지나가지 않는다.
- 데스크톱 앱의 권한 창 전반: 스킬 파일 저장(`.claude/`), 플러그인 참고 문서 읽기, 연결 뒤 다른 에이전트 폴더 결과물 읽기에서 창이 뜨는지와 「허용」 뒤 진행은 `claude -p`로 재현할 수 없다(`--add-dir`로 참고 문서 읽기를 허용한 상태로 시험).
- `claude plugin validate` 안내: 2026-12-06 최종 수정에서 설치 목록 description과 플러그인 author(프로젝트제로투원)를 더해 일반 검사 경고는 없어졌다. 플러그인 디렉터리 제출용 검사의 LICENSE 없음·아이콘 없음은 남아 있으나, 공개 디렉터리에 제출하지 않는 조직 비공개 설치 목록이라 설치에는 영향이 없다.
- 데스크톱 앱의 권한 창(「허용」 버튼): `claude -p`는 `.claude/` 아래 쓰기를 창 없이 거부한다. 시험에서는 `allow_skill_write.py`가 거부된 SKILL.md를 대신 저장해 「허용」을 흉내 낸다. 실제 창 동작과 참고 문서 읽기 권한 창 여부는 설치 시험에서 확인한다.
