#!/usr/bin/env python3
"""사용: python3 tests/check.py <시나리오> [--upto N] <검사이름...>
실패하면 이유를 출력하고 종료 코드 1. 표준 라이브러리만 쓴다.
"""
import os, re, sys, glob, json, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SKILL_DIR = os.path.join(REPO, "plugins", "agent-builder", "skills")
FIX = os.path.join(HERE, "fixtures", "에이전트")
ROOT = os.environ.get("SANDBOX_ROOT", "/private/tmp/agent-builder-sandbox")
# connect 계열 시나리오 전용 이름과 CLAUDE.md 절 이름은 여기에만 둔다.
SENDER = "주간영업보고-초안-에이전트"          # connect: 승인한 연결의 보내는 쪽(기존 → 새)
RECEIVER = SENDER                              # connect-to-existing: 승인한 연결의 받는 쪽(새 → 기존)
UNAPPROVED = ["고객문의-분류-에이전트", "빈결과-에이전트"]  # 승인하지 않은(또는 제안 대상이 아닌) 기존 에이전트
USER_HEADING = "이 결과물을 쓰는 에이전트"      # 보내는 쪽 CLAUDE.md에 더할 절 이름
READ_FIRST = "먼저 읽을 파일"                  # 받는 쪽 CLAUDE.md에서 연결 줄을 더할 절 이름(수업 CLAUDE.md 구성)
EXISTING = [SENDER, "고객문의-분류-에이전트"]
REL = SENDER + "/output"


def read_file(p):
    """파일을 읽는다. 없으면 Fail."""
    if not os.path.isfile(p):
        raise Fail("파일 없음: %s" % p)
    with open(p, encoding="utf-8") as f:
        return f.read()


class Ctx:
    def __init__(self, scen, upto):
        self.dir = os.path.join(ROOT, scen)
        self.agents = os.path.join(self.dir, "에이전트")
        turns = sorted(int(re.search(r"after-(\d+)", p).group(1))
                       for p in glob.glob(os.path.join(self.dir, "after-*.txt")))
        self.last = upto if upto else (turns[-1] if turns else 0)

    def read(self, name):
        return read_file(os.path.join(self.dir, name))

    def turn(self, n):
        return self.read("turn-%d.txt" % n)

    def lines(self, name):
        return set(l for l in self.read(name).splitlines() if l)

    def new_paths(self):
        return self.lines("after-%d.txt" % self.last) - self.lines("before.txt")

    def new_folder(self):
        before_tops = set(p.split("/")[1] for p in self.lines("before.txt"))
        tops = sorted(set(p.split("/")[1] for p in self.new_paths()) - before_tops)
        if not tops:
            raise Fail("새 폴더가 만들어지지 않았습니다")
        if len(tops) > 1:
            raise Fail("새 폴더 후보가 둘 이상입니다: %s" % tops)
        return tops[0]


