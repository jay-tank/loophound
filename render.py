"""Render a ScanResult to the terminal or JSON."""

from __future__ import annotations

import io
import json
from dataclasses import asdict

from models import ScanResult

_SEV_STYLE = {"blocker": "red", "warn": "yellow"}
_SEV_LABEL = {"blocker": "N+1", "warn": "N+1?"}


def to_json(result: ScanResult) -> str:
    return json.dumps(
        {
            "files_scanned": result.file_count,
            "counts": result.counts(),
            "findings": [asdict(f) for f in result.findings],
        },
        indent=2,
    )


def render_result(result: ScanResult, color: bool = True) -> str:
    from rich.console import Console
    from rich.markup import escape

    console = Console(
        record=True, no_color=not color, width=100, force_terminal=color, file=io.StringIO()
    )

    if not result.findings:
        console.print(
            f"\n[green]✓ loophound: no N+1 query patterns found "
            f"({result.file_count} file(s) scanned).[/green]\n"
        )
        return console.export_text(styles=color)

    console.print()
    for f in result.findings:
        style = _SEV_STYLE.get(f.severity, "white")
        label = _SEV_LABEL.get(f.severity, f.severity)
        console.print(
            f"[{style}]{label}[/{style}] [bold]{f.code}[/bold] "
            f"[dim]{escape(f.file)}:{f.line}:{f.col}[/dim]  {escape(f.message)}"
        )
        if f.snippet:
            console.print(f"        [dim]{escape(f.snippet)}[/dim]")
        console.print(f"        [dim]↳ {escape(f.hint)}[/dim]")

    c = result.counts()
    console.print(
        f"\n[dim]{result.file_count} file(s) · "
        f"[red]{c['blocker']} N+1[/red] · [yellow]{c['warn']} suspected[/yellow][/dim]\n"
    )
    return console.export_text(styles=color)
