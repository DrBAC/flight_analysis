# Project Status — flight_analysis

Last updated: 2026-04-20

## What exists

### Infrastructure
- `venv/` — Python 3.14 virtualenv, fully installed (`source venv/bin/activate`)
- `pyproject.toml` — all deps declared; install with `pip install -e ".[notebooks]"`
- `.env.example` — copy to `.env` and add OpenSky credentials

### Source package (`src/flight_analysis/`)
| File | Does |
|---|---|
| `paths.py` | Central path constants (ROOT, BRONZE, SILVER, GOLD, WAREHOUSE) |
| `warehouse.py` | DuckDB `connect()` with auto-registered views over parquet layers |
| `ingest/caa.py` | Parses CAA Excel/CSV → DataFrames; auto-detects wide vs tidy format |
| `ingest/opensky.py` | OpenSky REST client: live snapshots + historical (needs creds) + passenger estimator |
| `transform/silver.py` | Bronze → silver parquet: `build_airports`, `build_routes`, `build_flights` |
| `transform/gold.py` | Silver → gold parquet: `build_passenger_volumes`, `build_route_network`, `build_airborne_estimates`, `build_new_routes` |

### Scripts (`scripts/`)
| Script | Does |
|---|---|
| `ingest_caa.py` | Validates files in `data/bronze/caa/` and reports parse status |
| `ingest_opensky.py` | Fetches live (or repeated) ADS-B snapshots → `data/bronze/opensky/` |
| `build_silver.py` | Runs silver transforms (all or `--only airports\|routes\|flights`) |
| `build_gold.py` | Runs gold transforms (all or `--only <name>`) |

### Notebooks
| File | Type | Covers |
|---|---|---|
| `notebooks/jupyter/01_explore_caa.ipynb` | Jupyter | Top airports, trends, ATM vs pax scatter |
| `notebooks/jupyter/02_route_analysis.ipynb` | Jupyter | Route leaderboard, network graph, centrality, new routes, competitor copying |
| `notebooks/marimo/01_explore_caa.py` | Marimo | Interactive airport selector, YoY chart |
| `notebooks/marimo/02_route_analysis.py` | Marimo | Reactive route leaderboard, centrality scatter, new routes table |

---

## What's missing / natural next steps

### Data (nothing downloaded yet)
- [ ] Run the CAA scraper to bulk-download all airport + route files:
  ```bash
  python scripts/scrape_caa.py --dry-run          # preview first
  python scripts/scrape_caa.py                    # download everything
  python scripts/scrape_caa.py --from-year 2010   # or limit by year
  ```
  Falls back gracefully with manual-download instructions if the site blocks scraping.
- [ ] Run `python scripts/ingest_opensky.py` for live ADS-B snapshot

### Pipeline (can't run until data is downloaded)
```bash
python scripts/ingest_caa.py          # validate bronze files
python scripts/build_silver.py        # → data/silver/*.parquet
python scripts/build_gold.py          # → data/gold/*.parquet
```

### Features not yet built
- [ ] **Airport IATA code mapping** — CAA uses long names ("London Heathrow"); a lookup table mapping to IATA codes (LHR, LGW…) would improve joins with OpenSky (which uses ICAO/callsign)
- [ ] **Geographic coordinates** — adding lat/lon to airports would enable map visualisations (choropleth, scatter-geo)
- [ ] **Plotly map notebook** — route lines on a UK/Europe map (needs coordinates above)
- [ ] **Dashboard** — convert Marimo notebooks into a shareable app; Marimo supports `marimo export html` for static export
- [ ] **Automated collection** — cron / launchd job to call `ingest_opensky.py` hourly and build a time-series of airborne population
- [ ] **US BTS data** — Bureau of Transportation Statistics for US flights; would extend the "global airborne" model
- [ ] **Eurocontrol data** — sector-level European traffic; complements OpenSky
- [ ] **Tests** — no tests yet; at minimum, unit tests for the CAA parser edge cases and the gold transforms

### Known caveats / things to watch
- The CAA parser auto-detects format but CAA file layouts have changed over the years — if a file fails, check column names manually and adjust the `col_map` in `caa.py`
- The OpenSky anonymous rate limit is 400 credits/day; register for a free account to get 8 000/day and access to historical endpoints
- `gold/airborne_estimates.parquet` requires OpenSky flight data in silver; CAA data alone won't populate it
- `gold/new_routes.parquet` uses period strings for comparison — works correctly when periods are formatted consistently (all years as `"YYYY"`); mixed formats (e.g. `"2023"` vs `"2023 Annual"`) need normalisation in the silver transform first
