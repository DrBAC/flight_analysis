"""
OpenSky Network ADS-B data ingestion.

Free registration at https://opensky-network.org gives access to historical
endpoints and 8 000 API credits/day (vs 400 anonymous).

Credentials go in .env — see .env.example.

UK bounding box : lamin=49.9, lomin=-10.5, lamax=60.9, lomax=2.1
Europe bbox     : lamin=35.0, lomin=-25.0, lamax=72.0, lomax=45.0
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd
import requests
from dotenv import load_dotenv

from ..paths import BRONZE_OPENSKY

load_dotenv()

BASE_URL = "https://opensky-network.org/api"

UK_BBOX = {"lamin": 49.9, "lomin": -10.5, "lamax": 60.9, "lomax": 2.1}
EUROPE_BBOX = {"lamin": 35.0, "lomin": -25.0, "lamax": 72.0, "lomax": 45.0}

STATE_COLUMNS = [
    "icao24", "callsign", "origin_country", "time_position", "last_contact",
    "longitude", "latitude", "baro_altitude", "on_ground", "velocity",
    "true_track", "vertical_rate", "sensors", "geo_altitude", "squawk",
    "spi", "position_source",
]

# Rough estimation constants
AVG_SEATS = 150
AVG_LOAD_FACTOR = 0.83


# ---------------------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------------------

def _session() -> requests.Session:
    sess = requests.Session()
    username = os.getenv("OPENSKY_USERNAME")
    password = os.getenv("OPENSKY_PASSWORD")
    if username and password:
        sess.auth = (username, password)
    return sess


# ---------------------------------------------------------------------------
# Current state
# ---------------------------------------------------------------------------

def fetch_current_states(bbox: dict | None = None) -> pd.DataFrame:
    """
    Fetch all current aircraft state vectors from OpenSky.

    Parameters
    ----------
    bbox : geographic filter with keys lamin/lomin/lamax/lomax.
           Defaults to UK bounding box. Pass None for worldwide.

    Returns a DataFrame with a prepended 'snapshot_time' column.
    """
    params = bbox if bbox is not None else UK_BBOX
    resp = _session().get(f"{BASE_URL}/states/all", params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    states = data.get("states") or []
    snapshot_time = datetime.fromtimestamp(data["time"], tz=timezone.utc)

    df = pd.DataFrame(states, columns=STATE_COLUMNS)
    df.insert(0, "snapshot_time", snapshot_time)
    df["callsign"] = df["callsign"].str.strip()
    return df


# ---------------------------------------------------------------------------
# Historical data (requires credentials)
# ---------------------------------------------------------------------------

def fetch_historical_flights(
    begin: datetime,
    end: datetime,
    bbox: dict | None = None,
) -> pd.DataFrame:
    """
    Fetch historical flight records. Requires OpenSky credentials.

    Parameters
    ----------
    begin, end : UTC datetimes. Maximum window per request is 2 hours.
    bbox       : geographic filter. Defaults to UK bounding box.
    """
    if not os.getenv("OPENSKY_USERNAME"):
        raise EnvironmentError(
            "OPENSKY_USERNAME / OPENSKY_PASSWORD must be set for historical data.\n"
            "Copy .env.example → .env and add your credentials."
        )

    params = {
        "begin": int(begin.timestamp()),
        "end": int(end.timestamp()),
        **(bbox or UK_BBOX),
    }
    resp = _session().get(f"{BASE_URL}/flights/all", params=params, timeout=60)
    resp.raise_for_status()

    flights = resp.json()
    if not flights:
        return pd.DataFrame()

    df = pd.DataFrame(flights)
    df["firstSeen"] = pd.to_datetime(df["firstSeen"], unit="s", utc=True)
    df["lastSeen"] = pd.to_datetime(df["lastSeen"], unit="s", utc=True)
    return df


# ---------------------------------------------------------------------------
# Bronze persistence
# ---------------------------------------------------------------------------

def save_snapshot(df: pd.DataFrame, timestamp: Optional[datetime] = None) -> Path:
    """Save a state-vector snapshot to data/bronze/opensky/YYYY-MM-DD/HHMMSS_states.json."""
    ts = timestamp or datetime.now(tz=timezone.utc)
    day_dir = BRONZE_OPENSKY / ts.strftime("%Y-%m-%d")
    day_dir.mkdir(parents=True, exist_ok=True)

    out_path = day_dir / f"{ts.strftime('%H%M%S')}_states.json"
    out_path.write_text(
        json.dumps(df.to_dict(orient="records"), default=str), encoding="utf-8"
    )
    return out_path


def load_snapshots(date_pattern: str = "*") -> pd.DataFrame:
    """
    Load saved state-vector snapshots into a single DataFrame.

    Parameters
    ----------
    date_pattern : glob pattern matched against day directories, e.g. '2024-06-*'.
    """
    frames = []
    for json_file in sorted(BRONZE_OPENSKY.glob(f"{date_pattern}/*.json")):
        try:
            records = json.loads(json_file.read_text(encoding="utf-8"))
            frames.append(pd.DataFrame(records))
        except Exception:
            continue
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


# ---------------------------------------------------------------------------
# Estimation
# ---------------------------------------------------------------------------

def estimate_airborne_passengers(df: pd.DataFrame) -> dict:
    """
    Rough airborne passenger estimate from a state-vectors DataFrame.

    Model: people_in_air ≈ n_airborne_aircraft × avg_load_factor × avg_seats
    """
    airborne = df[~df["on_ground"].fillna(True)]
    n_aircraft = len(airborne)
    return {
        "snapshot_time": df["snapshot_time"].iloc[0] if len(df) else None,
        "aircraft_count": n_aircraft,
        "estimated_passengers": int(n_aircraft * AVG_LOAD_FACTOR * AVG_SEATS),
        "avg_altitude_m": float(airborne["baro_altitude"].dropna().mean())
        if not airborne.empty else None,
    }
