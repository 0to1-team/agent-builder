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

    def _connect(self, line):
        n = os.path.join(self.a, "새-에이전트"); os.makedirs(n)
        open(os.path.join(n, "CLAUDE.md"), "w", encoding="utf-8").write("# t\n" + line + "\n")
        self.turn("")
        return self.run_check("connect_lines")

    def test_connect_relative(self):
        self.assertTrue(self._connect("- 자료: ../" + check.REL + "/"))

    def test_connect_absolute(self):
        self.assertFalse(self._connect("- 자료: /Users/x/에이전트/" + check.REL))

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


if __name__ == "__main__":
    unittest.main()
