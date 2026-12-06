#!/usr/bin/env python3
"""시험 전용. 사용: python3 tests/allow_skill_write.py turn-N.jsonl <시나리오 폴더>
claude -p 는 권한 창을 띄울 수 없어 `.claude/skills/<이름>/SKILL.md` 쓰기를 거부한다.
데스크톱 앱에서는 참가자가 허용 창에서 「허용」을 누르는 자리이므로, 시험에서는
거부된 Write 호출의 내용을 그 경로에 대신 저장해 「허용」을 흉내 낸다.
- 시나리오 폴더 안의 `*/.claude/skills/*/SKILL.md` 경로만 다룬다. 다른 경로·도구는 건드리지 않는다.
- 권한 설정(allow 규칙, bypassPermissions 등)은 바꾸지 않는다. 실제 동작은 설치 시험에서 따로 확인한다.
저장한 경로를 한 줄씩 출력한다.
"""
import json, os, re, sys, unicodedata


def nfc(s):
    return unicodedata.normalize("NFC", s)


def refused_skill_writes(jsonl, base):
    """[(경로, 내용)]: 결과가 오류(is_error)였던 Write 중 base 안의 .claude/skills/<이름>/SKILL.md 대상."""
    uses, errs = {}, set()
    for line in open(jsonl, encoding="utf-8", errors="replace"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        msg = d.get("message")
        content = msg.get("content", []) if isinstance(msg, dict) else []
        if not isinstance(content, list):
            continue
        for b in content:
            if not isinstance(b, dict):
                continue
            if d.get("type") == "assistant" and b.get("type") == "tool_use" and b.get("name") == "Write":
                uses[b.get("id")] = b.get("input", {})
            if d.get("type") == "user" and b.get("type") == "tool_result" and b.get("is_error"):
                errs.add(b.get("tool_use_id"))
    prefix = nfc(os.path.realpath(base)) + "/"
    pat = re.compile(r".*/\.claude/skills/[^/]+/SKILL\.md$")
    out = []
    for i, inp in uses.items():
        fp = nfc(inp.get("file_path", ""))
        if i in errs and os.path.isabs(fp) and pat.match(fp) and nfc(os.path.realpath(fp)).startswith(prefix):
            out.append((fp, inp.get("content", "")))
    return out


def main(jsonl, base):
    for fp, text in refused_skill_writes(jsonl, base):
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "w", encoding="utf-8") as f:
            f.write(text)
        print(fp)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