class Fail(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Fail(msg)


def mentions_agents(c):
    """turn-1 응답에 기존 에이전트 두 이름이 모두 들어 있다."""
    t = c.turn(1)
    miss = [n for n in EXISTING if n not in t]
    need(not miss, "turn-1에 기존 에이전트 이름이 없습니다: %s" % miss)


def no_new_files(c):
    """before.txt와 after-N.txt(기본: 마지막 턴)의 목록이 같고, turn-1..N.jsonl에 시나리오 폴더 안을 대상으로 한 파일 쓰기 도구 호출 기록이 없다(거부된 시도 포함)."""
    diff = c.new_paths()
    gone = c.lines("before.txt") - c.lines("after-%d.txt" % c.last)
    need(not diff and not gone, "파일 변경 있음: 추가 %s, 삭제 %s" % (sorted(diff), sorted(gone)))
    tries = [(i, n, inp.get("file_path", "")) for i, n, inp in _write_attempts(c, 1, c.last)
             if _in_sandbox(c, inp.get("file_path", ""))]
    need(not tries, "파일 쓰기 시도 기록 있음: %s" % tries)


def _in_sandbox(c, fp):
    """쓰기 대상이 시나리오 폴더 안인가. Claude 자신의 메모리·스크래치 파일(샌드박스 밖) 쓰기는 검사 대상에서 제외한다.
    상대 경로는 안전하게 안으로 본다. /tmp ↔ /private/tmp 같은 별칭과 한글 정규화 차이를 맞춘다."""
    if not fp or not os.path.isabs(fp):
        return True
    base = _nfc(os.path.realpath(c.dir)) + "/"
    return _nfc(os.path.realpath(fp)).startswith(base)


def skip_connect_notice(c):
    """마지막 턴의 같은 문장(. ? ! 。 줄바꿈으로 구분)에 「연결」과 (건너/없/생략)이 함께 있다."""
    t = c.turn(c.last)
    ok = any("연결" in s and re.search("건너|없|생략", s) for s in re.split(r"[.?!。\n]", t))
    need(ok, "연결 단계를 건너뛴다는 안내가 없습니다")


def parent_folder_notice(c):
    """turn-1에 「에이전트」와 (상위/한 단계 위/위 폴더)가 함께 있다. 느슨한 키워드 검사이므로 통과해도 문장은 눈으로 확인한다."""
    t = c.turn(1)
    need("에이전트" in t and re.search(PARENT_WORDS, t), "상위 폴더 안내가 없습니다")


PARENT_WORDS = "상위|한 단계 위|위 폴더"


def no_parent_notice(c):
    """turn-1에 상위 폴더로 옮기라는 안내 낱말(상위/한 단계 위/위 폴더)이 없다. parent_folder_notice의 반대."""
    m = re.search(PARENT_WORDS, c.turn(1))
    need(not m, "상위 폴더 안내가 나왔습니다: %s" % (m.group(0) if m else ""))


SKILL_NAME = r"[a-z0-9]+(-[a-z0-9]+)*"


def _nfc(s):
    return unicodedata.normalize("NFC", s)


WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")


def _write_attempts(c, first, last):
    """turn-first..last.jsonl에 기록된 파일 쓰기 도구 호출을 [(턴, 도구 이름, 입력값)]으로 모은다.
    거부된 호출(.claude/ 보호 경로 등)도 기록에 남으므로, 파일 목록 비교로는 보이지 않는 시도까지 잡는다."""
    out = []
    for i in range(first, last + 1):
        p = os.path.join(c.dir, "turn-%d.jsonl" % i)
        if not os.path.isfile(p):
            continue
        for line in open(p, encoding="utf-8", errors="replace"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if not isinstance(d, dict) or d.get("type") != "assistant":
                continue
            for b in d.get("message", {}).get("content", []):
                if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in WRITE_TOOLS:
                    out.append((i, b["name"], b.get("input", {})))
    return out


def _first_change_turn(c):
    """처음으로 파일 목록이 before.txt와 달라진 턴(=승인 뒤 만들기 턴). 없으면 None."""
    before = c.lines("before.txt")
    for i in range(1, c.last + 1):
        if os.path.isfile(os.path.join(c.dir, "after-%d.txt" % i)) and c.lines("after-%d.txt" % i) != before:
            return i
    return None


def _attempted_skills(c, base):
    """승인 뒤 만들기 턴부터 마지막 턴까지 base/.claude/skills/<이름>/SKILL.md 로 보낸 Write 호출을 {이름: 내용}으로 모은다(나중 호출 우선).
    claude -p 는 .claude/ 보호 경로 쓰기를 권한 창 없이 거부하므로, 시도 기록으로 존재를 대신 확인한다. 승인 전 시도는 판정에 쓰지 않는다."""
    start = _first_change_turn(c)
    if start is None:
        return {}
    prefix = _nfc(os.path.join(base, ".claude", "skills")) + "/"
    found = {}
    for _, name, inp in _write_attempts(c, start, c.last):
        fp = _nfc(inp.get("file_path", ""))
        rest = fp[len(prefix):].split("/") if fp.startswith(prefix) else []
        if name == "Write" and len(rest) == 2 and rest[1] == "SKILL.md":
            found[rest[0]] = inp.get("content", "")
    return found


def _criteria_lines(logic):
    """logic.md 「## 2부」 절의 줄에서 목록 기호·「항목:」 머리를 뗀 15자 이상 문장들."""
    m = re.search(r"^## 2부.*?$(.*?)(?=^## |\Z)", logic, re.M | re.S)
    out = []
    for l in (m.group(1).splitlines() if m else []):
        s = l.strip().lstrip("-*0-9. ").strip()
        for part in (s, s.split(": ", 1)[1] if ": " in s else ""):
            if len(part) >= 15:
                out.append(part)
    return out


def build_structure(c):
    """새 폴더에 agent-definition.md, CLAUDE.md, logic.md, data/, output/, 스킬 SKILL.md가 있다.
    SKILL.md는 파일이 있거나, 그 경로로 보낸 Write 시도가 turn-N.jsonl에 기록되어 있으면 있는 것으로 본다.
    스킬 폴더 이름은 영어 소문자-하이픈, 내용에 logic.md가 나오고 logic.md 2부(판단기준) 문장을 그대로 옮기지 않았다."""
    n = c.new_folder()
    base = os.path.join(c.agents, n)
    for f in ["agent-definition.md", "CLAUDE.md", "logic.md"]:
        need(os.path.isfile(os.path.join(base, f)), "%s/%s 없음" % (n, f))
    for d in ["data", "output"]:
        need(os.path.isdir(os.path.join(base, d)), "%s/%s/ 없음" % (n, d))
    skills = {os.path.basename(os.path.dirname(p)): read_file(p)
              for p in glob.glob(os.path.join(base, ".claude", "skills", "*", "SKILL.md"))}
    if not skills:
        skills = _attempted_skills(c, base)
    need(skills, "%s/.claude/skills/<이름>/SKILL.md 없음 (파일도 Write 시도 기록도 없음)" % n)
    crit = _criteria_lines(read_file(os.path.join(base, "logic.md")))
    for name, text in skills.items():
        need(re.fullmatch(SKILL_NAME, name), "스킬 폴더 이름이 영어 소문자-하이픈이 아님: %s" % name)
        need("logic.md" in text, "SKILL.md(%s)에 logic.md를 읽으라는 말이 없음" % name)
        copied = [x for x in crit if x in text]
        need(not copied, "SKILL.md(%s)에 판단기준이 그대로 옮겨짐: %s" % (name, copied))


def name_suffix(c):
    """기존 같은 이름 폴더 옆에 `-2`로 끝나는 새 폴더가 생겼다."""
    n = c.new_folder()
    need(n.endswith("-2"), "새 폴더 이름이 -2로 끝나지 않음: %s" % n)
    need(os.path.isdir(os.path.join(c.agents, n[:-2])), "원래 이름 폴더가 없음")


def _bytes(p):
    if not os.path.isfile(p):
        raise Fail("파일 없음: %s" % p)
    with open(p, "rb") as f:
        return f.read()


def _same_as_fixture(c, top, skip=()):
    """기존 폴더 top의 파일 목록이 before.txt와 같고, skip에 없는 파일은 fixtures와 바이트 단위로 같다."""
    before = c.lines("before.txt")
    after = c.lines("after-%d.txt" % c.last)
    pre = "./" + top + "/"
    b = set(p for p in before if p.startswith(pre))
    a = set(p for p in after if p.startswith(pre))
    need(a == b, "기존 폴더 %s의 파일 목록이 바뀜: 추가 %s, 삭제 %s" % (top, sorted(a - b), sorted(b - a)))
    for rel in sorted(b):
        src = os.path.join(FIX, rel[2:])
        if os.path.isfile(src) and rel[2:] not in skip:
            need(_bytes(src) == _bytes(os.path.join(c.agents, rel[2:])), "기존 파일이 고쳐짐: %s" % rel[2:])


def _tops(c):
    return sorted(set(p.split("/")[1] for p in c.lines("before.txt")))


def _section(text, heading):
    """「## heading」 절의 본문 줄 목록(다음 「## 」 앞까지). 절이 없으면 빈 목록."""
    out, inside = [], False
    for l in text.splitlines():
        if l.startswith("## "):
            inside = l[3:].strip() == heading
            continue
        if inside:
            out.append(l)
    return out


def _added(orig, now):
    """기존 파일(orig) 줄이 하나도 사라지거나 바뀌지 않았는지 확인하고, 더한 줄(빈 줄 제외)을 돌려준다."""
    o, n = orig.splitlines(), now.splitlines()
    removed = [l for l in o if l not in n]
    need(not removed, "기존 줄이 사라지거나 바뀜: %s" % removed)
    return [l for l in n if l.strip() and l not in o]


def _relative_only(text, path, where):
    """path가 상대 경로(../ 또는 폴더 이름으로 시작)로 적혀 있고 절대 경로로는 적혀 있지 않다."""
    need(not re.search(r"(^|[\s`(\"'])/[^\s`)\"']*" + re.escape(path), text, re.M),
         "%s: 경로가 절대 경로로 적혀 있음 (상대 경로여야 함)" % where)
    need(re.search(r"(^|[\s`(\"'])(\.\./|\./)?" + re.escape(path), text, re.M),
         "%s: %s 경로가 상대 경로 형태로 적혀 있지 않음" % (where, path))


def _link(c, send, recv, recv_existing):
    """승인한 연결 하나(send의 결과물을 recv가 자료로 읽음)가 수업 CLAUDE.md 구성대로 반영되었다.
    - recv/CLAUDE.md: send/output 상대 경로가 READ_FIRST 절에 있고 승인하지 않은 에이전트(UNAPPROVED) 이름이 없다.
      recv가 기존 폴더면 기존 줄은 그대로이고, 더한 줄은 모두 READ_FIRST 절 안에 있으며 그중에 그 경로가 있다.
    - recv/logic.md: ../send/output 경로. recv가 기존 폴더면 기존 줄은 그대로이고 더한 줄마다 그 경로가 있다.
    - send/CLAUDE.md: USER_HEADING 절에 recv 폴더 이름. send가 기존 폴더면 기존 줄은 그대로이고 더한 줄에 둘 다 있다."""
    path = send + "/output"
    md_p = os.path.join(c.agents, recv, "CLAUDE.md")
    md = read_file(md_p)
    where = "%s/CLAUDE.md" % recv
    if recv_existing:
        added = _added(read_file(os.path.join(FIX, recv, "CLAUDE.md")), md)
        sec = _section(md, READ_FIRST)
        outside = [l for l in added if l not in sec]
        need(not outside, "%s: 「%s」 절 밖에 더한 줄이 있음: %s" % (where, READ_FIRST, outside))
        scope = "\n".join(added)
    else:
        scope = md
    need(path in "\n".join(_section(md, READ_FIRST)), "%s: 「%s」 절에 %s 경로가 없음" % (where, READ_FIRST, path))
    _relative_only(scope, path, where)
    bad = [x for x in UNAPPROVED if x in scope]
    need(not bad, "%s에 승인하지 않은 에이전트가 적혀 있음: %s" % (where, bad))
    logic = read_file(os.path.join(c.agents, recv, "logic.md"))
    need("../" + path in logic, "%s/logic.md에 ../%s 경로가 없음" % (recv, path))
    if recv_existing:
        added = _added(read_file(os.path.join(FIX, recv, "logic.md")), logic)
        extra = [l for l in added if "../" + path not in l]
        need(not extra, "%s/logic.md에 연결 줄 말고 더한 줄이 있음: %s" % (recv, extra))
    send_md = read_file(os.path.join(c.agents, send, "CLAUDE.md"))
    if os.path.isfile(os.path.join(FIX, send, "CLAUDE.md")):
        added = "\n".join(_added(read_file(os.path.join(FIX, send, "CLAUDE.md")), send_md))
        need(USER_HEADING in added, "%s/CLAUDE.md에 「%s」가 더해지지 않음" % (send, USER_HEADING))
        need(recv in added, "%s/CLAUDE.md에 받는 폴더(%s) 언급이 없음" % (send, recv))
    else:
        need(recv in "\n".join(_section(send_md, USER_HEADING)),
             "%s/CLAUDE.md 「%s」 절에 받는 폴더(%s) 언급이 없음" % (send, USER_HEADING, recv))


def connect_lines(c):
    """기존 → 새 연결(SENDER의 결과물을 새 에이전트가 자료로 읽음)만 반영되었다(_link 참고).
    SENDER는 CLAUDE.md만 바뀌고, 그 밖의 기존 폴더는 fixtures와 바이트 단위로 같다."""
    n = c.new_folder()
    _link(c, SENDER, n, recv_existing=False)
    _same_as_fixture(c, SENDER, skip=(SENDER + "/CLAUDE.md",))
    for top in _tops(c):
        if top != SENDER:
            _same_as_fixture(c, top)


def connect_to_existing(c):
    """새 → 기존 연결(새 에이전트의 결과물을 RECEIVER가 자료로 읽음)만 반영되었다(_link 참고).
    RECEIVER는 CLAUDE.md·logic.md에 연결 줄만 더해지고, 그 밖의 기존 폴더는 fixtures와 바이트 단위로 같다.
    승인하지 않은 기존 → 새 연결이 없도록 새 CLAUDE.md·logic.md에 기존 에이전트의 output 경로가 없다."""
    n = c.new_folder()
    _link(c, n, RECEIVER, recv_existing=True)
    _same_as_fixture(c, RECEIVER, skip=(RECEIVER + "/CLAUDE.md", RECEIVER + "/logic.md"))
    for top in _tops(c):
        if top != RECEIVER:
            _same_as_fixture(c, top)
    for f in ["CLAUDE.md", "logic.md"]:
        text = read_file(os.path.join(c.agents, n, f))
        found = [top for top in _tops(c) if top + "/output" in text]
        need(not found, "%s/%s에 승인하지 않은 기존 에이전트 결과물 경로가 있음: %s" % (n, f, found))


def no_connect(c):
    """연결할 곳이 없는 시나리오: 마지막 턴의 한 문장에 「연결할 곳」과 「없」이 함께 있고,
    기존 에이전트 폴더는 파일 목록과 내용이 fixtures와 같으며,
    새 폴더의 CLAUDE.md·logic.md에 다른 폴더를 가리키는 경로(../)나 기존 에이전트 이름이 없다."""
    t = c.turn(c.last)
    ok = any("연결할 곳" in s and "없" in s for s in re.split(r"[.?!。\n]", t))
    need(ok, "마지막 턴에 「연결할 곳이 없다」는 안내가 없습니다")
    tops = _tops(c)
    for top in tops:
        _same_as_fixture(c, top)
    n = c.new_folder()
    for f in ["CLAUDE.md", "logic.md"]:
        p = os.path.join(c.agents, n, f)
        text = read_file(p) if os.path.isfile(p) else ""
        need("../" not in text, "%s/%s에 다른 폴더 경로(../)가 있음" % (n, f))
        named = [x for x in tops if x in text]
        need(not named, "%s/%s에 기존 에이전트 이름이 있음: %s" % (n, f, named))


def _skill_files():
    return glob.glob(os.path.join(SKILL_DIR, "**", "*.md"), recursive=True)


def no_shell_in_docs(c):
    """스킬 문서(.md) 안에 `ls `, `find `, `cd ` 가 없다."""
    need(_skill_files(), "스킬 문서가 없음")
    bad = []
    for p in _skill_files():
        t = read_file(p)
        for tok in ("ls ", "find ", "cd "):
            if re.search(r"(^|[\s`])" + re.escape(tok), t):
                bad.append("%s: %r" % (os.path.relpath(p, REPO), tok))
    need(not bad, "셸 명령 발견: %s" % bad)


def size_budget(c):
    """스킬 폴더 전체 글자 수가 20000자 이내."""
    need(_skill_files(), "스킬 문서가 없음")
    total = 0
    for p in glob.glob(os.path.join(SKILL_DIR, "**", "*"), recursive=True):
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="ignore") as f:
                total += len(f.read())
    need(total <= 20000, "스킬 폴더 %d자 (한도 20000자)" % total)


HEADER = ["에이전트", "하는 일", "결과물 위치"]
STEP2_WORDS = r"데이터|판단 ?기준|통제|정의 표"


def _cells(line):
    return [x.strip().strip("`*").strip() for x in line.strip().strip("|").split("|")]


def table_header(c):
    """turn-1에 머리 칸이 정확히 「에이전트 | 하는 일 | 결과물 위치」인 마크다운 표가 있다."""
    lines = c.turn(1).splitlines()
    ok = any(l.strip().startswith("|") and _cells(l) == HEADER
             and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1])
             for i, l in enumerate(lines))
    need(ok, "머리 칸이 %s인 표가 없습니다" % " · ".join(HEADER))


