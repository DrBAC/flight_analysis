#!/usr/bin/env python3
"""
Validate and report on CAA data files in data/bronze/caa/.

Usage:
    python scripts/ingest_caa.py

This script does not transform data — it only verifies that the files are
parseable. Run build_silver.py afterwards to produce the silver parquet files.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from rich.console import Console
from rich.table import Table

from flight_analysis.ingest.caa import list_files, read_airport_stats, read_route_stats
from flight_analysis.paths import BRONZE_CAA

console = Console()


def main() -> None:
    files = list_files()

    if not files:
        console.print(
            f"[yellow]No files found in {BRONZE_CAA}.[/yellow]\n\n"
            "Download CAA data from:\n"
            "  [link]https://www.caa.co.uk/data-and-analysis/uk-aviation-market/airports/uk-airport-data/[/link]\n\n"
            "Name the files using the convention:\n"
            "  airport_stats_YYYY.xlsx   — for passenger/movement tables\n"
            "  route_stats_YYYY.xlsx     — for O-D route tables"
        )
        return

    console.print(f"[bold]Found {len(files)} file(s) in bronze/caa/[/bold]\n")

    table = Table("File", "Detected type", "Status", "Rows")
    for f in files:
        is_route = "route" in f.stem.lower()
        ftype = "route_stats" if is_route else "airport_stats"
        try:
            df = read_route_stats(f) if is_route else read_airport_stats(f)
            table.add_row(f.name, ftype, "[green]✓ OK[/green]", f"{len(df):,}")
        except Exception as e:
            table.add_row(f.name, ftype, f"[red]✗ {e}[/red]", "–")

    console.print(table)
    console.print("\nRun [bold]python scripts/build_silver.py[/bold] to build the silver layer.")


if __name__ == "__main__":
    main()
