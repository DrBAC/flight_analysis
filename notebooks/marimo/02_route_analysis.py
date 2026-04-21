"""
Marimo notebook: Route Network Analysis
Run with: marimo run notebooks/marimo/02_route_analysis.py
Edit with: marimo edit notebooks/marimo/02_route_analysis.py
"""
import marimo

__generated_with = "0.9.0"
app = marimo.App(width="full", title="UK Route Network Analysis")


@app.cell
def _():
    import sys
    sys.path.insert(0, "../../src")

    import marimo as mo
    import pandas as pd
    import networkx as nx
    import plotly.express as px
    import plotly.graph_objects as go
    from flight_analysis.paths import SILVER, GOLD
    return GOLD, SILVER, go, mo, nx, pd, px


@app.cell
def _(SILVER, mo, pd):
    routes_path = SILVER / "routes.parquet"
    if not routes_path.exists():
        mo.stop(
            True,
            mo.callout(
                mo.md("Run: `python scripts/build_silver.py --only routes`"),
                kind="danger",
            ),
        )
    routes = pd.read_parquet(routes_path)
    return routes, routes_path


@app.cell
def _(GOLD, mo, pd):
    net_path = GOLD / "route_network.parquet"
    if not net_path.exists():
        mo.stop(
            True,
            mo.callout(
                mo.md("Run: `python scripts/build_gold.py --only route_network`"),
                kind="danger",
            ),
        )
    net = pd.read_parquet(net_path)
    return net, net_path


@app.cell
def _(mo, net, routes):
    mo.md(f"""
    # UK Route Network Analysis

    - **{len(routes):,}** route-period records
    - **{net['origin'].nunique()}** unique origin airports
    - **{len(net):,}** unique O-D pairs in network
    - Periods covered: {', '.join(sorted(routes['period'].astype(str).unique()))}
    """)


@app.cell
def _(mo):
    mo.md("## Top routes by passengers")


@app.cell
def _(mo, net, px):
    n_routes = mo.ui.slider(10, 50, value=20, step=5, label="Number of routes to show")
    n_routes


@app.cell
def _(mo, n_routes, net, px):
    top = net.nlargest(n_routes.value, "total_pax").copy()
    top["route"] = top["origin"] + " → " + top["destination"]

    fig = px.bar(
        top.sort_values("total_pax"),
        x="total_pax",
        y="route",
        orientation="h",
        title=f"Top {n_routes.value} Routes by Total Passengers",
        labels={"total_pax": "Total passengers", "route": ""},
        color="total_pax",
        color_continuous_scale="Viridis",
    )
    fig.update_layout(height=600, yaxis={"categoryorder": "total ascending"})
    mo.ui.plotly(fig)


@app.cell
def _(mo):
    mo.md("## Network centrality")


@app.cell
def _(mo, net, nx, pd, px):
    G = nx.DiGraph()
    for _, row in net.iterrows():
        G.add_edge(row["origin"], row["destination"], weight=float(row["total_pax"]))

    centrality = pd.DataFrame({
        "airport": list(G.nodes()),
        "degree": [G.degree(n) for n in G.nodes()],
        "betweenness": list(nx.betweenness_centrality(G, weight="weight").values()),
        "pagerank": list(nx.pagerank(G, weight="weight").values()),
    }).sort_values("degree", ascending=False)

    fig2 = px.scatter(
        centrality.head(40),
        x="degree",
        y="betweenness",
        size="pagerank",
        hover_name="airport",
        color="pagerank",
        color_continuous_scale="Plasma",
        title="Airport Network Centrality (top 40 by degree)",
        labels={"degree": "Connections", "betweenness": "Betweenness centrality"},
    )
    mo.ui.plotly(fig2)


@app.cell
def _(mo):
    mo.md("## Route growth: winners and losers")


@app.cell
def _(mo, net, px):
    net_clean = net.dropna(subset=["growth_rate_pct"])
    top_n = 10

    extremes = pd.concat([
        net_clean.nlargest(top_n, "growth_rate_pct"),
        net_clean.nsmallest(top_n, "growth_rate_pct"),
    ])
    import pandas as _pd
    extremes = extremes.copy()
    extremes["route"] = extremes["origin"] + " → " + extremes["destination"]

    fig3 = px.bar(
        extremes.sort_values("growth_rate_pct"),
        x="growth_rate_pct",
        y="route",
        orientation="h",
        title=f"Top {top_n} Growing and Declining Routes",
        labels={"growth_rate_pct": "Growth rate (%)", "route": ""},
        color="growth_rate_pct",
        color_continuous_scale="RdYlGn",
        color_continuous_midpoint=0,
    )
    fig3.update_layout(height=600)
    mo.ui.plotly(fig3)


@app.cell
def _(GOLD, mo):
    mo.md("## New routes (detected in last 3 periods)")


@app.cell
def _(GOLD, mo):
    new_path = GOLD / "new_routes.parquet"
    if not new_path.exists():
        mo.stop(
            True,
            mo.callout(mo.md("Run: `python scripts/build_gold.py --only new_routes`"), kind="info"),
        )
    import pandas as _pd2
    new_routes = _pd2.read_parquet(new_path)
    mo.md(f"**{len(new_routes)} new routes** detected.")


@app.cell
def _(GOLD, mo):
    import pandas as _pd3
    new_path2 = GOLD / "new_routes.parquet"
    if new_path2.exists():
        new_routes2 = _pd3.read_parquet(new_path2)
        mo.ui.table(new_routes2.sort_values("initial_pax", ascending=False).head(30))


if __name__ == "__main__":
    app.run()
