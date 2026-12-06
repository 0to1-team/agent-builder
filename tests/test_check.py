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


if __name__ == "__main__":
    unittest.main()
