"""Write the synthetic L5X sample files. Standard library only; the bytes are the same on each run.

Usage: python tools/gen_samples.py [OUT_DIR]   (default: samples/ next to this folder)
"""
import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr


def E(tag, attrs=None, *children, text=None):
    """One XML node: (tag, attributes, children, text)."""
    return (tag, dict(attrs or {}), list(children), text)


class Writer:
    """Render nodes. The messy style reverses attributes, mixes CDATA and plain text, and adds whitespace."""

    def __init__(self, messy=False):
        self.messy = messy
        self.count = 0

    def text(self, s):
        if not self.messy:
            return f"<![CDATA[{s}]]>"
        self.count += 1
        s = "\n      " + s.replace(" ", "   ") + "   \n    "
        return escape(s) if self.count % 2 else f"<![CDATA[{s}]]>"

    def render(self, node, depth=0):
        tag, attrs, children, text = node
        ind = ("    " if self.messy else "  ") * depth
        items = list(attrs.items())
        if self.messy:
            items.reverse()
        a = "".join(f" {k}={quoteattr(v)}" for k, v in items)
        gap = "\n" if self.messy else ""
        if text is not None:
            return f"{ind}<{tag}{a}>{self.text(text)}</{tag}>\n{gap}"
        if not children:
            return f"{ind}<{tag}{a}/>\n"
        inner = "".join(self.render(c, depth + 1) for c in children)
        return f"{ind}<{tag}{a}>\n{inner}{ind}</{tag}>\n{gap}"


def desc(s):
    return E("Description", text=s)


def tag(name, dt, description=None, access="Read/Write"):
    kids = [desc(description)] if description else []
    kids.append(E("Data", {"Format": "Decorated"}, E("DataValue", {"DataType": dt, "Radix": "Decimal", "Value": "0"})))
    return E("Tag", {"Name": name, "TagType": "Base", "DataType": dt, "ExternalAccess": access}, *kids)


def rung(n, text, comment=None):
    kids = [E("Comment", text=comment)] if comment else []
    kids.append(E("Text", text=text))
    return E("Rung", {"Number": str(n), "Type": "N"}, *kids)


def rll(name, description, rungs):
    return E("Routine", {"Name": name, "Type": "RLL"}, desc(description),
             E("RLLContent", {}, *[rung(i, t, c) for i, (t, c) in enumerate(rungs)]))


def st(name, description, lines):
    return E("Routine", {"Name": name, "Type": "ST"}, desc(description),
             E("STContent", {}, *[E("Line", {"Number": str(i)}, text=t) for i, t in enumerate(lines)]))


def udt(name, member):
    return E("DataType", {"Name": name, "Family": "NoFamily", "Class": "User"},
             E("Members", {}, E("Member", {"Name": member, "DataType": "REAL", "Dimension": "0",
                                           "Radix": "Float", "Hidden": "false", "ExternalAccess": "Read/Write"})))


def analog_alarm(v):
    msgs = [("HH", "Tank level high high"),
            ("H", "Tank level high" if v == 1 else "Tank level high - check inlet valve"),
            ("L", "Tank level low"), ("LL", "Tank level low low")]
    params = {"EnableIn": "false", "HHEnabled": "true", "HEnabled": "true", "LEnabled": "true",
              "LLEnabled": "false" if v == 1 else "true",
              "HHLimit": "95.0", "HLimit": "85.0", "LLimit": "15.0", "LLLimit": "5.0"}
    return E("Tag", {"Name": "Tank_Level_Alm", "TagType": "Base", "DataType": "ALARM_ANALOG", "ExternalAccess": "Read/Write"},
             desc("Tank level alarm"),
             E("Data", {"Format": "Alarm"}, E("AlarmAnalogParameters", params),
               E("AlarmConfig", {}, E("Messages", {}, *[
                   E("Message", {"Type": t}, E("Text", {"Lang": "en-US"}, text=m)) for t, m in msgs]))))


def digital_alarm():
    return E("Tag", {"Name": "Door_Alm", "TagType": "Base", "DataType": "ALARM_DIGITAL", "ExternalAccess": "Read/Write"},
             E("Data", {"Format": "Alarm"}, E("AlarmDigitalParameters", {"Severity": "500", "Latched": "false"}),
               E("AlarmConfig", {}, E("Messages", {}, E("Message", {"Type": "DM"},
                                                          E("Text", {"Lang": "en-US"}, text="Guard door open"))))))


def main_rungs(v):
    r = {
        0: ("XIC(Start_PB)XIO(Stop_PB)OTL(Line_Enable);", "Start the line"),
        1: ("XIC(Line_Enable)OTE(Line_Ready);", None),
        2: ("XIC(Line_Ready)MOV(HMI_Setpoint,Line_Speed);", "Copy the operator setpoint"),
        3: ("XIC(Line_Ready)XIC(Door_Closed)OTE(Guard_OK);", "Guard check"),
        4: ("XIC(Guard_OK)OTE(Motor_Run);", "Start the main motor"),
        5: ("XIC(Old_Spare)OTE(Spare_Out);", "Spare output, not used"),
        6: ("GRT(Tank_Level,80.0)OTE(Tank_High);", "Tank high level"),
        7: ("XIC(Fault_Reset)OTU(Fault_Latch);", None),
        8: ("XIC(Motor_Run)XIC(Line_Ready)OTE(Run_Lamp);", "Run lamp"),
        9: ("XIO(Fault_Latch)OTE(Line_Healthy);", None),
    }
    if v == 1:
        return [r[i] for i in range(10)]
    new2 = ("XIC(Line_Enable)ONS(Start_Storage)OTE(Start_Pulse);", "Start pulse for the counter")
    r3 = (r[3][0], "Guard door check before start")
    r4 = ("XIC(Guard_OK)OTE(Aux_Run);", r[4][1])
    return [r[0], r[1], new2, r[2], r3, r4, r[7], r[8], r[6], r[9]]


