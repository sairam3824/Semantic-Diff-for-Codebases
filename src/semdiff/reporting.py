from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from jinja2 import Environment, PackageLoader, select_autoescape
from rich.console import Console
from rich.table import Table

from semdiff.models import Classification, DiffEntry, OutputFormat, SemanticDiffResult


def render_result(result: SemanticDiffResult, output_format: OutputFormat, report_path: Path | None = None) -> str:
    if output_format == OutputFormat.JSON:
        return render_json(result)
    if output_format == OutputFormat.HTML:
        if report_path is None:
            report_path = result.repo_root / "semdiff-report.html"
        html = render_html(result)
        report_path.write_text(html)
        return str(report_path)
    return render_cli(result)


def render_cli(result: SemanticDiffResult) -> str:
    console = Console(record=True)
    console.print(
        f"[bold]Semantic diff[/bold] {result.ref1} ({result.sha1[:7]}) -> {result.ref2} ({result.sha2[:7]})"
    )
    groups = result.grouped()
    for classification in Classification:
        entries = groups[classification]
        if not entries:
            continue
        table = Table(title=classification.value, show_lines=False)
        table.add_column("File", style="cyan")
        table.add_column("Unit", style="bold")
        table.add_column("Similarity", justify="right")
        table.add_column("Summary")
        for entry in entries:
            table.add_row(
                entry.file_path,
                entry.unit_name,
                f"{entry.similarity:.2f}" if entry.similarity is not None else "-",
                entry.summary or "",
            )
        console.print(table)
    return console.export_text()


def render_json(result: SemanticDiffResult) -> str:
    payload = {
        "repo_root": str(result.repo_root),
        "ref1": result.ref1,
        "ref2": result.ref2,
        "sha1": result.sha1,
        "sha2": result.sha2,
        "languages": result.languages,
        "entries": [_entry_to_dict(entry) for entry in result.entries],
    }
    return json.dumps(payload, indent=2)


def render_html(result: SemanticDiffResult) -> str:
    environment = Environment(
        loader=PackageLoader("semdiff", "templates"),
        autoescape=select_autoescape(("html", "xml")),
    )
    template = environment.get_template("report.html.j2")
    grouped_by_file: dict[str, list[DiffEntry]] = defaultdict(list)
    for entry in result.entries:
        grouped_by_file[entry.file_path].append(entry)
    return template.render(
        result=result,
        grouped_by_file=sorted(grouped_by_file.items(), key=lambda item: item[0]),
    )


def _entry_to_dict(entry: DiffEntry) -> dict:
    return {
        "classification": entry.classification.value,
        "similarity": entry.similarity,
        "summary": entry.summary,
        "before": _unit_to_dict(entry.before),
        "after": _unit_to_dict(entry.after),
    }


def _unit_to_dict(unit) -> dict | None:
    if unit is None:
        return None
    return {
        "kind": unit.kind.value,
        "language": unit.language,
        "file_path": unit.file_path,
        "name": unit.name,
        "qualified_name": unit.qualified_name,
        "source": unit.source,
        "start_line": unit.start_line,
        "end_line": unit.end_line,
    }
