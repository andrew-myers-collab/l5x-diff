"""Align old and new rungs (or ST lines) by content, not by number."""
from difflib import SequenceMatcher

from .model import norm

RATIO = 0.5


def align(old, new):
    """Return a list of (op, old_item, new_item).

    op is "equal", "add", "remove", "change", or "move". Items need .number and .text.
    """
    a = [norm(x.text) for x in old]
    b = [norm(x.text) for x in new]
    ops = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            ops += [("equal", old[i1 + k], new[j1 + k]) for k in range(i2 - i1)]
        elif tag == "delete":
            ops += [("remove", x, None) for x in old[i1:i2]]
        elif tag == "insert":
            ops += [("add", None, y) for y in new[j1:j2]]
        else:  # replace: pair items in order, then list the rest
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                x, y = old[i1 + k], new[j1 + k]
                if SequenceMatcher(None, a[i1 + k], b[j1 + k]).ratio() >= RATIO:
                    ops.append(("change", x, y))
                else:
                    ops += [("remove", x, None), ("add", None, y)]
            ops += [("remove", x, None) for x in old[i1 + n:i2]]
            ops += [("add", None, y) for y in new[j1 + n:j2]]
    return _moves(ops)


def _moves(ops):
    """Join a remove and an add with equal text into one move, in old-number order."""
    removes = sorted((i for i, op in enumerate(ops) if op[0] == "remove"), key=lambda i: ops[i][1].number)
    adds = sorted((i for i, op in enumerate(ops) if op[0] == "add"), key=lambda i: ops[i][2].number)
    for i in removes:
        text = norm(ops[i][1].text)
        for j in adds:
            if ops[j] is not None and norm(ops[j][2].text) == text:
                ops[i] = ("move", ops[i][1], ops[j][2])
                ops[j] = None
                break
    return [op for op in ops if op is not None]
