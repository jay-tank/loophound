"""Static N+1 detection over Python source, using the `ast` module.

The N+1 query problem: you fetch a list of rows, then issue *another* query for
each row inside a loop — N extra queries for N rows. Runtime tools (nplusone,
django-perf-rec) catch it by counting queries while the code runs; loophound
catches it by reading the source, so it works on a pull request without running
the app, a database, or a test harness.

It flags two shapes:

  NP001 — a database query issued inside a loop. The call reaches the ORM
          through a recognizable anchor (`.objects`, `.query`, `session`), e.g.
          `for i in ids: User.objects.get(id=i)`.

  NP002 — a related-object collection accessed on the *loop variable*, e.g.
          `for u in users: u.orders.all()` — the classic reverse-relation N+1.

The code is never imported or executed. To keep false-positives low, NP002 only
fires on `loopvar.<relation>.<method>` (a relation attribute before the method),
so `dict.get()` / `str.count()` on a loop variable are not mistaken for queries.
"""

from __future__ import annotations

import ast
import os
from typing import List, Optional, Set, Tuple

from models import Finding, ScanResult

SUPPRESS = "loophound:ignore"
_SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", ".venv", "venv",
              "__pycache__", ".tox", ".mypy_cache", "migrations"}

# Attribute chains that anchor a call to an ORM/session (high confidence).
ANCHORS = {"objects", "query", "session"}

# Query-terminating methods that, combined with an anchor, mean "a query runs".
ANCHORED_METHODS = {
    "filter", "filter_by", "get", "all", "first", "last", "count", "exists",
    "values", "values_list", "annotate", "aggregate", "select_related",
    "prefetch_related", "only", "defer", "scalars", "execute", "one",
    "one_or_none", "iterator", "distinct", "query",
}

# ORM-only method names — strong enough to flag even without an explicit anchor.
STRONG_METHODS = {"filter_by", "select_related", "prefetch_related"}

# Methods that indicate a related-collection access for the NP002 (reverse
# relation) rule — deliberately a small, ORM-shaped set to avoid str/list/dict.
RELATION_METHODS = {"all", "filter", "select_related", "prefetch_related",
                    "values", "values_list"}

DJANGO_HINT = ("Batch it: fetch outside the loop, or use select_related() / "
               "prefetch_related() so the related rows load in one query.")
SQLA_HINT = ("Batch it: query once outside the loop, or eager-load with "
             "joinedload() / selectinload() instead of querying per row.")


def _chain(func: ast.AST) -> Tuple[Optional[str], List[str]]:
    """Return (root_name, [attr, attr, ...]) for an attribute/name chain."""
    attrs: List[str] = []
    cur = func
    while isinstance(cur, ast.Attribute):
        attrs.append(cur.attr)
        cur = cur.value
    attrs.reverse()
    root = cur.id if isinstance(cur, ast.Name) else None
    return root, attrs


def _hint_for(tokens: List[str]) -> str:
    if "session" in tokens or "query" in tokens:
        return SQLA_HINT
    return DJANGO_HINT


class _Visitor(ast.NodeVisitor):
    def __init__(self, filename: str, source_lines: List[str]):
        self.filename = filename
        self.lines = source_lines
        self.findings: List[Finding] = []
        # stack of sets of loop-target names; depth = len(stack)
        self.loop_targets: List[Set[str]] = []

    # --- loop tracking ---------------------------------------------------
    def _target_names(self, target: ast.AST) -> Set[str]:
        names: Set[str] = set()
        for node in ast.walk(target):
            if isinstance(node, ast.Name):
                names.add(node.id)
        return names

    def _enter_loop(self, targets: Set[str]):
        self.loop_targets.append(targets)

    def _leave_loop(self):
        self.loop_targets.pop()

    def visit_For(self, node: ast.For):
        self._enter_loop(self._target_names(node.target))
        self.generic_visit(node)
        self._leave_loop()

    visit_AsyncFor = visit_For  # type: ignore[assignment]

    def visit_While(self, node: ast.While):
        self._enter_loop(set())
        self.generic_visit(node)
        self._leave_loop()

    def _visit_comp(self, node):
        targets: Set[str] = set()
        for gen in node.generators:
            targets |= self._target_names(gen.target)
        self._enter_loop(targets)
        self.generic_visit(node)
        self._leave_loop()

    visit_ListComp = _visit_comp
    visit_SetComp = _visit_comp
    visit_GeneratorExp = _visit_comp
    visit_DictComp = _visit_comp

    # --- the check -------------------------------------------------------
    def _in_loop(self) -> bool:
        return len(self.loop_targets) > 0

    def _current_targets(self) -> Set[str]:
        out: Set[str] = set()
        for s in self.loop_targets:
            out |= s
        return out

    def visit_Call(self, node: ast.Call):
        if self._in_loop() and isinstance(node.func, ast.Attribute):
            self._check_call(node)
        self.generic_visit(node)

    def _check_call(self, node: ast.Call):
        root, attrs = _chain(node.func)
        if not attrs:
            return
        method = attrs[-1]
        tokens = ([root] if root else []) + attrs
        has_anchor = any(t in ANCHORS for t in tokens)

        line = node.lineno
        col = getattr(node, "col_offset", 0)
        snippet = self.lines[line - 1].strip() if 0 < line <= len(self.lines) else ""

        # NP001 — an anchored ORM query inside a loop.
        if method in ANCHORED_METHODS and (has_anchor or method in STRONG_METHODS):
            self.findings.append(Finding(
                code="NP001", severity="blocker", file=self.filename,
                line=line, col=col,
                message="Database query issued inside a loop (likely N+1).",
                hint=_hint_for(tokens), snippet=snippet,
            ))
            return

        # NP002 — related collection accessed on the loop variable.
        # Requires a relation attribute before the method: loopvar.<rel>.<method>.
        if (method in RELATION_METHODS and len(attrs) >= 2
                and root in self._current_targets()):
            self.findings.append(Finding(
                code="NP002", severity="warn", file=self.filename,
                line=line, col=col,
                message=("Related objects fetched per iteration on '%s' (likely N+1)."
                         % root),
                hint=DJANGO_HINT, snippet=snippet,
            ))


def scan_source(filename: str, source: str) -> List[Finding]:
    """Parse and analyze one file's source. Returns [] on a syntax error."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    v = _Visitor(filename, source.splitlines())
    v.visit(tree)
    # drop findings suppressed by an inline `# loophound:ignore` comment
    findings = [f for f in v.findings if SUPPRESS not in f.snippet]
    findings.sort(key=lambda f: (f.line, f.code))
    return findings


def scan_paths(paths: List[str]) -> ScanResult:
    """Scan files/directories, returning an aggregate ScanResult."""
    result = ScanResult()
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in _SKIP_DIRS]
                for name in files:
                    if name.endswith(".py"):
                        _scan_one(os.path.join(root, name), result)
        elif os.path.isfile(p) and p.endswith(".py"):
            _scan_one(p, result)
    return result


def _scan_one(path: str, result: ScanResult) -> None:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            source = fh.read()
    except (OSError, UnicodeDecodeError):
        return
    result.file_count += 1
    result.findings.extend(scan_source(path, source))
