# UK Flight Analysis

A data analysis project exploring UK air traffic patterns — busiest airports, busiest routes, when new routes emerge, whether they're copied by competitors, and how many people are in the air at any moment.

---

## Questions being answered

| Question | Data source | Output |
|---|---|---|
| Which UK airports are busiest, and how has this changed over time? | CAA airport statistics | `gold/passenger_volumes.parquet` |
| Which routes carry the most passengers? | CAA route statistics | `gold/route_network.parquet` |
| When do new routes appear? | CAA route statistics | `gold/new_routes.parquet` |
| Are new routes quickly copied by competitors? | CAA route statistics (airline column) | `notebooks/jupyter/02_route_analysis.ipynb` |
| How many people are in the air right now? | OpenSky Network ADS-B | `gold/airborne_estimates.parquet` |

---

## Architecture — Mini Lakehouse

Data flows through three layers. Each layer is independent — you can re-run any stage without affecting the others.

```
data/
├── bronze/              Raw source files, never modified after download
│   ├── caa/             CAA CSV files (scraped automatically)
│   └── opensky/         OpenSky JSON snapshots (YYYY-MM-DD/HHMMSS_states.json)
├── silver/              Cleaned, normalised parquet tables
│   ├── airports.parquet
│   ├── routes.parquet
│   └── flights.parquet
└── gold/                Analytical outputs ready for notebooks/dashboards
    ├── passenger_volumes.parquet
    ├── route_network.parquet
    ├── airborne_estimates.parquet
    └── new_routes.parquet

warehouse.duckdb         DuckDB database with views over all parquet layers
```

All transforms are idempotent — re-running any script overwrites its outputs cleanly.

---

## Setup

```bash
# 1. Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 2. Install all dependencies (core + notebooks)
pip install -e ".[notebooks]"

# 3. Configure API credentials (optional — only needed for OpenSky historical data)
cp .env.example .env
# Edit .env and add your OpenSky username/password
```

---

## Quick start

The full pipeline from zero to notebooks in four commands:

```bash
python scripts/scrape_caa.py --tables 01 09 12   # download CAA data
python scripts/ingest_opensky.py                  # grab a live ADS-B snapshot
python scripts/build_silver.py                    # clean → parquet
python scripts/build_gold.py                      # build analytical outputs
jupyter notebook                                  # open notebooks
```

---

## Data acquisition

### CAA data — automated scraper

The CAA publishes free airport and route statistics going back to 2015. The scraper crawls their website and downloads CSV files directly into `data/bronze/caa/`.

```bash
python scripts/scrape_caa.py [options]
```

**Options:**

| Flag | Description | Default |
|---|---|---|
| `--dry-run` | Preview what would be downloaded without fetching anything | off |
| `--from-year YEAR` | Only include files from this year onwards | all years |
| `--to-year YEAR` | Only include files up to this year | all years |
| `--period` | `annual` \| `monthly` \| `all` | `annual` |
| `--tables TABLE ...` | One or more table number prefixes to include | all tables |
| `--force` | Re-download files that already exist locally | off |

**Recommended starting points:**

```bash
# Minimal — the three most useful tables across all years (~36 files)
python scripts/scrape_caa.py --tables 01 09 12

# Everything annual across all years (~460 files, ~30 min)
python scripts/scrape_caa.py

# Just the most recent two years, all tables
python scripts/scrape_caa.py --from-year 2023

# Preview before committing
python scripts/scrape_caa.py --dry-run --tables 01 09 12
```

**Key table numbers:**

| Table | Content | Used for |
|---|---|---|
| `01` | Size of UK airports — terminal passengers summary | `silver/airports.parquet` |
| `03` | Aircraft movements | `silver/airports.parquet` |
| `09` | Terminal and transit passengers by airport | `silver/airports.parquet` |
| `12` | Air passenger route analysis (intl + domestic) | `silver/routes.parquet` |

Tables `12.1`, `12.2`, and `12.3` are automatically detected as route data and named `route_stats_*`. All other tables are named `airport_stats_*`.

After downloading, verify the files parsed correctly:

```bash
python scripts/ingest_caa.py
```

This validates every file in `data/bronze/caa/` and reports row counts without writing anything.

---

### OpenSky Network — live ADS-B snapshots

OpenSky tracks aircraft positions globally via ADS-B. Each snapshot is saved as a JSON file under `data/bronze/opensky/YYYY-MM-DD/`.

