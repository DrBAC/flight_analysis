"""
CAA (Civil Aviation Authority) data ingestion.

Data sources
------------
Annual airport statistics:
  https://www.caa.co.uk/data-and-analysis/uk-aviation-market/airports/uk-airport-data/

Route analysis data:
  https://www.caa.co.uk/data-and-analysis/uk-aviation-market/airlines/uk-airline-data/

Also via UK Open Data portal:
  https://www.data.gov.uk/dataset/d54a595c-0e08-43b0-b451-fab21005e31a/uk_airport_statistics

Place downloaded files in data/bronze/caa/. Naming convention:
  airport_stats_YYYY.xlsx  or  airport_stats_YYYY.csv   → passenger/movement tables
  route_stats_YYYY.xlsx    or  route_stats_YYYY.csv     → O-D route tables
  (files without "route" in the name are treated as airport stats)
"""
from __future__ import annotations

import re
import warnings
from pathlib import Path

import pandas as pd

from ..paths import BRONZE_CAA


def list_files() -> list[Path]:
    return sorted(BRONZE_CAA.glob("*.xlsx")) + sorted(BRONZE_CAA.glob("*.csv"))


# ---------------------------------------------------------------------------
# Airport statistics
# ---------------------------------------------------------------------------

def read_airport_stats(filepath: Path) -> pd.DataFrame:
    """
    Parse a CAA airport statistics file into a tidy DataFrame.

    Returns columns: airport, period, terminal_pax, transit_pax,
                     air_transport_movements, cargo_tonnes
    """
    suffix = filepath.suffix.lower()
    if suffix == ".csv":
        return _parse_csv_airport_stats(filepath)
    if suffix in (".xlsx", ".xls"):
        return _parse_excel_airport_stats(filepath)
    raise ValueError(f"Unsupported file type: {suffix}")


def _parse_csv_airport_stats(filepath: Path) -> pd.DataFrame:
    df = pd.read_csv(filepath, thousands=",")
    df.columns = [_normalise_col(c) for c in df.columns]

    col_map = {
        "reporting_period": "period", "report_period": "period", "year": "period",
        "terminal_passengers": "terminal_pax", "passengers": "terminal_pax",
        "transit_passengers": "transit_pax",
        "air_transport_movements": "air_transport_movements", "atm": "air_transport_movements",
        "cargo_tonnes": "cargo_tonnes", "cargo": "cargo_tonnes",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

    if "airport" not in df.columns:
        raise ValueError(
            f"{filepath.name}: no 'airport' column found. Columns present: {list(df.columns)}"
        )
    if "period" not in df.columns:
        df["period"] = _infer_period_from_filename(filepath)

    for col in ["terminal_pax", "transit_pax", "air_transport_movements", "cargo_tonnes"]:
        if col not in df.columns:
            df[col] = pd.NA

    return df[["airport", "period", "terminal_pax", "transit_pax",
               "air_transport_movements", "cargo_tonnes"]].copy()


def _parse_excel_airport_stats(filepath: Path) -> pd.DataFrame:
    xl = pd.ExcelFile(filepath)
    frames = []

    for sheet in xl.sheet_names:
        try:
            raw = xl.parse(sheet, header=None)
        except Exception:
            continue

        # Find the header row — first row that contains the word "airport"
        header_row = None
        for i, row in raw.iterrows():
            if any("airport" in str(v).lower() for v in row.values):
                header_row = i
                break
        if header_row is None:
            continue

        df = xl.parse(sheet, header=header_row)
        df.columns = [_normalise_col(c) for c in df.columns]

        if "airport" not in df.columns:
            continue

        df = df.dropna(subset=["airport"])
        df = df[~df["airport"].str.lower().str.startswith("note", na=True)]
        df = df[~df["airport"].str.lower().str.contains("total|source|table", na=True)]

        # Wide format: melt year columns into rows
        year_cols = [c for c in df.columns if re.match(r"^\d{4}$", str(c))]
        if year_cols:
            df = df.melt(
                id_vars=["airport"], value_vars=year_cols,
                var_name="period", value_name="terminal_pax",
            )
        else:
            if "period" not in df.columns:
                df["period"] = _infer_period_from_filename(filepath)

        for col in ["transit_pax", "air_transport_movements", "cargo_tonnes"]:
            if col not in df.columns:
                df[col] = pd.NA

        frames.append(
            df[["airport", "period", "terminal_pax", "transit_pax",
                "air_transport_movements", "cargo_tonnes"]]
        )

    if not frames:
        raise ValueError(
            f"Could not parse {filepath.name}: no sheet with a recognisable 'airport' header. "
            "Check the file matches a standard CAA airport statistics workbook."
        )

    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------------------
# Route statistics
# ---------------------------------------------------------------------------

def read_route_stats(filepath: Path) -> pd.DataFrame:
    """
    Parse a CAA route statistics file.

    Returns columns: period, origin, destination, airline, pax_total
    """
    suffix = filepath.suffix.lower()
    if suffix == ".csv":
        df = pd.read_csv(filepath, thousands=",")
    elif suffix in (".xlsx", ".xls"):
        xl = pd.ExcelFile(filepath)
        route_sheets = [s for s in xl.sheet_names if "route" in s.lower()]
        sheet = route_sheets[0] if route_sheets else xl.sheet_names[0]
        df = xl.parse(sheet)
    else:
        raise ValueError(f"Unsupported file type: {suffix}")

    df.columns = [_normalise_col(c) for c in df.columns]

    col_map = {
        "origin_airport": "origin", "uk_airport": "origin", "uk airport": "origin",
        "destination_airport": "destination", "foreign_airport": "destination",
        "total_passengers": "pax_total", "passengers": "pax_total",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

    if "period" not in df.columns:
        df["period"] = _infer_period_from_filename(filepath)
    if "airline" not in df.columns:
        df["airline"] = pd.NA

    for col in ["origin", "destination", "pax_total"]:
        if col not in df.columns:
            raise ValueError(
                f"{filepath.name}: missing column '{col}'. Found: {list(df.columns)}"
            )

    return df[["period", "origin", "destination", "airline", "pax_total"]].dropna(
        subset=["origin", "destination"]
    )


# ---------------------------------------------------------------------------
# Bulk loader
# ---------------------------------------------------------------------------

def load_all() -> dict[str, pd.DataFrame]:
    """
    Load and concatenate all CAA files from bronze/caa/.

    Returns dict with keys 'airport_stats' and/or 'route_stats'.
    """
    files = list_files()
    if not files:
        raise FileNotFoundError(
            f"No CAA data files found in {BRONZE_CAA}.\n"
            "Download from: https://www.caa.co.uk/data-and-analysis/uk-aviation-market/airports/uk-airport-data/\n"
            "Place files in data/bronze/caa/ (see README for naming conventions)."
        )

    airport_frames, route_frames = [], []

    for f in files:
        try:
            if "route" in f.stem.lower():
                route_frames.append(read_route_stats(f))
            else:
                airport_frames.append(read_airport_stats(f))
        except Exception as e:
            warnings.warn(f"Skipping {f.name}: {e}")

    result: dict[str, pd.DataFrame] = {}
    if airport_frames:
        result["airport_stats"] = pd.concat(airport_frames, ignore_index=True)
    if route_frames:
        result["route_stats"] = pd.concat(route_frames, ignore_index=True)

    return result


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normalise_col(col: str) -> str:
    return re.sub(r"\s+", "_", str(col).strip().lower().replace("-", "_"))


def _infer_period_from_filename(filepath: Path) -> str:
    m = re.search(r"(20\d{2})", filepath.stem)
    return m.group(1) if m else "unknown"
