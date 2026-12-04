"""Compare two projects and make one Change record per real change."""
from .align import align
from .model import Change
from .operands import operand_detail

KINDS = ("controller", "tag", "program", "routine", "rung", "line", "alarm", "datatype", "aoi")

CODES = {
    "D001": ("tag", "tag added"),
    "D002": ("tag", "tag removed"),
    "D003": ("tag", "tag attribute changed (TagType, DataType, AliasFor, ExternalAccess)"),
    "D004": ("tag", "tag description changed"),
    "D005": ("tag", "tag name changed only in letter case"),
    "D010": ("program", "program added"),
    "D011": ("program", "program removed"),
    "D012": ("program", "program description changed"),
    "D013": ("routine", "routine added"),
    "D014": ("routine", "routine removed"),
    "D015": ("routine", "routine type changed (no rung compare)"),
    "D016": ("routine", "routine description changed"),
    "D020": ("rung", "rung added"),
    "D021": ("rung", "rung removed"),
    "D022": ("rung", "rung text changed (detail lists +added and -removed operands)"),
    "D023": ("rung", "rung comment changed"),
    "D024": ("rung", "rung (or ST line) moved: same text, new position"),
    "D025": ("line", "ST line added"),
    "D026": ("line", "ST line removed"),
    "D027": ("line", "ST line changed"),
    "D028": ("routine", "FBD or SFC content changed (canonical XML hash compare)"),
    "D030": ("alarm", "alarm message text changed (one record per message type)"),
    "D031": ("alarm", "alarm limit enable changed (one record per limit)"),
    "D040": ("datatype", "data type added or removed"),
    "D041": ("aoi", "add-on instruction added or removed"),
    "D050": ("controller", "controller attribute changed"),
    "D090": ("file", "file not readable as L5X (exit 2, no report)"),
}

TAG_FIELDS = (("TagType", "tag_type"), ("DataType", "data_type"),
              ("AliasFor", "alias_for"), ("ExternalAccess", "external_access"))
LIMITS = ("HH", "H", "L", "LL")
CONTROLLER_ATTRS = ("SoftwareRevision", "ProcessorType", "MajorRev", "MinorRev")
RUNG_CODES = {"add": "D020", "remove": "D021", "change": "D022", "move": "D024"}
LINE_CODES = {"add": "D025", "remove": "D026", "change": "D027", "move": "D024"}
OP_FIELD = {"add": "added", "remove": "removed", "change": "text", "move": "moved"}


def compare(old, new, ignore_comments=False, ignore_descriptions=False, only=None):
    """Return the sorted list of Change records from project old to project new."""
    out = []
    for name in CONTROLLER_ATTRS:
        a, b = old.attrs.get(name, ""), new.attrs.get(name, "")
        if a != b:
            out.append(Change("D050", "controller", new.controller or old.controller, name, a, b, f"{a} -> {b}"))
    out += _names("D040", "datatype", old.datatypes, new.datatypes)
    out += _names("D041", "aoi", old.aois, new.aois)
    out += _tags(old.tags, new.tags, "")
    for key in sorted(old.programs.keys() | new.programs.keys()):
        a, b = old.programs.get(key), new.programs.get(key)
        if b is None:
            out.append(Change("D011", "program", a.name, "removed", a.name, "", program=a.name))
        elif a is None:
            out.append(Change("D010", "program", b.name, "added", "", b.name, program=b.name))
        else:
            if a.description != b.description:
                out.append(Change("D012", "program", b.name, "description", a.description, b.description,
                                  _quoted(a.description, b.description), program=b.name))
            out += _tags(a.tags, b.tags, b.name)
            out += _routines(a, b)

    drop = set()
    if ignore_comments:
        drop.add("D023")
    if ignore_descriptions:
        drop |= {"D004", "D012", "D016"}
    out = [c for c in out if c.code not in drop and (not only or c.kind in only)]
    return sorted(out, key=sort_key)


def sort_key(c):
    """Program (controller scope first), routine, code, old number, new number."""
    return (c.program != "", c.program.lower(), c.routine.lower(), c.code,
            c.old_no, c.new_no, c.path.lower(), c.field)


def _quoted(a, b):
    return f'"{a}" -> "{b}"'


def _names(code, kind, old, new):
    out = []
    for key in sorted(old.keys() | new.keys()):
        if key not in new:
            out.append(Change(code, kind, old[key], "removed", old[key], ""))
        elif key not in old:
            out.append(Change(code, kind, new[key], "added", "", new[key]))
    return out


