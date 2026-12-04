import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest

from l5x_diff.cli import main
from tests.helpers import SAMPLES

V1 = str(SAMPLES / "line_v1.L5X")
V2 = str(SAMPLES / "line_v2.L5X")


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as e:  # argparse usage error
            code = e.code
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_reformatted_v1_exit_0(self):
        code, out, _ = run("diff", V1, str(SAMPLES / "line_v1_reformatted.L5X"))
        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("changes: 0 (added 0, removed 0, changed 0, moved 0)\n"))
        self.assertNotRegex(out, r"(?m)^D\d{3} ")

    def test_v1_v2_exit_1(self):
        code, out, _ = run("diff", V1, V2)
        self.assertEqual(code, 1)
        self.assertIn("D022 rung     MainProgram/MainRoutine rung 4 -> 5   text changed  +Aux_Run -Motor_Run", out)
        self.assertEqual(run("summary", V1, V2)[0], 1)

    def test_exit_2_for_dtd_and_missing_file(self):
        code, out, err = run("diff", V1, str(SAMPLES / "bad_dtd.L5X"))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("D090", err)
        self.assertEqual(run("diff", V1, str(SAMPLES / "no_such_file.L5X"))[0], 2)
        self.assertEqual(run("diff", V1, V2, "--only", "nonsense")[0], 2)

    def test_json_sorted_keys_and_sha256(self):
        code, out, _ = run("diff", "--format", "json", V1, V2)
        self.assertEqual(code, 1)
        doc = json.loads(out)
        self.assertEqual(out, json.dumps(doc, sort_keys=True, indent=2) + "\n")
        for key, path in (("old", V1), ("new", V2)):
            with open(path, "rb") as f:
                self.assertEqual(doc[key]["sha256"], hashlib.sha256(f.read()).hexdigest())
        self.assertEqual(doc["counts"]["D022"], 1)
        self.assertEqual(sum(doc["counts"].values()), len(doc["changes"]))

    def test_only_rung_filter(self):
        code, out, _ = run("diff", "--format", "json", "--only", "rung", V1, V2)
        changes = json.loads(out)["changes"]
        self.assertEqual(code, 1)
        self.assertEqual({c["kind"] for c in changes}, {"rung"})
        self.assertEqual([c["code"] for c in changes], ["D020", "D021", "D022", "D023", "D024"])

    def test_markdown_one_table_per_program(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "CHANGES.md")
            code, out, _ = run("diff", "--format", "md", "--out", path, V1, V2)
            with open(path, encoding="utf-8") as f:
                md = f.read()
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(md.count("| Code | Object | Field | Old | New |"), 3)
        for title in ("## Controller scope", "## Program MainProgram", "## Program Packaging"):
            self.assertIn(title, md)
        with open(V1, "rb") as f:
            self.assertIn(hashlib.sha256(f.read()).hexdigest(), md)


if __name__ == "__main__":
    unittest.main()
