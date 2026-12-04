import os
import tempfile
import unittest
from unittest import mock

from l5x_diff import reader
from l5x_diff.reader import L5XError, parse_bytes, read_file
from tests.helpers import l5x


class ReaderTests(unittest.TestCase):
    def test_root_and_target_type(self):
        self.assertEqual(parse_bytes(l5x()).controller, "DEMO_PLC9")
        with self.assertRaises(L5XError):
            parse_bytes(l5x(root="OtherRoot"))
        with self.assertRaises(L5XError):
            parse_bytes(l5x(target="Program"))
        with self.assertRaises(L5XError):
            parse_bytes(b"<RSLogix5000Content><not closed")

    def test_dtd_refused(self):
        data = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e "boom">]>' + l5x().split(b"?>", 1)[1]
        with self.assertRaisesRegex(L5XError, "DTD"):
            parse_bytes(data)

    def test_size_cap(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "big.L5X")
            with open(path, "wb") as f:
                f.write(l5x())
            with mock.patch.object(reader, "MAX_BYTES", 10):
                with self.assertRaisesRegex(L5XError, "50 MB"):
                    read_file(path)
            self.assertEqual(read_file(path)[0].controller, "DEMO_PLC9")

    def test_tags_in_both_scopes(self):
        body = ('<Tags><Tag Name="Run" TagType="Base" DataType="BOOL" ExternalAccess="Read/Write">'
                '<Description><![CDATA[ Run  bit ]]></Description></Tag></Tags>'
                '<Programs><Program Name="P1"><Tags><Tag Name="Step" TagType="Alias" DataType="DINT" '
                'AliasFor="Run"/></Tags></Program></Programs>')
        p = parse_bytes(l5x(body))
        self.assertEqual(p.tags["run"].description, "Run bit")
        self.assertEqual(p.tags["run"].scope, "")
        step = p.programs["p1"].tags["step"]
        self.assertEqual((step.scope, step.tag_type, step.alias_for), ("P1", "Alias", "Run"))

    def test_alarm_messages_and_enables(self):
        body = ('<Tags><Tag Name="Alm" DataType="ALARM_ANALOG"><Data Format="Alarm">'
                '<AlarmAnalogParameters HHEnabled="true" HEnabled="false" LEnabled="true" LLEnabled="false"/>'
                '<AlarmConfig><Messages><Message Type="HH"><Text Lang="en-US"><![CDATA[Very high]]></Text>'
                '</Message><Message Type="L"><Text>Low</Text></Message></Messages></AlarmConfig>'
                '</Data></Tag></Tags>')
        alarm = parse_bytes(l5x(body)).tags["alm"].alarm
        self.assertEqual(alarm.enabled_limits, {"HH", "L"})
        self.assertEqual(alarm.messages, {"HH": "Very high", "L": "Low"})

    def test_rung_comment_and_text(self):
        body = ('<Programs><Program Name="P"><Routines><Routine Name="R" Type="RLL"><RLLContent>'
                '<Rung Number="4" Type="N"><Comment><![CDATA[Start the main motor]]></Comment>'
                '<Text><![CDATA[XIC(Start_PB)OTE(Motor_Run);]]></Text></Rung>'
                '<Rung Number="5"><Text>\n  XIC(A)   OTE(B);\n</Text></Rung>'
                '</RLLContent></Routine></Routines></Program></Programs>')
        rungs = parse_bytes(l5x(body)).programs["p"].routines["r"].rungs
        self.assertEqual((rungs[0].number, rungs[0].comment, rungs[0].text),
                         (4, "Start the main motor", "XIC(Start_PB)OTE(Motor_Run);"))
        self.assertEqual((rungs[1].comment, rungs[1].text), ("", "XIC(A) OTE(B);"))

    def test_fbd_hash_stable_under_attribute_reorder(self):
        a = ('<Programs><Program Name="P"><Routines><Routine Name="F" Type="FBD">'
             '<FBDContent SheetSize="Letter"><Sheet Number="1"><IRef ID="0" X="1" Operand="A"/></Sheet>'
             '</FBDContent></Routine></Routines></Program></Programs>')
        b = ('<Programs><Program Name="P"><Routines><Routine Type="FBD" Name="F">\n  '
             '<FBDContent SheetSize="Letter">\n    <Sheet Number="1">\n      <IRef Operand="A" X="1" ID="0"/>'
             '\n    </Sheet>\n  </FBDContent>\n</Routine></Routines></Program></Programs>')
        c = a.replace('X="1"', 'X="2"')
        h = [parse_bytes(l5x(x)).programs["p"].routines["f"].raw_hash for x in (a, b, c)]
        self.assertEqual(h[0], h[1])
        self.assertNotEqual(h[0], h[2])
        self.assertEqual(len(h[0]), 64)


if __name__ == "__main__":
    unittest.main()
