"""loophound CLI — statically find N+1 queries (ORM calls inside loops).

Exit codes:
  0  clean — no N+1 patterns found
  1  a blocker (NP001), or any finding under --strict
  2  usage error — bad arguments, missing paths, or empty stdin
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional

__version__ = "0.1.0"

from models import ScanResult
from render import render_result, to_json
from scanner import scan_paths, scan_source


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="loophound",
        description="Statically find N+1 queries — ORM calls made once per loop iteration "
        "(Django / SQLAlchemy / Flask-SQLAlchemy). No app run, no database, no test harness. "
        "Reads files/directories, or stdin with '-'.",
    )
    parser.add_argument("paths", nargs="*", help="Files or directories to scan. Use '-' or omit to read stdin.")
    parser.add_argument("--strict", action="store_true", help="Treat warnings (NP002) as failures too")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output machine-readable JSON")
    parser.add_argument("--no-color", action="store_true", help="Disable colored output")
    parser.add_argument("--version", action="version", version=f"loophound {__version__}")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    read_stdin = not args.paths or args.paths == ["-"]

    if read_stdin:
        source = sys.stdin.read()
        if not source.strip():
            print("Error: no input on stdin. Pass files/directories, or pipe Python source.", file=sys.stderr)
            return 2
        result = ScanResult(file_count=1, findings=scan_source("<stdin>", source))
    else:
        bad = [p for p in args.paths if p != "-" and not os.path.exists(p)]
        if bad:
            print(f"Error: path(s) not found: {', '.join(bad)}", file=sys.stderr)
            return 2
        result = scan_paths([p for p in args.paths if p != "-"])
        if result.file_count == 0:
            print("Error: no .py files found in the given path(s).", file=sys.stderr)
            return 2

    if args.as_json:
        print(to_json(result))
    else:
        print(render_result(result, color=not args.no_color), end="")

    if result.has_blocker():
        return 1
    if args.strict and result.findings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
