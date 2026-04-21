"""Bronze → Silver transforms: clean and normalise raw data into parquet."""
from __future__ import annotations

import warnings

import pandas as pd

from ..ingest.caa import load_all as load_caa
from ..ingest.opensky import load_snapshots
from ..paths import SILVER


def build_airports() -> pd.DataFrame:
    """
    Build silver/airports.parquet from CAA airport stats.

    Schema: airport, period, terminal_pax, transit_pax,
            air_transport_movements, cargo_tonnes
    """
    caa = load_caa()
    if "airport_stats" not in caa:
        raise ValueError("No airport stats data found. Run scripts/ingest_caa.py first.")

    df = caa["airport_stats"].copy()
    df["airport"] = df["airport"].str.strip()
    df["terminal_pax"] = pd.to_numeric(df["terminal_pax"], errors="coerce")
    df["transit_pax"] = pd.to_numeric(df["transit_pax"], errors="coerce")
    df["air_transport_movements"] = pd.to_numeric(df["air_transport_movements"], errors="coerce")
    df["cargo_tonnes"] = pd.to_numeric(df["cargo_tonnes"], errors="coerce")

    df = df.dropna(subset=["airport", "terminal_pax"])
    df = df[df["terminal_pax"] > 0]

    out = SILVER / "airports.parquet"
    df.to_parquet(out, index=False)
    return df


def build_routes() -> pd.DataFrame:
    """
    Build silver/routes.parquet from CAA route stats.

    Schema: period, origin, destination, airline, pax_total
    """
    caa = load_caa()
    if "route_stats" not in caa:
        raise ValueError("No route stats data found. Run scripts/ingest_caa.py first.")

    df = caa["route_stats"].copy()
    df["origin"] = df["origin"].str.strip().str.upper()
    df["destination"] = df["destination"].str.strip().str.upper()
    df["pax_total"] = pd.to_numeric(df["pax_total"], errors="coerce")

    df = df.dropna(subset=["origin", "destination", "pax_total"])
    df = df[df["pax_total"] > 0]

    out = SILVER / "routes.parquet"
    df.to_parquet(out, index=False)
    return df


def build_flights(date_pattern: str = "*") -> pd.DataFrame:
    """
    Build silver/flights.parquet from OpenSky snapshots.

    Schema: snapshot_time, icao24, callsign, origin_country, latitude,
            longitude, baro_altitude, on_ground, velocity, true_track
    """
    df = load_snapshots(date_pattern=date_pattern)
    if df.empty:
        raise ValueError("No OpenSky snapshot data found. Run scripts/ingest_opensky.py first.")

    keep = [
        "snapshot_time", "icao24", "callsign", "origin_country",
        "latitude", "longitude", "baro_altitude", "on_ground",
        "velocity", "true_track",
    ]
    df = df[[c for c in keep if c in df.columns]].copy()

    df["snapshot_time"] = pd.to_datetime(df["snapshot_time"], utc=True)
    for col in ["latitude", "longitude", "baro_altitude", "velocity"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    out = SILVER / "flights.parquet"
    df.to_parquet(out, index=False)
    return df


def build_all() -> None:
    """Run all silver transforms, skipping any that lack source data."""
    for fn, name in [
        (build_airports, "airports"),
        (build_routes, "routes"),
        (build_flights, "flights"),
    ]:
        try:
            df = fn()
            print(f"  ✓ silver/{name}.parquet  ({len(df):,} rows)")
        except (ValueError, FileNotFoundError) as e:
            warnings.warn(f"  ✗ silver/{name}: {e}")
