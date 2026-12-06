#!/usr/bin/env bash
# 사용: bash tests/run.sh <시나리오> <답변파일>
# 답변파일의 줄마다 한 턴씩 claude -p 로 보내고 응답을 turn-N.txt 로 저장한다.
# 샌드박스: $SANDBOX_ROOT(기본 /private/tmp/agent-builder-sandbox)/<시나리오>/
set -u
if [ $# -ne 2 ]; then echo "사용: bash tests/run.sh <시나리오> <답변파일>" >&2; exit 2; fi
SCEN="$1"; ANS="$2"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(dirname "$HERE")"
PLUGIN="$REPO/plugins/agent-builder"
case "$SCEN" in ""|*/*|.*) echo "잘못된 시나리오 이름" >&2; exit 2;; esac
SANDBOX_ROOT="${SANDBOX_ROOT:-/private/tmp/agent-builder-sandbox}"
DIR="$SANDBOX_ROOT/$SCEN"
[ -f "$ANS" ] || { [ -f "$HERE/$ANS" ] && ANS="$HERE/$ANS"; }
[ -f "$ANS" ] || { echo "답변 파일이 없습니다: $ANS" >&2; exit 2; }

rm -rf "$DIR"; mkdir -p "$DIR"
# 시나리오 -> 작업 폴더 설정 (새 시나리오는 여기에만 추가)
case "$SCEN" in
  empty)        mkdir -p "$DIR/에이전트"; WORK="$DIR/에이전트" ;;
  inside-agent) cp -R "$HERE/fixtures/에이전트" "$DIR/에이전트"; WORK="$DIR/에이전트/주간영업보고-초안-에이전트" ;;
  parent-md)    cp -R "$HERE/fixtures/에이전트" "$DIR/에이전트"; WORK="$DIR/에이전트"
                printf '# 에이전트 모음\n\n이 폴더 아래에 에이전트별 폴더를 둔다.\n' > "$WORK/CLAUDE.md" ;;
  connect-none) mkdir -p "$DIR/에이전트"; cp -R "$HERE/fixtures/에이전트/빈결과-에이전트" "$DIR/에이전트/"; WORK="$DIR/에이전트" ;;
  *)            cp -R "$HERE/fixtures/에이전트" "$DIR/에이전트"; WORK="$DIR/에이전트" ;;
esac

snapshot() { (cd "$DIR/에이전트" && find . -mindepth 1 | sort) > "$1"; }
snapshot "$DIR/before.txt"

N=0
while IFS= read -r LINE || [ -n "$LINE" ]; do
  [ -z "$LINE" ] && continue
  N=$((N+1))
  CONT=""; [ "$N" -gt 1 ] && CONT="--continue"
  # --add-dir: claude -p 는 권한 창을 띄울 수 없어 플러그인 폴더의 참고 문서 읽기가 거부된다.
  # 데스크톱 앱에서는 권한 창에서 허용하는 상황이므로, 시험에서는 허용된 상태로 둔다.
  # < /dev/null: claude -p 는 표준 입력을 프롬프트에 덧붙인다. 막지 않으면 답변 파일의 남은 줄이 첫 턴에 함께 들어간다.
  # stream-json: 거부된 도구 호출(.claude/ 보호 경로 쓰기 등)까지 turn-N.jsonl에 남긴다.
  # turn-N.txt에는 텍스트 모드와 같은 최종 응답(result)을 옮긴다. result가 없으면 원문 그대로 둔다.
  ( cd "$WORK" && claude -p $CONT --plugin-dir "$PLUGIN" --add-dir "$PLUGIN" --permission-mode acceptEdits \
      --setting-sources project,local --strict-mcp-config --output-format stream-json --verbose \
      "$LINE" < /dev/null ) > "$DIR/turn-$N.jsonl" 2>&1
  python3 "$HERE/stream_text.py" "$DIR/turn-$N.jsonl" > "$DIR/turn-$N.txt"
  # 시험 전용: 거부된 .claude/skills/*/SKILL.md 쓰기를 대신 저장해 참가자가 허용 창에서 「허용」을 누른 상황을 흉내 낸다.
  # 권한 설정은 바꾸지 않는다. 데스크톱 앱의 실제 허용 창 동작은 설치 시험에서 따로 확인한다.
  python3 "$HERE/allow_skill_write.py" "$DIR/turn-$N.jsonl" "$DIR" | sed 's/^/[시험: 허용 흉내] /'
  snapshot "$DIR/after-$N.txt"
done < "$ANS"
echo "완료: $N턴, 결과 폴더 $DIR"
