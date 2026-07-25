"""Data structures shared by the scanner, renderer, and CLI."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

# Severity ranks — higher fails more readily. Blockers fail the gate; warnings
# fail only under --strict.
SEVERITIES = ("warn", "blocker")


@dataclass
class Finding:
    """One suspected N+1 query — an ORM call made once per loop iteration."""

    code: str  # "NP001" | "NP002"
    severity: str  # "blocker" | "warn"
    file: str
    line: int
    col: int
    message: str
    hint: str
    snippet: str = ""

    def is_blocker(self) -> bool:
        return self.severity == "blocker"


@dataclass
class ScanResult:
    file_count: int = 0
    findings: List[Finding] = field(default_factory=list)

    def counts(self) -> dict:
        out = {"blocker": 0, "warn": 0}
        for f in self.findings:
            out[f.severity] = out.get(f.severity, 0) + 1
        return out

    def has_blocker(self) -> bool:
        return any(f.is_blocker() for f in self.findings)
