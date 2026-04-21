from pathlib import Path

ROOT = Path(__file__).parents[2]

DATA = ROOT / "data"
BRONZE = DATA / "bronze"
SILVER = DATA / "silver"
GOLD = DATA / "gold"

BRONZE_CAA = BRONZE / "caa"
BRONZE_OPENSKY = BRONZE / "opensky"

WAREHOUSE = ROOT / "warehouse.duckdb"


def ensure_dirs() -> None:
    for d in [BRONZE_CAA, BRONZE_OPENSKY, SILVER, GOLD]:
        d.mkdir(parents=True, exist_ok=True)
