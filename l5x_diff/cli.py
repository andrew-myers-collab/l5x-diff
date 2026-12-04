"""Command line: diff, summary, codes."""
import argparse
import os
import sys

from . import report
from .compare import KINDS, compare
from .reader import L5XError, read_file


def _parser():
    p = argparse.ArgumentParser(prog="l5x_diff", description="List the real changes between two L5X controller exports.")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("diff", help="print all change records")
    d.add_argument("old")
    d.add_argument("new")
    d.add_argument("--format", choices=("text", "md", "json"), default="text")
    d.add_argument("--out", help="write the report to this file")
    d.add_argument("--ignore-comments", action="store_true", help="drop D023")
    d.add_argument("--ignore-descriptions", action="store_true", help="drop D004, D012, D016")
    d.add_argument("--only", help="comma list of kinds: " + ",".join(KINDS))
    s = sub.add_parser("summary", help="print counts per kind and per code")
    s.add_argument("old")
    s.add_argument("new")
    s.add_argument("--format", choices=("text", "json"), default="text")
    sub.add_parser("codes", help="print the code table")
    return p


def _write(text, out=None):
    if out:
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure:
        reconfigure(newline="\n", errors="replace")
    sys.stdout.write(text)


def main(argv=None):
    p = _parser()
    args = p.parse_args(argv)
    if args.cmd == "codes":
        _write(report.render_codes())
        return 0

    only = None
    if getattr(args, "only", None):
        only = {k.strip().lower() for k in args.only.split(",") if k.strip()}
        bad = sorted(only - set(KINDS))
        if bad:
            p.error(f"unknown kind in --only: {','.join(bad)}")  # exits 2

    try:
        old_p, old_sha = read_file(args.old)
        new_p, new_sha = read_file(args.new)
    except L5XError as e:
        print(f"D090 file not readable as L5X: {e}", file=sys.stderr)
        return 2

    old = report.file_info(os.path.basename(args.old), old_sha, old_p)
    new = report.file_info(os.path.basename(args.new), new_sha, new_p)
    if args.cmd == "summary":
        changes = compare(old_p, new_p)
        _write(report.render_summary(old, new, changes, args.format))
    else:
        changes = compare(old_p, new_p, args.ignore_comments, args.ignore_descriptions, only)
        render = {"text": report.render_text, "md": report.render_md, "json": report.render_json}[args.format]
        _write(render(old, new, changes), args.out)
    return 1 if changes else 0
