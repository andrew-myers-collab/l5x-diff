"""Find the operands of a rung and list which ones a change added or removed."""
import re

# An identifier that is not part of a longer name and not directly followed by "(".
_IDENT = re.compile(r"(?<![A-Za-z0-9_.])[A-Za-z_][A-Za-z0-9_.]*(?![A-Za-z0-9_.(])")


def operands(text):
    """Return the set of operand names in one rung text. Instruction mnemonics are skipped."""
    return {m.group().rstrip(".") for m in _IDENT.finditer(text or "")}


def operand_detail(old, new):
    """Return '+name' for operands only in new and '-name' for operands only in old, sorted."""
    a = {x.lower(): x for x in operands(old)}
    b = {x.lower(): x for x in operands(new)}
    plus = sorted((b[k] for k in b.keys() - a.keys()), key=str.lower)
    minus = sorted((a[k] for k in a.keys() - b.keys()), key=str.lower)
    return " ".join(["+" + x for x in plus] + ["-" + x for x in minus])
