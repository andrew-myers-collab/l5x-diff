"""Shared test data."""
from pathlib import Path

from l5x_diff.model import Alarm, Line, Program, Project, Routine, Rung, Tag

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"


def l5x(body="", root="RSLogix5000Content", target="Controller"):
    """Return the bytes of a small L5X file with body inside the Controller element."""
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<{root} SchemaRevision="1.0" SoftwareRevision="33.01" '
            f'TargetType="{target}"><Controller Name="DEMO_PLC9" ProcessorType="DEMO-CPU" MajorRev="33" '
            f'MinorRev="1">{body}</Controller></{root}>').encode("utf-8")


def project():
    """A small project for compare tests. Each test changes a copy."""
    alarm = Alarm("ALARM_ANALOG", {"H": "Level high", "LL": "Level low low"}, {"HH", "H"})
    tags = {
        "start_pb": Tag("Start_PB", "", "Base", "BOOL", "", "Read/Write", "Start button"),
        "tank_alm": Tag("Tank_Alm", "", "Base", "ALARM_ANALOG", "", "Read/Write", "", alarm),
    }
    main = Routine("MainRoutine", "RLL", "Main logic",
                   rungs=[Rung(0, "Start", "XIC(Start_PB)OTE(Run);"), Rung(1, "", "XIC(Run)OTE(Lamp);")])
    calc = Routine("Calc", "ST", "", lines=[Line(0, "A := B;")])
    prog = Program("MainProgram", "Main program",
                   {"step": Tag("Step", "MainProgram", "Base", "DINT", "", "Read/Write", "")},
                   {"mainroutine": main, "calc": calc})
    return Project("DEMO_PLC9", {"SoftwareRevision": "33.01", "ProcessorType": "DEMO-CPU", "MajorRev": "33",
                                 "MinorRev": "1"},
                   {"udt_a": "UDT_A"}, {"aoi_a": "AOI_A"}, tags, {"mainprogram": prog})
