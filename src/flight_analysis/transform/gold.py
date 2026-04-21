"""Silver → Gold transforms: build analytical outputs."""
from __future__ import annotations

import warnings

import pandas as pd

from ..paths import GOLD, SILVER


def _load_silver(name: str) -> pd.DataFrame:
    path = SILVER / f"{name}.parquet"
    if not path.exists():
        raise FileNotFoundError(
            f"silver/{name}.parquet not found. Run scripts/build_silver.py first."
        )
    return pd.read_parquet(path)


def build_passenger_volumes() -> pd.DataFrame:
    """
    Build gold/passenger_volumes.parquet — per-airport time series with YoY changes.

    Schema: airport, period, terminal_pax, yoy_change_pct, rolling_3yr_avg
    """
    df = _load_silver("airports")
    df["period"] = df["period"].astype(str)
    df = df.sort_values(["airport", "period"])

    df["yoy_change_pct"] = (
        df.groupby("airport")["terminal_pax"].pct_change() * 100
    ).round(1)
    df["rolling_3yr_avg"] = df.groupby("airport")["terminal_pax"].transform(
        lambda s: s.rolling(3, min_periods=1).mean()
    )

    out = GOLD / "passenger_volumes.parquet"
    df.to_parquet(out, index=False)
    return df


def build_route_network() -> pd.DataFrame:
    """
    Build gold/route_network.parquet — one row per O-D pair with aggregate stats.

    Schema: origin, destination, total_pax, n_periods, first_period, last_period,
            airlines, growth_rate_pct
    """
    df = _load_silver("routes")

    agg = (
        df.groupby(["origin", "destination"])
        .agg(
            total_pax=("pax_total", "sum"),
            n_periods=("period", "nunique"),
            first_period=("period", "min"),
            last_period=("period", "max"),
        )
        .reset_index()
    )

    if "airline" in df.columns:
        airlines = (
            df.dropna(subset=["airline"])
            .groupby(["origin", "destination"])["airline"]
            .apply(lambda s: "|".join(sorted(s.unique())))
            .reset_index()
            .rename(columns={"airline": "airlines"})
        )
        agg = agg.merge(airlines, on=["origin", "destination"], how="left")
    else:
        agg["airlines"] = pd.NA

    # Growth rate: (last_period_pax − first_period_pax) / first_period_pax
    by_period = df.groupby(["origin", "destination", "period"])["pax_total"].sum().reset_index()
    first_last = (
        by_period.sort_values("period")
        .groupby(["origin", "destination"])
        .agg(pax_first=("pax_total", "first"), pax_last=("pax_total", "last"))
        .reset_index()
    )
    first_last["growth_rate_pct"] = (
        (first_last["pax_last"] - first_last["pax_first"]) / first_last["pax_first"] * 100
    ).round(1)
    agg = agg.merge(
        first_last[["origin", "destination", "growth_rate_pct"]],
        on=["origin", "destination"],
        how="left",
    )

    out = GOLD / "route_network.parquet"
    agg.to_parquet(out, index=False)
    return agg


def build_airborne_estimates() -> pd.DataFrame:
    """
    Build gold/airborne_estimates.parquet — hourly airborne population estimates.

    Schema: snapshot_time, aircraft_count, estimated_passengers, avg_altitude_m
    """
    from ..ingest.opensky import AVG_LOAD_FACTOR, AVG_SEATS

    flights = _load_silver("flights")
    airborne = flights[~flights["on_ground"].fillna(True)]

    hourly = (
        airborne
        .groupby(pd.Grouper(key="snapshot_time", freq="1h"))
        .agg(aircraft_count=("icao24", "nunique"), avg_altitude_m=("baro_altitude", "mean"))
        .reset_index()
    )
    hourly["estimated_passengers"] = (
        hourly["aircraft_count"] * AVG_LOAD_FACTOR * AVG_SEATS
    ).astype(int)

    out = GOLD / "airborne_estimates.parquet"
    hourly.to_parquet(out, index=False)
    return hourly


def build_new_routes(lookback_periods: int = 3) -> pd.DataFrame:
    """
    Build gold/new_routes.parquet — routes first seen in the most recent N periods.

    Schema: origin, destination, first_period, initial_pax
    """
    df = _load_silver("routes")
    route_first = (
        df.groupby(["origin", "destination"])["period"]
        .min()
        .reset_index()
        .rename(columns={"period": "first_period"})
    )
    route_first["first_period"] = route_first["first_period"].astype(str)

    all_periods = sorted(df["period"].astype(str).unique())
    threshold = all_periods[-(lookback_periods + 1)] if len(all_periods) > lookback_periods else all_periods[0]

    new_routes = route_first[route_first["first_period"] >= threshold].copy()

    initial_pax = (
        df.merge(new_routes[["origin", "destination", "first_period"]], on=["origin", "destination"])
        .query("period == first_period")
        .groupby(["origin", "destination"])["pax_total"]
        .sum()
        .reset_index()
        .rename(columns={"pax_total": "initial_pax"})
    )
    new_routes = new_routes.merge(initial_pax, on=["origin", "destination"], how="left")

    out = GOLD / "new_routes.parquet"
    new_routes.to_parquet(out, index=False)
    return new_routes


def build_all() -> None:
    """Run all gold transforms, skipping any that lack source data."""
    for fn, name in [
        (build_passenger_volumes, "passenger_volumes"),
        (build_route_network, "route_network"),
        (build_airborne_estimates, "airborne_estimates"),
        (build_new_routes, "new_routes"),
    ]:
        try:
            df = fn()
            print(f"  ✓ gold/{name}.parquet  ({len(df):,} rows)")
        except (ValueError, FileNotFoundError) as e:
            warnings.warn(f"  ✗ gold/{name}: {e}")
