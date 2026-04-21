"""
Marimo notebook: Explore CAA Airport Data
Run with: marimo run notebooks/marimo/01_explore_caa.py
Edit with: marimo edit notebooks/marimo/01_explore_caa.py
"""
import marimo

__generated_with = "0.9.0"
app = marimo.App(width="medium", title="UK Airport Data Explorer")


@app.cell
def _():
    import sys
    sys.path.insert(0, "../../src")

    import marimo as mo
    import pandas as pd
    import plotly.express as px
    from pathlib import Path
    from flight_analysis.paths import SILVER, GOLD
    return GOLD, SILVER, mo, pd, px


@app.cell
def _(SILVER, mo, pd):
    airports_path = SILVER / "airports.parquet"

    if not airports_path.exists():
        mo.stop(
            True,
            mo.callout(
                mo.md(
                    "**Data not found.**\n\n"
                    "Download CAA data and run:\n"
                    "```bash\n"
                    "python scripts/build_silver.py --only airports\n"
                    "```"
                ),
                kind="danger",
            ),
        )

    df = pd.read_parquet(airports_path)
    return airports_path, df


@app.cell
def _(df, mo):
    mo.md(f"""
    # UK Airport Data Explorer

    Dataset contains **{len(df):,} rows** across **{df['airport'].nunique()} airports**
    and periods: {', '.join(sorted(df['period'].astype(str).unique()))}
    """)


@app.cell
def _(df, mo):
    airports = sorted(df["airport"].unique())
    airport_selector = mo.ui.multiselect(
        options=airports,
        value=df.groupby("airport")["terminal_pax"].sum().nlargest(5).index.tolist(),
        label="Select airports to compare",
    )
    airport_selector


@app.cell
def _(airport_selector, df, mo, px):
    if not airport_selector.value:
        mo.stop(True, mo.callout(mo.md("Select at least one airport above."), kind="warn"))

    trend = df[df["airport"].isin(airport_selector.value)].copy()
    trend["period"] = trend["period"].astype(str)
    trend = trend.sort_values(["airport", "period"])

    fig = px.line(
        trend,
        x="period",
        y="terminal_pax",
        color="airport",
        markers=True,
        title="Terminal Passengers Over Time",
        labels={"terminal_pax": "Terminal passengers", "period": "Year"},
    )
    mo.ui.plotly(fig)


@app.cell
def _(df, mo, pd, px):
    mo.md("## Top airports — latest period")


@app.cell
def _(df, mo, px):
    latest_period = df["period"].astype(str).max()
    latest = df[df["period"].astype(str) == latest_period].nlargest(15, "terminal_pax")

    fig2 = px.bar(
        latest,
        x="terminal_pax",
        y="airport",
        orientation="h",
        title=f"Top 15 Airports by Terminal Passengers — {latest_period}",
        labels={"terminal_pax": "Terminal passengers", "airport": ""},
        color="terminal_pax",
        color_continuous_scale="Blues",
    )
    fig2.update_layout(yaxis={"categoryorder": "total ascending"}, showlegend=False)
    mo.ui.plotly(fig2)


@app.cell
def _(GOLD, df, mo, pd, px):
    mo.md("## Year-on-year change")


@app.cell
def _(GOLD, mo, px):
    vol_path = GOLD / "passenger_volumes.parquet"
    if not vol_path.exists():
        mo.stop(
            True,
            mo.callout(
                mo.md("Run `python scripts/build_gold.py` to generate passenger_volumes.parquet"),
                kind="info",
            ),
        )

    import pandas as _pd
    vol = _pd.read_parquet(vol_path)
    latest_vol = vol[vol["period"] == vol["period"].max()].dropna(subset=["yoy_change_pct"])
    latest_vol = latest_vol.nlargest(20, "terminal_pax")

    fig3 = px.bar(
        latest_vol.sort_values("yoy_change_pct"),
        x="airport",
        y="yoy_change_pct",
        title=f"Year-on-Year Passenger Change — {vol['period'].max()}",
        labels={"yoy_change_pct": "YoY change (%)", "airport": ""},
        color="yoy_change_pct",
        color_continuous_scale="RdYlGn",
        color_continuous_midpoint=0,
    )
    fig3.update_xaxes(tickangle=45)
    mo.ui.plotly(fig3)


@app.cell
def _(df, mo):
    mo.md("## Raw data sample")


@app.cell
def _(df, mo):
    mo.ui.table(df.head(100))


if __name__ == "__main__":
    app.run()