def calc_lines(v):
    lines = ["Line_Rate := Line_Speed * 2;", "IF Line_Rate > 100 THEN", "    Rate_High := 1;", "END_IF;"]
    if v == 2:
        lines[0] = "Line_Rate := Line_Speed * 3;"
        lines.append("Calc_Done := 1;")
    return lines


def fbd():
    return E("Routine", {"Name": "Pack_FBD", "Type": "FBD"}, desc("Pack total"),
             E("FBDContent", {"SheetSize": "Letter", "SheetOrientation": "Landscape"},
               E("Sheet", {"Number": "1"},
                 E("IRef", {"ID": "0", "X": "100", "Y": "120", "Operand": "Pack_Count", "HideDesc": "false"}),
                 E("Block", {"Type": "ADD", "ID": "1", "X": "240", "Y": "100", "Operand": "Pack_Add"}),
                 E("ORef", {"ID": "2", "X": "400", "Y": "120", "Operand": "Pack_Total", "HideDesc": "false"}),
                 E("Wire", {"FromID": "0", "ToID": "1", "ToParam": "SourceA"}),
                 E("Wire", {"FromID": "1", "FromParam": "Dest", "ToID": "2"}))))


def project(v):
    rev = "33.01" if v == 1 else "34.01"
    datatypes = [udt("Motor_Data", "Speed")] + ([udt("Recipe_Data", "Target")] if v == 2 else [])
    tags = [
        tag("Aux_Run", "BOOL", "Auxiliary motor run") if v == 2 else None,
        digital_alarm(),
        tag("HMI_Setpoint", "REAL", "Line speed setpoint from HMI" if v == 1
            else "Line speed setpoint from operator panel"),
        tag("Line_Speed", "INT" if v == 1 else "DINT", "Line speed"),
        tag("motor_run" if v == 1 else "Motor_Run", "BOOL", "Main motor run"),
        tag("Old_Spare", "BOOL") if v == 1 else None,
        tag("Start_PB", "BOOL", "Start push button", "Read Only"),
        tag("Stop_PB", "BOOL", "Stop push button", "Read Only"),
        tag("Tank_Level", "REAL", "Tank level in percent"),
        analog_alarm(v),
    ]
    main_routines = [st("Calc", "Rate calculation", calc_lines(v))]
    if v == 2:
        main_routines.append(rll("Diag", "Diagnostics", [("XIC(Diag_Request)OTE(Diag_Active);", None)]))
    main_routines.append(rll("MainRoutine", "Main line logic", main_rungs(v)))
    if v == 1:
        main_routines.append(rll("OldTest", "Old test logic", [("XIC(Test_Bit)OTE(Test_Out);", None)]))
    programs = [
        E("Program", {"Name": "MainProgram", "TestEdits": "false", "MainRoutineName": "MainRoutine", "Disabled": "false"},
          desc("Main line control"), E("Tags", {}, tag("Step_No", "DINT", "Sequence step")),
          E("Routines", {}, *main_routines)),
        E("Program", {"Name": "Packaging", "TestEdits": "false", "MainRoutineName": "Pack_Main", "Disabled": "false"},
          desc("Case packer" if v == 1 else "Case packer and labeler"),
          E("Tags", {}, tag("Pack_Count", "DINT"), tag("Pack_Total", "DINT")),
          E("Routines", {}, rll("Pack_Main", "Pack logic", [("XIC(Line_Ready)CTU(Pack_Counter,?,?);", "Count cases"),
                                                            ("XIC(Pack_Counter.DN)RES(Pack_Counter);", None)]),
            fbd())),
    ]
    controller = E("Controller", {"Use": "Target", "Name": "DEMO_PLC1", "ProcessorType": "DEMO-CPU-100",
                                  "MajorRev": "33", "MinorRev": "11"},
                   desc("Demo packaging line (synthetic)"),
                   E("DataTypes", {}, *datatypes),
                   E("AddOnInstructionDefinitions", {}, E("AddOnInstructionDefinition", {"Name": "Valve_Ctrl", "Revision": "1.0"},
                                                          desc("Open and close one valve"))),
                   E("Tags", {}, *[t for t in tags if t]),
                   E("Programs", {}, *programs))
    return E("RSLogix5000Content", {"SchemaRevision": "1.0", "SoftwareRevision": rev, "TargetName": "DEMO_PLC1",
                                    "TargetType": "Controller", "ContainsContext": "false",
                                    "ExportDate": "Thu Jan 01 00:00:00 2026"}, controller)


DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

BAD_DTD = DECL + """<!DOCTYPE RSLogix5000Content [
  <!ENTITY demo "expanded text">
]>
<RSLogix5000Content SchemaRevision="1.0" SoftwareRevision="33.01" TargetType="Controller">
  <Controller Name="DEMO_PLC1">&demo;</Controller>
</RSLogix5000Content>
"""


def main(argv):
    out = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent / "samples"
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "line_v1.L5X": DECL + Writer().render(project(1)),
        "line_v2.L5X": DECL + Writer().render(project(2)),
        "line_v1_reformatted.L5X": DECL + "\n" + Writer(messy=True).render(project(1)),
        "bad_dtd.L5X": BAD_DTD,
    }
    for name, text in files.items():
        with open(out / name, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"wrote samples/{name}" if len(argv) <= 1 else f"wrote {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
