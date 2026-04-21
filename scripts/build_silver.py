#!/usr/bin/env python3
"""
Build the silver data layer (cleaned parquet) from bronze raw files.

Usage:
    python scripts/build_silver.py
    python scripts/build_silver.py --only airports
    python scripts/build_silver.py --only routes
    python scripts/build_silver.py --only flights
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from rich.console import Console

from flight_analysis.paths import ensure_dirs
from flight_analysis.transform.silver import build_airports, build_flights, build_routes

console = Console()

TARGETS = {
    "airports": build_airports,
    "routes": build_routes,
    "flights": build_flights,
}


def main(only: str | None) -> None:
    ensure_dirs()
    console.print("[bold]Building silver layer…[/bold]")

    targets = {only: TARGETS[only]} if only else TARGETS

    for name, fn in targets.items():
        try:
            df = fn()
            console.print(f"  [green]✓[/green] silver/{name}.parquet  ({len(df):,} rows)")
        except Exception as e:
            console.print(f"  [yellow]✗[/yellow] silver/{name}: {e}")

    console.print("\nRun [bold]python scripts/build_gold.py[/bold] to build analytical outputs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=list(TARGETS), default=None)
    args = parser.parse_args()
    main(args.only)
