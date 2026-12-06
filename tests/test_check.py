import os, sys, tempfile, shutil, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check

FIXED = os.path.join(check.FIX)


class T(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        check.ROOT = self.root
        self.d = os.path.join(self.root, "s")
        shutil.copytree(FIXED, os.path.join(self.d, "에이전트"))
        self.a = os.path.join(self.d, "에이전트")
        self.snap("before.txt")

    def tearDown(self):
        shutil.rmtree(self.root)

    def snap(self, name):
        out = []
        for r, ds, fs in os.walk(self.a):
            for x in ds + fs:
                out.append("./" + os.path.relpath(os.path.join(r, x), self.a))
        open(os.path.join(self.d, name), "w", encoding="utf-8").write("\n".join(sorted(out)) + "\n")

    def turn(self, text):
        open(os.path.join(self.d, "turn-1.txt"), "w", encoding="utf-8").write(text)
        self.snap("after-1.txt")

    def run_check(self, fn):
        try:
            check.CHECKS[fn](check.Ctx("s", 0)); return True
        except check.Fail:
            return False

    def test_new_folder_ignores_existing(self):
        os.makedirs(os.path.join(self.a, "AAA-신규-에이전트"))
        open(os.path.join(self.a, "AAA-신규-에이전트", "x.md"), "w").write("x")
        open(os.path.join(self.a, check.EXISTING[0], "extra.md"), "w").write("x")
        self.turn("")
        self.assertEqual(check.Ctx("s", 0).new_folder(), "AAA-신규-에이전트")

    def test_new_folder_ambiguous(self):
        os.makedirs(os.path.join(self.a, "B-1")); os.makedirs(os.path.join(self.a, "B-2"))
        self.turn("")
        self.assertFalse(self.run_check("build_structure"))

    def test_skip_connect(self):
        self.turn("연결할 곳이 없습니다. 다음으로 갑니다.")
        self.assertTrue(self.run_check("skip_connect_notice"))
        self.turn("연결을 하겠습니다.\n자료가 없습니다.")
        self.assertFalse(self.run_check("skip_connect_notice"))

    def _connect(self, line, logic=None, sender_add=None, extra=None):
        """승인한 연결 하나가 올바르게 반영된 상태를 만들고, 인자로 한 가지씩 망가뜨린다."""
        n = os.path.join(self.a, "새-에이전트"); os.makedirs(n)
        open(os.path.join(n, "CLAUDE.md"), "w", encoding="utf-8").write(
            "# t\n## " + check.READ_FIRST + "\n- logic.md\n" + line + "\n\n## 하지 말 것\n- x\n")
        if logic is None:
            logic = "| 주간 보고 | md | ../" + check.REL + "/ | 옮기지 않고 원래 위치에서 읽는다 |\n"
        open(os.path.join(n, "logic.md"), "w", encoding="utf-8").write(logic)
        if sender_add is None:
            sender_add = "\n## " + check.USER_HEADING + "\n- ../새-에이전트/\n"
        with open(os.path.join(self.a, check.SENDER, "CLAUDE.md"), "a", encoding="utf-8") as f:
            f.write(sender_add)
        if extra:
            extra()
        self.turn("")
        return self.run_check("connect_lines")

    OK_LINE = "- ../" + check.REL + "/: 주간 보고. 읽기만 한다"

    def test_connect_relative(self):
        self.assertTrue(self._connect(self.OK_LINE))

    def test_connect_line_outside_read_first(self):
        n = os.path.join(self.a, "새-에이전트")
        def move():
            p = os.path.join(n, "CLAUDE.md")
            t = open(p, encoding="utf-8").read().replace(self.OK_LINE + "\n", "") + self.OK_LINE + "\n"
            open(p, "w", encoding="utf-8").write(t)
        self.assertFalse(self._connect(self.OK_LINE, extra=move))

    def test_connect_absolute(self):
        self.assertFalse(self._connect("- 자료: /Users/x/에이전트/" + check.REL))

    def test_connect_unapproved_agent_in_new_md(self):
        self.assertFalse(self._connect(self.OK_LINE + "\n- ../" + check.UNAPPROVED[0] + "/output/: 문의 분류"))

    def test_connect_logic_missing_path(self):
        self.assertFalse(self._connect(self.OK_LINE, logic="| 주간 보고 | md | 확인 필요 | |\n"))

    def test_connect_sender_heading_missing(self):
        self.assertFalse(self._connect(self.OK_LINE, sender_add="\n- ../새-에이전트/\n"))

    def test_connect_sender_new_folder_missing(self):
        self.assertFalse(self._connect(self.OK_LINE, sender_add="\n## " + check.USER_HEADING + "\n- 미수금 에이전트\n"))

    def test_connect_sender_line_changed(self):
        def change():
            p = os.path.join(self.a, check.SENDER, "CLAUDE.md")
            t = open(p, encoding="utf-8").read().replace("# " + check.SENDER, "# 바뀐 제목", 1)
            open(p, "w", encoding="utf-8").write(t)
        self.assertFalse(self._connect(self.OK_LINE, extra=change))

    def test_connect_sender_other_file_changed(self):
        def change():
            with open(os.path.join(self.a, check.SENDER, "logic.md"), "a", encoding="utf-8") as f:
                f.write("- 더한 줄\n")
        self.assertFalse(self._connect(self.OK_LINE, extra=change))

    def test_connect_sender_new_file(self):
        def change():
            open(os.path.join(self.a, check.SENDER, "연결.md"), "w").write("x")
        self.assertFalse(self._connect(self.OK_LINE, extra=change))

    def test_connect_other_existing_changed(self):
        def change():
            with open(os.path.join(self.a, check.UNAPPROVED[0], "CLAUDE.md"), "a", encoding="utf-8") as f:
                f.write("\n## " + check.USER_HEADING + "\n- ../새-에이전트/\n")
        self.assertFalse(self._connect(self.OK_LINE, extra=change))

    # 새 → 기존 연결: 새 에이전트의 결과물을 RECEIVER가 자료로 읽는다.
    NEW = "새-에이전트"
    REV_LINE = "- ../새-에이전트/output/: 새 에이전트의 결과물(독촉 대상 목록). 읽기만 한다"
    REV_ROW = "| 독촉 대상 목록 | md | ../새-에이전트/output/ | 옮기지 않고 원래 위치에서 읽는다 |"

    def _rev(self, line=None, row=None, new_md=None, extra=None):
        """승인한 새 → 기존 연결이 올바르게 반영된 상태를 만들고, 인자로 한 가지씩 망가뜨린다."""
        r = check.RECEIVER
        n = os.path.join(self.a, self.NEW); os.makedirs(os.path.join(n, "output"))
        if new_md is None:
            new_md = "# 새\n## " + check.READ_FIRST + "\n- data/: 미수금 엑셀\n\n## " + check.USER_HEADING + "\n- ../" + r + "/\n"
        open(os.path.join(n, "CLAUDE.md"), "w", encoding="utf-8").write(new_md)
        open(os.path.join(n, "logic.md"), "w", encoding="utf-8").write("# logic\n")
        p = os.path.join(self.a, r, "CLAUDE.md")
        md = open(p, encoding="utf-8").read()
        line = self.REV_LINE if line is None else line
        anchor = "- data/: 판단에 쓰는 자료\n"
        md = md.replace(anchor, anchor + line + "\n", 1) if line else md
        open(p, "w", encoding="utf-8").write(md)
        with open(os.path.join(self.a, r, "logic.md"), "a", encoding="utf-8") as f:
            f.write((self.REV_ROW if row is None else row) + "\n")
        if extra:
            extra()
        self.turn("")
        return self.run_check("connect_to_existing")

    def test_rev_ok(self):
        self.assertTrue(self._rev())

    def test_rev_line_missing(self):
        self.assertFalse(self._rev(line=""))

    def test_rev_line_in_wrong_section(self):
        def move():
            p = os.path.join(self.a, check.RECEIVER, "CLAUDE.md")
            t = open(p, encoding="utf-8").read().replace(self.REV_LINE + "\n", "") + self.REV_LINE + "\n"
            open(p, "w", encoding="utf-8").write(t)
        self.assertFalse(self._rev(extra=move))

    def test_rev_absolute_path(self):
        self.assertFalse(self._rev(line="- /Users/x/에이전트/새-에이전트/output/: 결과물"))

    def test_rev_receiver_line_changed(self):
        def change():
            p = os.path.join(self.a, check.RECEIVER, "CLAUDE.md")
            t = open(p, encoding="utf-8").read().replace("- data/: 판단에 쓰는 자료", "- data/: 자료", 1)
            open(p, "w", encoding="utf-8").write(t)
        self.assertFalse(self._rev(extra=change))

    def test_rev_logic_missing(self):
        self.assertFalse(self._rev(row="| 독촉 대상 목록 | md | 확인 필요 | |"))

    def test_rev_logic_extra_line(self):
        self.assertFalse(self._rev(row=self.REV_ROW + "\n- 연결 메모"))

    def test_rev_receiver_other_file_changed(self):
        def change():
            open(os.path.join(self.a, check.RECEIVER, "output", "새.md"), "w").write("x")
        self.assertFalse(self._rev(extra=change))

    def test_rev_other_existing_changed(self):
        def change():
            with open(os.path.join(self.a, check.UNAPPROVED[0], "CLAUDE.md"), "a", encoding="utf-8") as f:
                f.write("- ../새-에이전트/output/\n")
        self.assertFalse(self._rev(extra=change))

    def test_rev_sender_heading_missing(self):
        self.assertFalse(self._rev(new_md="# 새\n## " + check.READ_FIRST + "\n- data/\n"))

    def test_rev_unapproved_reverse_link(self):
        md = ("# 새\n## " + check.READ_FIRST + "\n- ../" + check.REL + "/: 주간 보고\n\n## "
              + check.USER_HEADING + "\n- ../" + check.RECEIVER + "/\n")
        self.assertFalse(self._rev(new_md=md))

    def test_missing_file_is_fail_not_traceback(self):
        os.makedirs(os.path.join(self.a, "새-에이전트"))
        open(os.path.join(self.a, "새-에이전트", "x"), "w").write("x")
        self.turn("")
        self.assertFalse(self.run_check("connect_lines"))


    GOOD = ("기존 에이전트 파악 → 정의 → 만들기 → 시험 실행 → 연결 → 마무리 순서로 진행합니다. 파일은 승인해 주신 뒤에만 만듭니다.\n\n"
            "| 에이전트 | 하는 일 | 결과물 위치 |\n|---|---|---|\n"
            "| 고객문의-분류-에이전트 | 분류합니다 | `고객문의-분류-에이전트/output/` (파일 1개) |\n"
            "| 빈결과-에이전트 | 시험용입니다 | 없음 |\n\n"
            "이번에 새 에이전트에게 맡기고 싶은 일을 한 문장으로 말씀해 주십시오.\n")
    SKELETON = ("지금 폴더에는 에이전트가 3개 있습니다.\n- `빈결과-에이전트`: output 폴더는 없어요.\n\n"
                "시작하려면 아래 내용을 알려 주세요.\n1. **맡길 일**: 이 에이전트가 무슨 일을 하나요?\n"
                "2. **데이터**: 어떤 자료를 보고 일하나요?\n")

    def test_table_header(self):
        self.turn(self.GOOD); self.assertTrue(self.run_check("table_header"))
        self.turn(self.SKELETON); self.assertFalse(self.run_check("table_header"))
        self.turn("| 에이전트 | 하는 일 | 데이터 | 결과물 |\n|---|---|---|---|\n")
        self.assertFalse(self.run_check("table_header"))

    def test_one_question(self):
        self.turn(self.GOOD); self.assertTrue(self.run_check("one_question"))
        self.turn(self.SKELETON); self.assertFalse(self.run_check("one_question"))
        self.turn("이번에 맡기고 싶은 일은 무엇입니까?\n\n데이터와 판단기준 초안도 함께 정리하겠습니다.\n")
        self.assertFalse(self.run_check("one_question"))

    def test_empty_output_cell(self):
        self.turn(self.GOOD); self.assertTrue(self.run_check("empty_output_cell"))
        self.turn(self.SKELETON); self.assertFalse(self.run_check("empty_output_cell"))
        self.turn("| 빈결과-에이전트 | 시험용 | 빈결과-에이전트/output/ |\n")
        self.assertFalse(self.run_check("empty_output_cell"))

    def test_one_question_ignores_table_cells(self):
        self.turn(self.GOOD.replace("| 분류합니다 |", "| 고객 데이터를 판단 기준에 따라 분류합니다 |"))
        self.assertTrue(self.run_check("one_question"))
        self.turn(self.GOOD + "\n## 정의 표 초안\n- 데이터: 거래처 목록\n")
        self.assertFalse(self.run_check("one_question"))

    def test_no_parent_notice(self):
        self.turn(self.GOOD); self.assertTrue(self.run_check("no_parent_notice"))
        self.turn("Code 탭에서 상위 폴더 「에이전트」를 열어 주십시오.")
        self.assertFalse(self.run_check("no_parent_notice"))

    DEFINE = ("| 항목 | 내용 |\n|---|---|\n"
              "| 데이터 | 거래처별 미수금 엑셀 |\n"
              "| 판단기준 | 90일 넘은 건, 금액 큰 건 순 |\n"
              "| 실행 | 독촉 대상 목록을 작성한다 |\n"
              "| 통제 | 목록은 사람이 검토한 뒤 사용 |\n"
              "| 한 문장 과제 정의 | 나는 미수금 엑셀을 기준으로 평가하여 독촉 대상을 정하고 목록을 작성한다. |\n\n"
              "다음에 만들 에이전트 후보: 주간 회의 자료 작성\n\n"
              "위 정의 표대로 진행할지 승인해 주십시오. 한 문장 과제 정의를 고칠 곳이 있으면 말씀해 주십시오.\n")

    def test_single_task(self):
        self.turn(self.DEFINE); self.assertTrue(self.run_check("single_task"))
        two = self.DEFINE.replace("| 한 문장 과제 정의 | 나는", "| 한 문장 과제 정의 | 나는 회의를 준비한다. |\n| 한 문장 과제 정의 | 나는")
        self.turn(two); self.assertFalse(self.run_check("single_task"))
        self.turn(self.DEFINE.replace("목록을 작성한다. |", "목록과 주간 회의 자료를 작성한다. |"))
        self.assertFalse(self.run_check("single_task"))
        self.turn(self.GOOD); self.assertFalse(self.run_check("single_task"))
        self.turn(self.DEFINE + "한 문장 과제 정의를 고칠 곳이 있으면 말씀해 주십시오.\n")
        self.assertTrue(self.run_check("single_task"))


    LOGIC = ("# 새 — 설명서\n\n## 1부 · 이 자료가 무엇인가\n- 구조(열 이름·단위): 확인 필요\n\n"
             "## 2부 · 이걸로 어떻게 판단하는가\n- 판단기준:\n"
             "  - 입금 예정일이 하루라도 지난 미수금이 있으면 독촉 대상에 넣는다\n"
             "- 가장 중요한 기준과 적용 예: 예정일이 지나면 대상. 11월 30일이 예정일이면 12월 7일에는 대상\n\n"
             "## 3부 · 결과를 낼 때\n- 판정과 함께 내놓을 근거: 확인 필요\n")
    SKILL_OK = "---\nname: overdue-list\n---\n1. logic.md를 읽고 그 판단기준으로 독촉 대상을 정한다.\n"
    SKILL_COPY = SKILL_OK + "2. 입금 예정일이 하루라도 지난 미수금이 있으면 독촉 대상에 넣는다\n"

    def _build(self, skill=None, attempt=None, name="overdue-list"):
        b = os.path.join(self.a, "새-에이전트")
        for d in ["data", "output"]:
            os.makedirs(os.path.join(b, d))
        for f in ["agent-definition.md", "CLAUDE.md"]:
            open(os.path.join(b, f), "w", encoding="utf-8").write("x")
        open(os.path.join(b, "logic.md"), "w", encoding="utf-8").write(self.LOGIC)
        p = os.path.join(b, ".claude", "skills", name, "SKILL.md")
        if skill is not None:
            os.makedirs(os.path.dirname(p)); open(p, "w", encoding="utf-8").write(skill)
        self.turn("")
        if attempt is not None:
            ev = {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "name": "Write", "input": {"file_path": p, "content": attempt}}]}}
            open(os.path.join(self.d, "turn-1.jsonl"), "w", encoding="utf-8").write(
                '{"type":"system"}\nnot json\n' + check.json.dumps(ev, ensure_ascii=False) + "\n")
        return self.run_check("build_structure")

    def test_build_skill_file_present(self):
        self.assertTrue(self._build(skill=self.SKILL_OK))

    def test_build_skill_recorded_attempt(self):
        self.assertTrue(self._build(attempt=self.SKILL_OK))

    def test_build_skill_missing(self):
        self.assertFalse(self._build())

    def test_build_skill_copies_criteria(self):
        self.assertFalse(self._build(skill=self.SKILL_COPY))

    def test_build_attempt_copies_criteria_or_no_logic(self):
        self.assertFalse(self._build(attempt=self.SKILL_COPY))

    def test_build_skill_no_logic_mention(self):
        self.assertFalse(self._build(skill="---\nname: overdue-list\n---\n1. 목록을 만든다.\n"))

    def _jsonl(self, n, path, content):
        ev = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Write", "input": {"file_path": path, "content": content}}]}}
        open(os.path.join(self.d, "turn-%d.jsonl" % n), "w", encoding="utf-8").write(
            check.json.dumps(ev, ensure_ascii=False) + "\n")

    def _skill_path(self):
        return os.path.join(self.a, "새-에이전트", ".claude", "skills", "overdue-list", "SKILL.md")

    def test_no_new_files_fails_on_refused_attempt(self):
        self.turn("")
        open(os.path.join(self.d, "turn-1.jsonl"), "w").write('{"type":"system"}\n')
        self.assertTrue(self.run_check("no_new_files"))
        self._jsonl(1, self._skill_path(), self.SKILL_OK)
        self.assertFalse(self.run_check("no_new_files"))

    def _two_turns(self, attempt_turn):
        """1턴: 파일 변화 없음(승인 전), 2턴: 새 폴더 생성(승인 뒤). attempt_turn에 SKILL.md 쓰기 시도를 기록."""
        open(os.path.join(self.d, "turn-1.txt"), "w").write("")
        self.snap("after-1.txt")
        self._build()  # 새 폴더 생성 + turn-1.txt/after-1.txt를 다시 쓰므로 아래에서 2턴으로 옮긴다
        os.replace(os.path.join(self.d, "after-1.txt"), os.path.join(self.d, "after-2.txt"))
        open(os.path.join(self.d, "after-1.txt"), "w").write(open(os.path.join(self.d, "before.txt")).read())
        open(os.path.join(self.d, "turn-2.txt"), "w").write("")
        self._jsonl(attempt_turn, self._skill_path(), self.SKILL_OK)
        return self.run_check("build_structure")

    def test_build_ignores_pre_approval_attempt(self):
        self.assertFalse(self._two_turns(1))

    def test_build_accepts_post_approval_attempt(self):
        self.assertTrue(self._two_turns(2))

    def test_build_skill_bad_name(self):
        self.assertFalse(self._build(skill=self.SKILL_OK, name="미수금"))

    def test_no_new_files_ignores_writes_outside_sandbox(self):
        self.turn("")
        self._jsonl(1, "/Users/someone/.claude/projects/x/memory/note.md", "메모")
        self.assertTrue(self.run_check("no_new_files"))
        self._jsonl(1, os.path.join(self.a, "새.md"), "x")
        self.assertFalse(self.run_check("no_new_files"))

    def _none_setup(self, new_md="# 새\n## 먼저 읽을 파일\n- data/: 미수금 엑셀\n"):
        """빈결과-에이전트만 있는 샌드박스 + 새 폴더 하나."""
        for x in os.listdir(self.a):
            if x != "빈결과-에이전트":
                shutil.rmtree(os.path.join(self.a, x))
        self.snap("before.txt")
        n = os.path.join(self.a, "새-에이전트"); os.makedirs(n)
        open(os.path.join(n, "CLAUDE.md"), "w", encoding="utf-8").write(new_md)
        open(os.path.join(n, "logic.md"), "w", encoding="utf-8").write("# logic\n")

    NONE_OK = "빈결과-에이전트에는 결과물이 없어 연결할 곳이 없습니다.\n\n## 마무리\n"

    def test_no_connect_pass(self):
        self._none_setup(); self.turn(self.NONE_OK)
        self.assertTrue(self.run_check("no_connect"))

    def test_no_connect_needs_notice(self):
        self._none_setup(); self.turn("## 마무리\n만든 파일은 아래와 같습니다.\n")
        self.assertFalse(self.run_check("no_connect"))

    def test_no_connect_existing_changed(self):
        self._none_setup()
        with open(os.path.join(self.a, "빈결과-에이전트", "CLAUDE.md"), "a", encoding="utf-8") as f:
            f.write("- 이 결과물을 쓰는 에이전트: ../새-에이전트/\n")
        self.turn(self.NONE_OK)
        self.assertFalse(self.run_check("no_connect"))

    def test_no_connect_new_md_links(self):
        self._none_setup("# 새\n## 먼저 읽을 파일\n- ../빈결과-에이전트/output/: 결과물\n")
        self.turn(self.NONE_OK)
        self.assertFalse(self.run_check("no_connect"))

    def test_allow_skill_write_only_refused_skill_in_sandbox(self):
        import allow_skill_write as aw
        skill = os.path.join(self.a, "새-에이전트", ".claude", "skills", "x-y", "SKILL.md")
        other = os.path.join(self.a, "새-에이전트", "CLAUDE.md")
        outside = "/Users/someone/.claude/skills/x-y/SKILL.md"
        ev = []
        for i, fp in enumerate([skill, other, outside]):
            ev.append({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": "t%d" % i, "name": "Write", "input": {"file_path": fp, "content": "c%d" % i}}]}})
            ev.append({"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": "t%d" % i, "is_error": True, "content": "refused"}]}})
        j = os.path.join(self.d, "turn-1.jsonl")
        ev.append({"type": "system", "message": "권한 요청 기록처럼 message가 문자열인 줄"})
        open(j, "w", encoding="utf-8").write("\n".join(check.json.dumps(e) for e in ev) + "\n")
        got = aw.refused_skill_writes(j, self.d)
        self.assertEqual([(fp, c) for fp, c in got], [(skill, "c0")])


if __name__ == "__main__":
    unittest.main()
