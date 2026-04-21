# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Portfolio data analysis project exploring UK air traffic patterns. Core questions:
- Which airports and routes are busiest (and how has this changed over time)?
- When do new routes appear, and are they quickly copied by competitors?
- How many people are in the air at any given time?

## Intended Architecture

Lakehouse pattern with three layers:

**Bronze** — raw ingested data (CAA CSVs, OpenSky dumps)  
**Silver** — cleaned/normalised tables (flights with timestamped trajectories, airport/route dimensions)  
**Gold** — analytical outputs (route network graph, rolling passenger volumes, "airborne population" estimator)

The airborne population estimate follows: `people_in_air ≈ Σ (aircraft × avg_load_factor × seats)`

## Key Data Sources

| Source | What it provides | Notes |
|--------|-----------------|-------|
| CAA airport/airline data | Monthly UK stats: passengers, movements, routes (~60 airports, decades of history) | Free, official, clean |
| OpenSky Network | ADS-B trajectories (lat/long/altitude/timestamp), near real-time | Best open option; weaker over oceans |
| BTS (US) | Every US flight with delays, routes, aircraft | Good sandbox before global scaling |
| Eurocontrol | Europe-wide airspace usage, delay causes | Sector-level flight counts |
| Aviationstack / FlightAware | Scheduled routes + real-time status | Paid/freemium |
| OAG | Airline schedules (gold standard for route launch detection) | Paid |

## V1 Target ("UK Air Travel Pulse")

1. Top 10 UK airports — time series of passengers/movements  
2. Top 20 routes — network graph (airports = nodes, routes = weighted edges)  
3. New routes detected in last 12 months  
4. Estimated planes airborne over Europe (snapshot)

## Known Constraints

- "People in the air" is an estimation problem — no ground-truth headcount exists
- ADS-B coverage degrades over oceans; route inference from trajectories requires clustering
- Airline schedule data is often paywalled; CAA data won't give intra-day flight counts
