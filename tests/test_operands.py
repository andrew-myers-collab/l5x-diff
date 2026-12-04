import unittest

from l5x_diff.operands import operand_detail, operands


class OperandTests(unittest.TestCase):
    def test_mnemonic_skipped(self):
        self.assertEqual(operands("XIC(Start_PB)XIO(Stop_PB)OTE(Motor_Run);"), {"Start_PB", "Stop_PB", "Motor_Run"})
        self.assertEqual(operands("GRT(Tank_Level,80.0)MOV(1e5,X);"), {"Tank_Level", "X"})

    def test_dotted_member_kept(self):
        self.assertEqual(operands("XIC(Pack_Counter.DN)RES(Pack_Counter);"), {"Pack_Counter.DN", "Pack_Counter"})

    def test_detail_sort_order(self):
        old = "XIC(b_Tag)XIC(Zeta)OTE(Motor_Run);"
        new = "XIC(alpha)XIC(Zeta)XIC(Aux_Run)OTE(Beta);"
        self.assertEqual(operand_detail(old, new), "+alpha +Aux_Run +Beta -b_Tag -Motor_Run")
        self.assertEqual(operand_detail("XIC(motor_run);", "XIC(Motor_Run);"), "")


if __name__ == "__main__":
    unittest.main()