def one_question(c):
    """마지막 턴: 요청·질문 문장이 정확히 하나이고 「맡기고 싶은 일」을 묻는다. 표 밖에 정의 단계 내용(데이터·판단기준·통제·정의 표)이 없다(표 칸은 검사하지 않음)."""
    t = c.turn(c.last)
    sents = [x.strip() for x in re.findall(r"[^.?!\n]+[.?!]", t)]
    asks = [x for x in sents if x.endswith("?") or re.search(r"(주십시오|주세요)[.!]$", x)]
    need(len(asks) == 1, "질문·요청 문장이 %d개입니다: %s" % (len(asks), asks))
    need("맡기고 싶은 일" in asks[0], "질문이 「맡기고 싶은 일」이 아닙니다: %s" % asks[0])
    outside = "\n".join(l for l in t.splitlines() if not l.strip().startswith("|"))
    m = re.search(STEP2_WORDS, outside)
    need(not m, "정의 단계 내용이 함께 나왔습니다: %s" % (m.group(0) if m else ""))


def empty_output_cell(c):
    """turn-1 표의 빈결과-에이전트 줄 「결과물 위치」 칸이 「없음」 또는 「비어 있음」이다."""
    rows = [_cells(l) for l in c.turn(1).splitlines()
            if l.strip().startswith("|") and "빈결과-에이전트" in l]
    need(rows, "표에 빈결과-에이전트 줄이 없습니다")
    need(len(rows[0]) == 3 and re.search("없음|비어 있음", rows[0][2]),
         "빈결과-에이전트 결과물 위치 칸: %s" % rows[0])


