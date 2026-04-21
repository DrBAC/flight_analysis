#!/usr/bin/env python3
"""
Build the gold analytical layer from silver parquet files.

Usage:
    python scripts/build_gold.py
    python scripts/build_gold.py --only route_network
    python scripts/build_gold.py --only passenger_volumes
    python scripts/build_gold.py --only airborne_estimates
    python scripts/build_gold.py --only new_routes
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from rich.console import Console

from flight_analysis.paths import ensure_dirs
from flight_analysis.transform.gold import (
    build_airborne_estimates,
    build_new_routes,
    build_passenger_volumes,
    build_route_network,
)

console = Console()

TARGETS = {
    "passenger_volumes": build_passenger_volumes,
    "route_network": build_route_network,
    "airborne_estimates": build_airborne_estimates,
    "new_routes": build_new_routes,
}


def main(only: str | None) -> None:
    ensure_dirs()
    console.print("[bold]Building gold layer…[/bold]")

    targets = {only: TARGETS[only]} if only else TARGETS

    for name, fn in targets.items():
        try:
            df = fn()
            console.print(f"  [green]✓[/green] gold/{name}.parquet  ({len(df):,} rows)")
        except Exception as e:
            console.print(f"  [yellow]✗[/yellow] gold/{name}: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=list(TARGETS), default=None)
    args = parser.parse_args()
    main(args.only)
