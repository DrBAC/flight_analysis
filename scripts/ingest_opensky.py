#!/usr/bin/env python3
"""
Fetch live OpenSky ADS-B snapshots and save to data/bronze/opensky/.

Usage:
    python scripts/ingest_opensky.py
    python scripts/ingest_opensky.py --bbox europe
    python scripts/ingest_opensky.py --repeat 24 --interval 3600

Each snapshot is saved as a JSON file under data/bronze/opensky/YYYY-MM-DD/.
"""
import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from rich.console import Console

from flight_analysis.ingest.opensky import (
    EUROPE_BBOX,
    UK_BBOX,
    estimate_airborne_passengers,
    fetch_current_states,
    save_snapshot,
)
from flight_analysis.paths import ensure_dirs

console = Console()

BBOXES = {"uk": UK_BBOX, "europe": EUROPE_BBOX, "world": None}


def main(bbox_name: str, repeat: int, interval: int) -> None:
    ensure_dirs()
    bbox = BBOXES[bbox_name]

    for i in range(repeat):
        ts = datetime.now(tz=timezone.utc)
        console.print(
            f"[bold]Snapshot {i + 1}/{repeat}[/bold] — "
            f"{ts.strftime('%Y-%m-%d %H:%M:%S UTC')} | bbox={bbox_name}"
        )
        try:
            df = fetch_current_states(bbox=bbox)
            path = save_snapshot(df, timestamp=ts)
            est = estimate_airborne_passengers(df)
            console.print(
                f"  Aircraft: [cyan]{est['aircraft_count']:,}[/cyan]  |  "
                f"Est. passengers: [green]{est['estimated_passengers']:,}[/green]  |  "
                f"Avg altitude: {est['avg_altitude_m'] or 0:.0f} m\n"
                f"  Saved → {path}"
            )
        except Exception as e:
            console.print(f"  [red]Error: {e}[/red]")

        if i < repeat - 1:
            console.print(f"  Sleeping {interval}s…")
            time.sleep(interval)

    console.print("\nRun [bold]python scripts/build_silver.py --only flights[/bold] to process snapshots.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bbox", choices=["uk", "europe", "world"], default="uk")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--interval", type=int, default=3600, help="Seconds between snapshots")
    args = parser.parse_args()
    main(args.bbox, args.repeat, args.interval)
