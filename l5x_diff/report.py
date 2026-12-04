"""Write change records as text, Markdown, or JSON."""
import json
from collections import Counter

from .compare import CODES

ADDED = {"D001", "D010", "D013", "D020", "D025"}
REMOVED = {"D002", "D011", "D014", "D021", "D026"}
MOVED = {"D024"}


def file_info(name, sha256, project):
    return {"file": name, "sha256": sha256, "controller": project.controller,
            "software_revision": project.attrs.get("SoftwareRevision", "")}


def bucket(c):
    """Return added, removed, moved, or changed for one record."""
    if c.code in ADDED or (c.code in ("D040", "D041") and c.field == "added"):
        return "added"
    if c.code in REMOVED or (c.code in ("D040", "D041") and c.field == "removed"):
        return "removed"
    return "moved" if c.code in MOVED else "changed"


def totals_line(changes):
    n = Counter(bucket(c) for c in changes)
    return (f"changes: {len(changes)} (added {n['added']}, removed {n['removed']}, "
            f"changed {n['changed']}, moved {n['moved']})")


def _header(old, new):
    lines = []
    for label, info in (("old", old), ("new", new)):
        lines.append(f"{label}: {info['file']}  sha256 {info['sha256'][:12]}  "
                     f"rev {info['software_revision']}  controller {info['controller']}")
    lines += [f"old sha256: {old['sha256']}", f"new sha256: {new['sha256']}"]
    return lines


def _what(c):
    return c.field if c.field in ("added", "removed", "moved") else f"{c.field} changed"


def text_line(c):
    line = f"{c.code} {c.kind:<8} {c.path}   {_what(c)}"
    return line + "  " + c.detail if c.detail else line


def _group(c):
    if not c.program:
        return "controller"
    return f"{c.program}/{c.routine}" if c.routine else c.program


def render_text(old, new, changes):
    lines = _header(old, new)
    group = None
    for c in changes:
        if _group(c) != group:
            group = _group(c)
            lines += ["", f"[{group}]"]
        lines.append(text_line(c))
    lines += ["", totals_line(changes)]
    return "\n".join(lines) + "\n"


def render_json(old, new, changes):
    doc = {"old": old, "new": new, "changes": [c.to_dict() for c in changes],
           "counts": dict(Counter(c.code for c in changes))}
    return json.dumps(doc, sort_keys=True, indent=2) + "\n"


def _cell(s):
    return str(s).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def render_md(old, new, changes):
    lines = ["# L5X change report", "", "| | Old | New |", "|---|---|---|"]
    for label, key in (("File", "file"), ("SHA-256", "sha256"), ("Controller", "controller"),
                       ("Software revision", "software_revision")):
        lines.append(f"| {label} | {_cell(old[key])} | {_cell(new[key])} |")
    lines += ["", totals_line(changes)]
    program = None
    for c in changes:
        if c.program != program or program is None:
            program = c.program
            title = f"Program {program}" if program else "Controller scope"
            lines += ["", f"## {_cell(title)}", "", "| Code | Object | Field | Old | New |", "|---|---|---|---|---|"]
        lines.append(f"| {c.code} | {_cell(c.path)} | {_cell(c.field)} | {_cell(c.old)} | {_cell(c.new)} |")
    lines += ["", "This report lists differences only. It does not replace a review."]
    return "\n".join(lines) + "\n"


def render_summary(old, new, changes, fmt="text"):
    by_kind = dict(sorted(Counter(c.kind for c in changes).items()))
    by_code = dict(sorted(Counter(c.code for c in changes).items()))
    if fmt == "json":
        doc = {"old": old, "new": new, "counts": by_code, "kinds": by_kind, "total": len(changes)}
        return json.dumps(doc, sort_keys=True, indent=2) + "\n"
    lines = _header(old, new) + ["", "by kind:"]
    lines += [f"  {k:<10} {n}" for k, n in by_kind.items()]
    lines += ["", "by code:"]
    lines += [f"  {k}  {n:>3}  {CODES[k][1]}" for k, n in by_code.items()]
    lines += ["", totals_line(changes)]
    return "\n".join(lines) + "\n"


def render_codes():
    return "".join(f"{code}  {kind:<10} {text}\n" for code, (kind, text) in CODES.items())
