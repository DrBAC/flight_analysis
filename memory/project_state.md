---
name: flight_analysis project state
description: Current build state of the flight_analysis project — what exists, what's missing, and what to do next
type: project
---

Full lakehouse scaffold built on 2026-04-20. Python 3.14.2 venv at `venv/` with all deps installed (`pip install -e ".[notebooks]"`).

**Why:** Portfolio project to analyse UK air traffic — busiest airports/routes, new route detection, competitor copying, global airborne population estimate.

**How to apply:** When resuming work, check STATUS.md for the exact next steps. No data has been downloaded yet — the pipeline can't run until CAA files are placed in `data/bronze/caa/`.

## What's built

- `src/flight_analysis/` — full Python package (paths, warehouse/DuckDB, CAA ingest, OpenSky ingest, silver + gold transforms)
- `scripts/` — ingest_caa.py, ingest_opensky.py, build_silver.py, build_gold.py
- `notebooks/jupyter/` — 01_explore_caa.ipynb, 02_route_analysis.ipynb
- `notebooks/marimo/` — 01_explore_caa.py, 02_route_analysis.py
- `README.md` — full data acquisition + pipeline docs
- `STATUS.md` — current state + TODO checklist (kept in project root)

## Immediate next steps (from STATUS.md)

1. Download CAA airport stats → `data/bronze/caa/airport_stats_YYYY.xlsx`  
   https://www.caa.co.uk/data-and-analysis/uk-aviation-market/airports/uk-airport-data/
2. Download CAA route stats → `data/bronze/caa/route_stats_YYYY.xlsx`  
   https://www.caa.co.uk/data-and-analysis/uk-aviation-market/airlines/uk-airline-data/
3. Run `python scripts/ingest_caa.py` to validate, then `build_silver.py` → `build_gold.py`
4. Run `python scripts/ingest_opensky.py` for a live ADS-B snapshot

## Features not yet built (see STATUS.md for full list)

- Airport IATA code ↔ CAA name lookup table
- Geographic coordinates for map visualisations
- Automated hourly OpenSky collection (cron/launchd)
- Tests (none yet)
- US BTS / Eurocontrol data ingestion
