"""Plain data classes for one L5X project and for one change record."""
import dataclasses as dc
import re

_WS = re.compile(r"\s+")


def norm(text):
    """Strip the text and collapse each run of whitespace to one space."""
    return _WS.sub(" ", text or "").strip()


@dc.dataclass
class Alarm:
    kind: str
    messages: dict = dc.field(default_factory=dict)  # message type -> text
    enabled_limits: set = dc.field(default_factory=set)  # e.g. {"HH", "H"}


@dc.dataclass
class Tag:
    name: str
    scope: str = ""  # "" is controller scope, else the program name
    tag_type: str = "Base"
    data_type: str = ""
    alias_for: str = ""
    external_access: str = ""
    description: str = ""
    alarm: Alarm | None = None


@dc.dataclass
class Rung:
    number: int
    comment: str = ""
    text: str = ""


@dc.dataclass
class Line:
    number: int
    text: str = ""


@dc.dataclass
class Routine:
    name: str
    type: str = "RLL"
    description: str = ""
    rungs: list = dc.field(default_factory=list)
    lines: list = dc.field(default_factory=list)
    raw_hash: str = ""  # FBD and SFC only


@dc.dataclass
class Program:
    name: str
    description: str = ""
    tags: dict = dc.field(default_factory=dict)  # lower-case name -> Tag
    routines: dict = dc.field(default_factory=dict)  # lower-case name -> Routine


@dc.dataclass
class Project:
    controller: str = ""
    attrs: dict = dc.field(default_factory=dict)
    datatypes: dict = dc.field(default_factory=dict)  # lower-case name -> name
    aois: dict = dc.field(default_factory=dict)  # lower-case name -> name
    tags: dict = dc.field(default_factory=dict)  # controller scope
    programs: dict = dc.field(default_factory=dict)


@dc.dataclass
class Change:
    code: str
    kind: str
    path: str
    field: str = ""
    old: str = ""
    new: str = ""
    detail: str = ""
    # Sort and group keys. They are not part of the JSON record.
    program: str = ""
    routine: str = ""
    old_no: int = -1
    new_no: int = -1

    def to_dict(self):
        return {k: getattr(self, k) for k in ("code", "kind", "path", "field", "old", "new", "detail")}
