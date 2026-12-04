import unittest

from l5x_diff.align import align
from l5x_diff.compare import diff_items
from l5x_diff.model import Rung


def rungs(*texts):
    return [Rung(i, "", t) for i, t in enumerate(texts)]


def codes(old, new):
    return [(c.code, c.old_no, c.new_no) for c in diff_items("rung", "P/R", old, new)]


class AlignTests(unittest.TestCase):
    def test_equal_lists(self):
        old = rungs("XIC(A)OTE(B);", "XIC(C)OTE(D);")
        self.assertEqual([op for op, _, _ in align(old, rungs(*[r.text for r in old]))], ["equal", "equal"])
        self.assertEqual(codes(old, old), [])

    def test_insert_in_middle_gives_one_record(self):
        old = rungs("XIC(A)OTE(B);", "XIC(C)OTE(D);", "XIC(E)OTE(F);", "XIC(G)OTE(H);")
        new = rungs("XIC(A)OTE(B);", "GRT(Level,50)OTE(High);", "XIC(C)OTE(D);", "XIC(E)OTE(F);", "XIC(G)OTE(H);")
        self.assertEqual(codes(old, new), [("D020", -1, 1)])

    def test_delete(self):
        old = rungs("XIC(A)OTE(B);", "XIC(C)OTE(D);", "XIC(E)OTE(F);")
        new = rungs("XIC(A)OTE(B);", "XIC(E)OTE(F);")
        self.assertEqual(codes(old, new), [("D021", 1, -1)])

    def test_replace_pair_above_ratio(self):
        old = rungs("XIC(A)OTE(B);", "XIC(Guard_OK)OTE(Motor_Run);")
        new = rungs("XIC(A)OTE(B);", "XIC(Guard_OK)OTE(Aux_Run);")
        out = diff_items("rung", "P/R", old, new)
        self.assertEqual([(c.code, c.old_no, c.new_no, c.detail) for c in out],
                         [("D022", 1, 1, "+Aux_Run -Motor_Run")])

    def test_replace_pair_below_ratio(self):
        old = rungs("XIC(A)OTE(B);", "XIC(Guard_OK)OTE(Motor_Run);")
        new = rungs("XIC(A)OTE(B);", "MOV(99,Count);")
        self.assertEqual(sorted(codes(old, new)), [("D020", -1, 1), ("D021", 1, -1)])

    def test_uneven_replace_block(self):
        old = rungs("NOP();", "XIC(Guard_OK)OTE(Motor_Run);", "MOV(1,X);", "MOV(2,Y);", "XIC(Z)OTE(Q);")
        new = rungs("NOP();", "XIC(Guard_OK)OTE(Aux_Run);", "XIC(Z)OTE(Q);")
        self.assertEqual(sorted(codes(old, new)), [("D021", 2, -1), ("D021", 3, -1), ("D022", 1, 1)])

    def test_move_detection(self):
        old = rungs("XIC(A)OTE(B);", "XIC(C)OTE(D);", "XIC(E)OTE(F);", "XIC(G)OTE(H);")
        new = rungs("XIC(A)OTE(B);", "XIC(E)OTE(F);", "XIC(G)OTE(H);", "XIC(C)OTE(D);")
        self.assertEqual(codes(old, new), [("D024", 1, 3)])

    def test_two_equal_rungs_moved_in_order(self):
        old = rungs("NOP();", "NOP();", "XIC(A)OTE(B);", "XIC(C)OTE(D);", "XIC(E)OTE(F);")
        new = rungs("XIC(A)OTE(B);", "XIC(C)OTE(D);", "XIC(E)OTE(F);", "NOP();", "NOP();")
        self.assertEqual(codes(old, new), [("D024", 0, 3), ("D024", 1, 4)])

    def test_whitespace_only_change_gives_no_record(self):
        old = rungs("XIC(A) OTE(B);", "XIC(C)OTE(D);")
        new = rungs("  XIC(A)    OTE(B);\n", "XIC(C)OTE(D);")
        self.assertEqual(codes(old, new), [])

    def test_empty_routine(self):
        self.assertEqual(align([], []), [])
        self.assertEqual(codes([], rungs("XIC(A)OTE(B);")), [("D020", -1, 0)])
        self.assertEqual(codes(rungs("XIC(A)OTE(B);"), []), [("D021", 0, -1)])


if __name__ == "__main__":
    unittest.main()
