"""Read one L5X controller export into the model."""
import copy
import hashlib
import os
import re
import xml.etree.ElementTree as ET

from .model import Alarm, Line, Program, Project, Routine, Rung, Tag, norm

MAX_BYTES = 50 * 1024 * 1024
LIMITS = ("HH", "H", "L", "LL")
CONTROLLER_ATTRS = ("ProcessorType", "MajorRev", "MinorRev")
_DTD = re.compile(rb"<!\s*(DOCTYPE|ENTITY)", re.I)


class L5XError(Exception):
    """The file is not readable as an L5X controller export (code D090)."""


def read_file(path):
    """Return (Project, SHA-256 hex of the file bytes). Raise L5XError on any problem."""
    name = os.path.basename(path)
    try:
        if os.path.getsize(path) > MAX_BYTES:
            raise L5XError(f"{name}: file is over 50 MB")
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        raise L5XError(f"{name}: cannot read file ({e.strerror or e})") from None
    return parse_bytes(data, name), hashlib.sha256(data).hexdigest()


def parse_bytes(data, name="input"):
    """Parse L5X bytes. Refuse DTDs, entities, and non UTF-8 input."""
    if b"\x00" in data:
        raise L5XError(f"{name}: only UTF-8 files are read")
    if _DTD.search(data):
        raise L5XError(f"{name}: DTD or entity declaration refused")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise L5XError(f"{name}: bad XML ({e})") from None
    if root.tag != "RSLogix5000Content":
        raise L5XError(f"{name}: root element is {root.tag}, not RSLogix5000Content")
    if root.get("TargetType") != "Controller":
        raise L5XError(f"{name}: TargetType is {root.get('TargetType')!r}, not 'Controller'")
    ctl = root.find("Controller")
    if ctl is None:
        raise L5XError(f"{name}: no Controller element")

    proj = Project(controller=ctl.get("Name", ""))
    proj.attrs["SoftwareRevision"] = root.get("SoftwareRevision", "")
    for a in CONTROLLER_ATTRS:
        proj.attrs[a] = ctl.get(a, "")
    proj.datatypes = _names(ctl, "DataTypes/DataType")
    proj.aois = _names(ctl, "AddOnInstructionDefinitions/AddOnInstructionDefinition")
    proj.tags = _tags(ctl, "")
    for p in ctl.findall("Programs/Program"):
        prog = Program(p.get("Name", ""), _text(p, "Description"))
        prog.tags = _tags(p, prog.name)
        for r in p.findall("Routines/Routine"):
            rt = _routine(r, name)
            prog.routines[rt.name.lower()] = rt
        proj.programs[prog.name.lower()] = prog
    return proj


def _text(el, path):
    child = el.find(path)
    return norm("".join(child.itertext())) if child is not None else ""


def _names(el, path):
    return {x.get("Name", "").lower(): x.get("Name", "") for x in el.findall(path)}


def _tags(el, scope):
    out = {}
    for t in el.findall("Tags/Tag"):
        dt = t.get("DataType", "")
        tag = Tag(t.get("Name", ""), scope, t.get("TagType", ""), dt, t.get("AliasFor", ""),
                  t.get("ExternalAccess", ""), _text(t, "Description"))
        if dt.upper() in ("ALARM_DIGITAL", "ALARM_ANALOG"):
            tag.alarm = _alarm(t, dt.upper())
        out[tag.name.lower()] = tag
    return out


def _alarm(el, kind):
    alarm = Alarm(kind)
    for data in el.findall("Data"):
        if data.get("Format") != "Alarm":
            continue
        for p in data.iter("AlarmAnalogParameters"):
            alarm.enabled_limits |= {x for x in LIMITS if p.get(x + "Enabled", "").lower() == "true"}
        for m in data.findall("AlarmConfig/Messages/Message"):
            alarm.messages[m.get("Type", "")] = _text(m, "Text")
    return alarm


def _number(el, name):
    try:
        return int(el.get("Number", ""))
    except ValueError:
        raise L5XError(f"{name}: bad Number {el.get('Number')!r} in {el.tag}") from None


def _routine(r, name):
    rt = Routine(r.get("Name", ""), r.get("Type", ""), _text(r, "Description"))
    kind = rt.type.upper()
    if kind == "RLL":
        rt.rungs = [Rung(_number(x, name), _text(x, "Comment"), _text(x, "Text"))
                    for x in r.findall("RLLContent/Rung")]
    elif kind == "ST":
        rt.lines = [Line(_number(x, name), norm("".join(x.itertext())))
                    for x in r.findall("STContent/Line")]
    else:
        content = next((c for c in r if c.tag.endswith("Content")), None)
        rt.raw_hash = content_hash(content) if content is not None else ""
    return rt


def content_hash(el):
    """SHA-256 of the canonical XML (C14N 2.0) of one element. Attribute order has no effect."""
    el = copy.copy(el)
    el.tail = None
    canon = ET.canonicalize(ET.tostring(el, encoding="unicode"), strip_text=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()
