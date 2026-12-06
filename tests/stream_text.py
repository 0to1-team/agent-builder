#!/usr/bin/env python3
"""사용: python3 tests/stream_text.py turn-N.jsonl
claude -p --output-format stream-json 기록에서 최종 응답(result)을 꺼내 출력한다.
result가 없으면(실행 실패 등) 기록 원문을 그대로 출력한다.
"""
import json, sys

raw = open(sys.argv[1], encoding="utf-8", errors="replace").read()
text = None
for line in raw.splitlines():
    try:
        d = json.loads(line)
    except ValueError:
        continue
    if isinstance(d, dict) and d.get("type") == "result" and isinstance(d.get("result"), str):
        text = d["result"]
sys.stdout.write(text if text is not None else raw)