```bash
python scripts/ingest_opensky.py [options]
```

**Options:**

| Flag | Description | Default |
|---|---|---|
| `--bbox` | `uk` \| `europe` \| `world` | `uk` |
| `--repeat N` | Number of snapshots to collect | `1` |
| `--interval SECONDS` | Seconds between snapshots when `--repeat` is set | `3600` |

**Examples:**

```bash
# One snapshot of UK airspace right now
python scripts/ingest_opensky.py

# Europe-wide snapshot
python scripts/ingest_opensky.py --bbox europe

# Collect hourly snapshots for 24 hours (run in a terminal you can leave open)
python scripts/ingest_opensky.py --repeat 24 --interval 3600
```

Each run prints the number of aircraft tracked and an estimated passenger count. For example:

```
Snapshot 1/1 — 2026-04-21 14:32:07 UTC | bbox=uk
  Aircraft: 842  |  Est. passengers: 104,937  |  Avg altitude: 8 204 m
  Saved → data/bronze/opensky/2026-04-21/143207_states.json
```

**Credentials (optional but recommended):**

Anonymous access is rate-limited to 400 API credits per day and only supports current state data. Registering for a free account at [opensky-network.org](https://opensky-network.org) gives 8 000 credits/day and access to historical flight records.

Add credentials to `.env`:
```
OPENSKY_USERNAME=your_username
OPENSKY_PASSWORD=your_password
```

---

## Pipeline — bronze → silver → gold

Once data is in `data/bronze/`, run the two build scripts in order.

### Step 1 — Build silver (clean and normalise)

```bash
python scripts/build_silver.py [--only airports|routes|flights]
```

Reads raw files from bronze, normalises column names and types, drops nulls and zero-value rows, and writes clean parquet files to `data/silver/`. The `--only` flag lets you rebuild a single table without touching the others.

```bash
python scripts/build_silver.py             # rebuild all three tables
python scripts/build_silver.py --only airports
python scripts/build_silver.py --only routes
python scripts/build_silver.py --only flights
```

### Step 2 — Build gold (analytical outputs)

```bash
python scripts/build_gold.py [--only passenger_volumes|route_network|airborne_estimates|new_routes]
```

Reads from silver and produces the four analytical tables in `data/gold/`. Each table is independent — if you only have CAA data and no OpenSky snapshots, `passenger_volumes`, `route_network`, and `new_routes` will still build; only `airborne_estimates` requires flight data.

```bash
python scripts/build_gold.py                          # rebuild all
python scripts/build_gold.py --only passenger_volumes
python scripts/build_gold.py --only route_network
python scripts/build_gold.py --only new_routes
python scripts/build_gold.py --only airborne_estimates
```

---

## Notebooks

### Jupyter

```bash
jupyter notebook
# or
jupyter lab
```

| Notebook | What it covers |
|---|---|
| [notebooks/jupyter/01_explore_caa.ipynb](notebooks/jupyter/01_explore_caa.ipynb) | Top airports by passengers, trends over time, YoY change, ATM vs passengers scatter |
| [notebooks/jupyter/02_route_analysis.ipynb](notebooks/jupyter/02_route_analysis.ipynb) | Top routes, network graph, centrality, fastest-growing routes, competitor copying |

### Marimo — reactive notebooks

Marimo notebooks re-run automatically when you change inputs. Use `run` for a read-only view, `edit` to develop interactively.

```bash
marimo run  notebooks/marimo/01_explore_caa.py
marimo edit notebooks/marimo/01_explore_caa.py

marimo run  notebooks/marimo/02_route_analysis.py
marimo edit notebooks/marimo/02_route_analysis.py
```

| Notebook | What it covers |
|---|---|
| [notebooks/marimo/01_explore_caa.py](notebooks/marimo/01_explore_caa.py) | Interactive airport selector, reactive trend chart, YoY bar chart |
| [notebooks/marimo/02_route_analysis.py](notebooks/marimo/02_route_analysis.py) | Route leaderboard slider, centrality scatter, new routes table |

---

## Querying with DuckDB

Once the pipeline has run, `warehouse.duckdb` gives you SQL access over all layers without loading anything into memory first.

```python
from flight_analysis.warehouse import connect, query

# One-liner for quick exploration
df = query("SELECT * FROM gold_route_network ORDER BY total_pax DESC LIMIT 20")

# Full connection for multi-step work
with connect(readonly=True) as con:
    con.execute("SHOW TABLES").df()
    con.execute("""
        SELECT airport, terminal_pax, yoy_change_pct
        FROM gold_passenger_volumes
        WHERE period = '2024'
        ORDER BY terminal_pax DESC
        LIMIT 10
    """).df()
```

Views follow the naming pattern `silver_<table>` and `gold_<table>`:

| View | Source file |
|---|---|
| `silver_airports` | `data/silver/airports.parquet` |
| `silver_routes` | `data/silver/routes.parquet` |
| `silver_flights` | `data/silver/flights.parquet` |
| `gold_passenger_volumes` | `data/gold/passenger_volumes.parquet` |
| `gold_route_network` | `data/gold/route_network.parquet` |
| `gold_airborne_estimates` | `data/gold/airborne_estimates.parquet` |
| `gold_new_routes` | `data/gold/new_routes.parquet` |

---

## Data schemas

### Silver

**`airports.parquet`**

| Column | Type | Description |
|---|---|---|
| `airport` | str | Airport name as published by CAA |
| `period` | str | Reporting period, e.g. `"annual"`, `"january"` |
| `terminal_pax` | float | Terminal passengers |
| `transit_pax` | float | Transit passengers |
| `air_transport_movements` | float | Air transport movement count |
| `cargo_tonnes` | float | Cargo volume in tonnes |

**`routes.parquet`**

| Column | Type | Description |
|---|---|---|
| `period` | str | Reporting period |
| `origin` | str | Origin airport (uppercased) |
| `destination` | str | Destination airport (uppercased) |
| `airline` | str | Operating airline (may be null) |
| `pax_total` | float | Total passengers on this O-D pair |

**`flights.parquet`**

| Column | Type | Description |
|---|---|---|
| `snapshot_time` | datetime (UTC) | Time the state vector was captured |
| `icao24` | str | ICAO 24-bit hex transponder address |
| `callsign` | str | Flight callsign |
| `origin_country` | str | Country of registration |
| `latitude` / `longitude` | float | Position |
| `baro_altitude` | float | Barometric altitude in metres |
| `on_ground` | bool | Ground flag from ADS-B transponder |
| `velocity` | float | Speed over ground in m/s |
| `true_track` | float | Heading in degrees |

### Gold

**`passenger_volumes.parquet`** — airports silver + year-on-year change and 3-year rolling average per airport  
**`route_network.parquet`** — one row per O-D pair: `total_pax`, `n_periods`, `first/last_period`, `airlines` (pipe-delimited), `growth_rate_pct`  
**`airborne_estimates.parquet`** — hourly `aircraft_count` and `estimated_passengers` from OpenSky snapshots  
**`new_routes.parquet`** — routes whose `first_period` falls within the most recent 3 reporting periods  

---

## Airborne population model

```
people_in_air ≈ n_airborne_aircraft × avg_load_factor × avg_seats
             ≈ n_airborne_aircraft × 0.83 × 150
```

Constants (`AVG_SEATS = 150`, `AVG_LOAD_FACTOR = 0.83`) are defined in `src/flight_analysis/ingest/opensky.py` and can be adjusted. The model is intentionally simple — it produces a plausible order-of-magnitude estimate, not a precise figure. Key limitations:

- ADS-B coverage degrades over oceans and parts of Africa/Asia
- Load factor varies significantly by route, airline, and season
- Aircraft type (and therefore seat count) is not resolved per-flight without additional metadata (e.g. from Aviationstack or FlightAware)

---

## Source code

```
src/flight_analysis/
├── paths.py              Path constants (ROOT, BRONZE, SILVER, GOLD, WAREHOUSE)
├── warehouse.py          DuckDB connect() with auto-registered views
├── ingest/
│   ├── caa.py            Parse downloaded CAA CSV/Excel → DataFrames
│   └── opensky.py        OpenSky REST client, snapshot persistence, passenger estimator
├── scrapers/
│   └── caa.py            3-level CAA website crawler + file downloader
└── transform/
    ├── silver.py         Bronze → silver parquet (build_airports, build_routes, build_flights)
    └── gold.py           Silver → gold parquet (passenger_volumes, route_network, airborne_estimates, new_routes)
```