def _tags(old, new, program):
    out = []
    prefix = program + "/" if program else ""
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        if a is None:
            out.append(Change("D001", "tag", prefix + b.name, "added", "", b.name, b.data_type, program=program))
            continue
        if b is None:
            out.append(Change("D002", "tag", prefix + a.name, "removed", a.name, "", a.data_type, program=program))
            continue
        path = prefix + b.name
        if a.name != b.name:
            out.append(Change("D005", "tag", path, "name", a.name, b.name, f"{a.name} -> {b.name}", program=program))
        for label, attr in TAG_FIELDS:
            x, y = getattr(a, attr), getattr(b, attr)
            if x.lower() != y.lower():
                out.append(Change("D003", "tag", path, label, x, y,
                                  f"{x or '(none)'} -> {y or '(none)'}", program=program))
        if a.description != b.description:
            out.append(Change("D004", "tag", path, "description", a.description, b.description,
                              _quoted(a.description, b.description), program=program))
        if a.alarm and b.alarm:
            out += _alarm(a.alarm, b.alarm, path, program)
    return out


def _alarm(a, b, path, program):
    out = []
    for t in sorted(a.messages.keys() | b.messages.keys()):
        x, y = a.messages.get(t, ""), b.messages.get(t, "")
        if x != y:
            out.append(Change("D030", "alarm", path, t, x, y, _quoted(x, y), program=program))
    for lim in LIMITS:
        x, y = lim in a.enabled_limits, lim in b.enabled_limits
        if x != y:
            x, y = str(x).lower(), str(y).lower()
            out.append(Change("D031", "alarm", path, lim + "Enabled", x, y, f"{x} -> {y}", program=program))
    return out


def _routines(a, b):
    out = []
    prog = b.name
    for key in sorted(a.routines.keys() | b.routines.keys()):
        x, y = a.routines.get(key), b.routines.get(key)
        if y is None:
            out.append(Change("D014", "routine", f"{prog}/{x.name}", "removed", x.name, "", x.type,
                              program=prog, routine=x.name))
            continue
        if x is None:
            out.append(Change("D013", "routine", f"{prog}/{y.name}", "added", "", y.name, y.type,
                              program=prog, routine=y.name))
            continue
        path = f"{prog}/{y.name}"
        where = dict(program=prog, routine=y.name)
        if x.description != y.description:
            out.append(Change("D016", "routine", path, "description", x.description, y.description,
                              _quoted(x.description, y.description), **where))
        if x.type.lower() != y.type.lower():
            out.append(Change("D015", "routine", path, "type", x.type, y.type, f"{x.type} -> {y.type}", **where))
            continue
        kind = y.type.upper()
        if kind == "RLL":
            out += diff_items("rung", path, x.rungs, y.rungs, **where)
        elif kind == "ST":
            out += diff_items("line", path, x.lines, y.lines, **where)
        elif x.raw_hash != y.raw_hash:
            out.append(Change("D028", "routine", path, "content", x.raw_hash, y.raw_hash,
                              f"{y.type} sha256 {x.raw_hash[:12]} -> {y.raw_hash[:12]}", **where))
    return out


def _no(item):
    return str(item.number) if item is not None else "-"


def diff_items(kind, path, old, new, program="", routine=""):
    """Change records for rungs (kind "rung") or ST lines (kind "line") of one routine."""
    codes = RUNG_CODES if kind == "rung" else LINE_CODES
    out = []
    for op, a, b in align(old, new):
        base = dict(kind=kind, path=f"{path} {kind} {_no(a)} -> {_no(b)}", program=program, routine=routine,
                    old_no=a.number if a else -1, new_no=b.number if b else -1)
        if op in codes:
            old_text, new_text = (a.text if a else ""), (b.text if b else "")
            if op == "change":
                detail = operand_detail(old_text, new_text) if kind == "rung" else _quoted(old_text, new_text)
            else:
                detail = "" if op == "move" else (new_text or old_text)
            out.append(Change(codes[op], field=OP_FIELD[op], old=old_text, new=new_text, detail=detail, **base))
        if kind == "rung" and op in ("equal", "move") and a.comment != b.comment:
            out.append(Change("D023", field="comment", old=a.comment, new=b.comment,
                              detail=_quoted(a.comment, b.comment), **base))
    return out
