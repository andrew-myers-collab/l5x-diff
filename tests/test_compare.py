import copy
import unittest

from l5x_diff.compare import compare
from l5x_diff.model import Program, Routine, Rung, Tag
from tests.helpers import project


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.old = project()
        self.new = copy.deepcopy(self.old)
        self.prog = self.new.programs["mainprogram"]

    def changes(self, **kw):
        return [(c.code, c.path, c.field) for c in compare(self.old, self.new, **kw)]

    def test_no_change(self):
        self.assertEqual(self.changes(), [])

    def test_d001_tag_added(self):
        self.new.tags["aux_run"] = Tag("Aux_Run", "", "Base", "BOOL")
        self.assertEqual(self.changes(), [("D001", "Aux_Run", "added")])

    def test_d002_tag_removed(self):
        del self.prog.tags["step"]
        self.assertEqual(self.changes(), [("D002", "MainProgram/Step", "removed")])

    def test_d003_tag_attribute_changed(self):
        self.new.tags["start_pb"].data_type = "DINT"
        self.new.tags["start_pb"].external_access = "Read Only"
        self.assertEqual(self.changes(), [("D003", "Start_PB", "DataType"), ("D003", "Start_PB", "ExternalAccess")])

    def test_d004_tag_description_changed(self):
        self.new.tags["start_pb"].description = "Green start button"
        self.assertEqual(self.changes(), [("D004", "Start_PB", "description")])
        self.assertEqual(self.changes(ignore_descriptions=True), [])

    def test_d005_tag_name_case(self):
        self.new.tags["start_pb"].name = "START_PB"
        self.assertEqual(self.changes(), [("D005", "START_PB", "name")])

    def test_quiet_case_insensitive_match(self):
        self.new.tags["start_pb"].data_type = "bool"
        self.prog.routines["mainroutine"].type = "rll"
        self.assertEqual(self.changes(), [])

    def test_d010_program_added(self):
        self.new.programs["extra"] = Program("Extra", "", {}, {"r": Routine("R", rungs=[Rung(0, "", "NOP();")])})
        self.assertEqual(self.changes(), [("D010", "Extra", "added")])

    def test_d011_program_removed(self):
        del self.new.programs["mainprogram"]
        self.assertEqual(self.changes(), [("D011", "MainProgram", "removed")])

    def test_d012_program_description(self):
        self.prog.description = "Main program, new text"
        self.assertEqual(self.changes(), [("D012", "MainProgram", "description")])

    def test_d013_routine_added(self):
        self.prog.routines["diag"] = Routine("Diag", "RLL", rungs=[Rung(0, "", "NOP();"), Rung(1, "", "NOP();")])
        self.assertEqual(self.changes(), [("D013", "MainProgram/Diag", "added")])

    def test_d014_routine_removed(self):
        del self.prog.routines["calc"]
        self.assertEqual(self.changes(), [("D014", "MainProgram/Calc", "removed")])

    def test_d015_routine_type_changed(self):
        self.prog.routines["calc"].type = "FBD"
        self.assertEqual(self.changes(), [("D015", "MainProgram/Calc", "type")])

    def test_d016_routine_description(self):
        self.prog.routines["mainroutine"].description = "Other text"
        self.assertEqual(self.changes(), [("D016", "MainProgram/MainRoutine", "description")])

    def test_d023_rung_comment(self):
        self.prog.routines["mainroutine"].rungs[0].comment = "Start  the line"
        self.assertEqual(self.changes(), [("D023", "MainProgram/MainRoutine rung 0 -> 0", "comment")])
        self.assertEqual(self.changes(ignore_comments=True), [])

    def test_d028_fbd_hash(self):
        self.old.programs["mainprogram"].routines["f"] = Routine("F", "FBD", raw_hash="a" * 64)
        self.prog.routines["f"] = Routine("F", "FBD", raw_hash="b" * 64)
        self.assertEqual(self.changes(), [("D028", "MainProgram/F", "content")])

    def test_d030_alarm_message(self):
        self.new.tags["tank_alm"].alarm.messages["H"] = "Level high, check valve"
        self.assertEqual(self.changes(), [("D030", "Tank_Alm", "H")])

    def test_d031_alarm_limit_enable(self):
        self.new.tags["tank_alm"].alarm.enabled_limits = {"HH", "LL"}
        self.assertEqual(self.changes(), [("D031", "Tank_Alm", "HEnabled"), ("D031", "Tank_Alm", "LLEnabled")])

    def test_d040_datatype(self):
        self.new.datatypes = {"udt_b": "UDT_B"}
        self.assertEqual(self.changes(), [("D040", "UDT_A", "removed"), ("D040", "UDT_B", "added")])

    def test_d041_aoi(self):
        self.new.aois["aoi_b"] = "AOI_B"
        self.assertEqual(self.changes(), [("D041", "AOI_B", "added")])

    def test_d050_controller_attribute(self):
        self.new.attrs["SoftwareRevision"] = "34.01"
        self.assertEqual(self.changes(), [("D050", "DEMO_PLC9", "SoftwareRevision")])


if __name__ == "__main__":
    unittest.main()
