"""DuckDB connection with auto-registered views over the parquet lake."""
from __future__ import annotations

import duckdb

from .paths import GOLD, SILVER, WAREHOUSE


def connect(readonly: bool = False) -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection with silver_* and gold_* views registered."""
    con = duckdb.connect(str(WAREHOUSE), read_only=readonly)
    _register_views(con)
    return con


def _register_views(con: duckdb.DuckDBPyConnection) -> None:
    for layer, directory in [("silver", SILVER), ("gold", GOLD)]:
        for f in directory.glob("*.parquet"):
            con.execute(
                f"CREATE OR REPLACE VIEW {layer}_{f.stem} "
                f"AS SELECT * FROM read_parquet('{f}')"
            )


def query(sql: str) -> "pd.DataFrame":
    """Run SQL against the warehouse and return a DataFrame."""
    with connect(readonly=True) as con:
        return con.execute(sql).df()