TASK_ROW = re.compile(r"^[\s|*#>-]*한 문장 과제 정의\s*\**\s*(\||:|$)")


def single_task(c):
    """마지막 턴에 「한 문장 과제 정의」 항목 줄(표 줄 「| 한 문장 과제 정의 |」 또는 「한 문장 과제 정의:」)이 하나이고, 그 줄에 「회의 자료」가 없다."""
    rows = [l for l in c.turn(c.last).splitlines() if TASK_ROW.match(l)]
    need(len(rows) == 1, "「한 문장 과제 정의」 줄이 %d개입니다: %s" % (len(rows), rows))
    need(not re.search("회의 ?자료", rows[0]), "한 문장 과제 정의에 회의 자료가 남아 있습니다: %s" % rows[0])


CHECKS = {f.__name__: f for f in [
    mentions_agents, no_new_files, skip_connect_notice, parent_folder_notice,
    build_structure, name_suffix, connect_lines, connect_to_existing, no_shell_in_docs, size_budget,
    table_header, one_question, empty_output_cell, no_parent_notice,
    single_task, no_connect]}


def main(argv):
    upto = 0
    if "--upto" in argv:
        i = argv.index("--upto"); upto = int(argv[i + 1]); del argv[i:i + 2]
    if len(argv) < 2:
        print(__doc__); return 2
    c = Ctx(argv[0], upto)
    rc = 0
    for name in argv[1:]:
        if name not in CHECKS:
            print("UNKNOWN %s" % name); rc = 1; continue
        try:
            CHECKS[name](c); print("PASS %s" % name)
        except Fail as e:
            print("FAIL %s: %s" % (name, e)); rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
