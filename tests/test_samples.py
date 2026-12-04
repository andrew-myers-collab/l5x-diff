import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from l5x_diff.compare import compare
from l5x_diff.reader import read_file
from tests.helpers import ROOT

GEN = ROOT / "tools" / "gen_samples.py"

# The planted changes from line_v1 to line_v2. The README holds the same list.
EXPECTED = [
    ("D001", "Aux_Run", "added"),
    ("D002", "Old_Spare", "removed"),
    ("D003", "Line_Speed", "DataType"),
    ("D004", "HMI_Setpoint", "description"),
    ("D005", "Motor_Run", "name"),
    ("D030", "Tank_Level_Alm", "H"),
    ("D031", "Tank_Level_Alm", "LLEnabled"),
    ("D040", "Recipe_Data", "added"),
    ("D050", "DEMO_PLC1", "SoftwareRevision"),
    ("D025", "MainProgram/Calc line - -> 4", "added"),
    ("D027", "MainProgram/Calc line 0 -> 0", "text"),
    ("D013", "MainProgram/Diag", "added"),
    ("D020", "MainProgram/MainRoutine rung - -> 2", "added"),
    ("D021", "MainProgram/MainRoutine rung 5 -> -", "removed"),
    ("D022", "MainProgram/MainRoutine rung 4 -> 5", "text"),
    ("D023", "MainProgram/MainRoutine rung 3 -> 4", "comment"),
    ("D024", "MainProgram/MainRoutine rung 6 -> 8", "moved"),
    ("D014", "MainProgram/OldTest", "removed"),
    ("D012", "Packaging", "description"),
]


def generate(out_dir):
    subprocess.run([sys.executable, str(GEN), str(out_dir)], check=True, capture_output=True)


class SampleTests(unittest.TestCase):
    def test_generator_deterministic(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            generate(a)
            generate(b)
            names = sorted(p.name for p in Path(a).iterdir())
            self.assertEqual(names, ["bad_dtd.L5X", "line_v1.L5X", "line_v1_reformatted.L5X", "line_v2.L5X"])
            for name in names:
                self.assertEqual((Path(a) / name).read_bytes(), (Path(b) / name).read_bytes(), name)

    def test_demo_changes(self):
        with tempfile.TemporaryDirectory() as d:
            generate(d)
            old, _ = read_file(str(Path(d) / "line_v1.L5X"))
            new, _ = read_file(str(Path(d) / "line_v2.L5X"))
        got = [(c.code, c.path, c.field) for c in compare(old, new)]
        self.assertEqual(got, EXPECTED)
        detail = [c.detail for c in compare(old, new) if c.code == "D022"]
        self.assertEqual(detail, ["+Aux_Run -Motor_Run"])


if __name__ == "__main__":
    unittest.main()
