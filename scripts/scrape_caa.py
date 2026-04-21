#!/usr/bin/env python3
"""
Scrape the CAA website and download CSV data files to data/bronze/caa/.

Usage:
    python scripts/scrape_caa.py                            # all annual CSVs, all years
    python scripts/scrape_caa.py --dry-run                  # preview without downloading
    python scripts/scrape_caa.py --from-year 2015           # 2015 onwards
    python scripts/scrape_caa.py --to-year 2023             # up to 2023
    python scripts/scrape_caa.py --period monthly           # monthly instead of annual
    python scripts/scrape_caa.py --period all               # annual + monthly
    python scripts/scrape_caa.py --tables 01 09 12          # specific tables only
    python scripts/scrape_caa.py --force                    # re-download existing files

Key table numbers
-----------------
  01   — Size of UK airports (terminal passengers)
  03   — Aircraft movements
  09   — Terminal and transit passengers
  12   — Air passenger route analysis (international + domestic)
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from rich.console import Console
from rich.table import Table

from flight_analysis.paths import BRONZE_CAA, ensure_dirs
from flight_analysis.scrapers.caa import discover_all, download_all

console = Console()


def main(
    dry_run: bool,
    from_year: int | None,
    to_year: int | None,
    period: str,
    tables: list[str] | None,
    force: bool,
) -> None:
    ensure_dirs()

    console.print(
        f"[bold]Crawling CAA pages[/bold] "
        f"(years: {from_year or 'any'}–{to_year or 'any'} | period: {period} | "
        f"tables: {', '.join(tables) if tables else 'all'})"
    )

    try:
        links = discover_all(
            year_from=from_year,
            year_to=to_year,
            period=period,
            tables=tables,
        )
    except Exception as e:
        console.print(f"[red]Crawl failed: {e}[/red]")
        sys.exit(1)

    if not links:
        console.print("[yellow]No matching files found.[/yellow]")
        return

    # Preview table
    tbl = Table("Target filename", "Table", "Year", "Period", show_lines=False)
    for link in links:
        tbl.add_row(
            link["target_filename"],
            link["table_id"],
            str(link["year"]),
            link["period"],
        )
    console.print(tbl)
    console.print(f"\n[bold]{len(links)} file(s) found.[/bold]")

    if dry_run:
        console.print("[yellow]Dry run — nothing downloaded.[/yellow]")
        return

    console.print(f"\nDownloading to [bold]{BRONZE_CAA}[/bold]…\n")
    results = download_all(links, skip_existing=not force)

    console.print(
        f"\n[green]✓ Downloaded:[/green] {len(results['downloaded'])}  "
        f"[dim]Skipped:[/dim] {len(results['skipped'])}  "
        f"[red]Failed:[/red] {len(results['failed'])}"
    )
    for failure in results["failed"]:
        console.print(f"  [red]✗[/red] {failure}")

    if results["downloaded"]:
        console.print("\nNext: [bold]python scripts/build_silver.py[/bold]")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--from-year", type=int, default=None, metavar="YEAR")
    parser.add_argument("--to-year",   type=int, default=None, metavar="YEAR")
    parser.add_argument("--period", choices=["annual", "monthly", "all"], default="annual")
    parser.add_argument("--tables", nargs="+", default=None, metavar="TABLE_NUM",
                        help="Table number prefixes to include, e.g. --tables 01 09 12")
    parser.add_argument("--force", action="store_true", help="Re-download existing files")
    args = parser.parse_args()
    main(args.dry_run, args.from_year, args.to_year, args.period, args.tables, args.force)
