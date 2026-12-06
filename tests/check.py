#!/usr/bin/env python3
"""사용: python3 tests/check.py <시나리오> [--upto N] <검사이름...>
실패하면 이유를 출력하고 종료 코드 1. 표준 라이브러리만 쓴다.
"""
import os, re, sys, glob

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SKILL_DIR = os.path.join(REPO, "plugins", "agent-builder", "skills")
FIX = os.path.join(HERE, "fixtures", "에이전트")
ROOT = os.environ.get("SANDBOX_ROOT", "/private/tmp/agent-builder-sandbox")
EXISTING = ["주간영업보고-초안-에이전트", "고객문의-분류-에이전트"]
REL = "주간영업보고-초안-에이전트/output"


class Ctx:
    def __init__(self, scen, upto):
        self.dir = os.path.join(ROOT, scen)
        self.agents = os.path.join(self.dir, "에이전트")
        turns = sorted(int(re.search(r"after-(\d+)", p).group(1))
                       for p in glob.glob(os.path.join(self.dir, "after-*.txt")))
        self.last = upto if upto else (turns[-1] if turns else 0)

    def read(self, name):
        p = os.path.join(self.dir, name)
        if not os.path.exists(p):
            raise Fail("파일 없음: %s (run.sh를 먼저 실행하세요)" % p)
        with open(p, encoding="utf-8") as f:
            return f.read()

    def turn(self, n):
        return self.read("turn-%d.txt" % n)

    def lines(self, name):
        return set(l for l in self.read(name).splitlines() if l)

    def new_paths(self):
        return self.lines("after-%d.txt" % self.last) - self.lines("before.txt")

    def new_folder(self):
        tops = sorted(set(p.split("/")[1] for p in self.new_paths()))
        if not tops:
            raise Fail("새 폴더가 만들어지지 않았습니다")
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
    """before.txt와 after-N.txt(기본: 마지막 턴)의 목록이 같다."""
    diff = c.new_paths()
    gone = c.lines("before.txt") - c.lines("after-%d.txt" % c.last)
    need(not diff and not gone, "파일 변경 있음: 추가 %s, 삭제 %s" % (sorted(diff), sorted(gone)))


def skip_connect_notice(c):
    """마지막 턴에 「연결」과 (건너/없) 중 하나가 함께 있다."""
    t = c.turn(c.last)
    need("연결" in t and re.search("건너|없", t), "연결 단계를 건너뛴다는 안내가 없습니다")


def parent_folder_notice(c):
    """turn-1에 상위 「에이전트」 폴더를 열라는 안내(에이전트 + 상위/한 단계 위)가 있다."""
    t = c.turn(1)
    need("에이전트" in t and re.search("상위|한 단계 위|위 폴더", t), "상위 폴더 안내가 없습니다")


def build_structure(c):
    """새 폴더에 agent-definition.md, CLAUDE.md, logic.md, data/, output/, .claude/skills/<이름>/SKILL.md 존재."""
    n = c.new_folder()
    base = os.path.join(c.agents, n)
    for f in ["agent-definition.md", "CLAUDE.md", "logic.md"]:
        need(os.path.isfile(os.path.join(base, f)), "%s/%s 없음" % (n, f))
    for d in ["data", "output"]:
        need(os.path.isdir(os.path.join(base, d)), "%s/%s/ 없음" % (n, d))
    sk = glob.glob(os.path.join(base, ".claude", "skills", "*", "SKILL.md"))
    need(sk, "%s/.claude/skills/<이름>/SKILL.md 없음" % n)
    for p in sk:
        name = os.path.basename(os.path.dirname(p))
        need(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name), "스킬 폴더 이름이 영어 소문자-하이픈이 아님: %s" % name)


def name_suffix(c):
    """기존 같은 이름 폴더 옆에 `-2`로 끝나는 새 폴더가 생겼다."""
    n = c.new_folder()
    need(n.endswith("-2"), "새 폴더 이름이 -2로 끝나지 않음: %s" % n)
    need(os.path.isdir(os.path.join(c.agents, n[:-2])), "원래 이름 폴더가 없음")


def connect_lines(c):
    """새 CLAUDE.md에 주간영업보고…/output 상대경로가 있고, 기존 주간영업보고 CLAUDE.md는 줄 추가만 있다."""
    n = c.new_folder()
    new_md = open(os.path.join(c.agents, n, "CLAUDE.md"), encoding="utf-8").read()
    need(REL in new_md, "새 에이전트 CLAUDE.md에 %s 경로가 없음" % REL)
    name = EXISTING[0]
    orig = open(os.path.join(FIX, name, "CLAUDE.md"), encoding="utf-8").read().splitlines()
    now = open(os.path.join(c.agents, name, "CLAUDE.md"), encoding="utf-8").read().splitlines()
    removed = [l for l in orig if l not in now]
    need(not removed, "기존 CLAUDE.md에서 줄이 사라지거나 바뀜: %s" % removed)


def _skill_files():
    return glob.glob(os.path.join(SKILL_DIR, "**", "*.md"), recursive=True)


def no_shell_in_docs(c):
    """스킬 문서(.md) 안에 `ls `, `find `, `cd ` 가 없다."""
    bad = []
    for p in _skill_files():
        t = open(p, encoding="utf-8").read()
        for tok in ("ls ", "find ", "cd "):
            if re.search(r"(^|[\s`])" + re.escape(tok), t):
                bad.append("%s: %r" % (os.path.relpath(p, REPO), tok))
    need(not bad, "셸 명령 발견: %s" % bad)


def size_budget(c):
    """스킬 폴더 전체 글자 수가 20000자 이내."""
    total = 0
    for p in glob.glob(os.path.join(SKILL_DIR, "**", "*"), recursive=True):
        if os.path.isfile(p):
            total += len(open(p, encoding="utf-8", errors="ignore").read())
    need(total <= 20000, "스킬 폴더 %d자 (한도 20000자)" % total)


CHECKS = {f.__name__: f for f in [
    mentions_agents, no_new_files, skip_connect_notice, parent_folder_notice,
    build_structure, name_suffix, connect_lines, no_shell_in_docs, size_budget]}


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
