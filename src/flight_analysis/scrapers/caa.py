"""
CAA website scraper — crawls the 3-level hierarchy and downloads CSV data files.

Site structure
--------------
Index page  →  year pages  →  period pages  →  /Documents/Download/... links

  e.g.
  /airports/uk-airport-data/
    /airports/uk-airport-data/uk-airport-data-2024/
      /airports/uk-airport-data/uk-airport-data-2024/annual-2024/
        /Documents/Download/11911/.../16999   "Table 01 Size of UK Airports (CSV document)"
        /Documents/Download/11911/.../17000   "Table 03 1 Aircraft Movements (CSV document)"
        ...

Only CSV documents are downloaded (PDFs are skipped).

Table classification
--------------------
  Table 12 files  →  route_stats_<period>_<year>_<slug>.csv
  All others      →  airport_stats_<period>_<year>_<slug>.csv

Key tables
----------
  Table 01  — Size of UK airports (terminal passengers)
  Table 09  — Terminal and transit passengers
  Table 12.1 — International air pax route analysis
  Table 12.2 — Domestic air pax route analysis
  Table 03  — Aircraft movements
"""
from __future__ import annotations

import re
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

from ..paths import BRONZE_CAA

BASE_URL = "https://www.caa.co.uk"

INDEX_PAGES = {
    "airport": f"{BASE_URL}/data-and-analysis/uk-aviation-market/airports/uk-airport-data/",
    "airline": f"{BASE_URL}/data-and-analysis/uk-aviation-market/airlines/uk-airline-data/",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
}

REQUEST_DELAY = 1.0

# Matches /uk-airport-data-2024/ or /uk-airline-data-2024/
_YEAR_PAGE_RE = re.compile(r"/uk-(?:airport|airline)-data-(\d{4})/?$")

# Matches /annual-2024/ or /january-2024/ etc.
_PERIOD_PAGE_RE = re.compile(
    r"/(annual|january|february|march|april|may|june|july|august|september|october|november|december)"
    r"-(\d{4})/?$"
)


# ---------------------------------------------------------------------------
# Crawl helpers
# ---------------------------------------------------------------------------

def _get(url: str, session: requests.Session) -> BeautifulSoup:
    resp = session.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    time.sleep(REQUEST_DELAY)
    return BeautifulSoup(resp.text, "html.parser")


def _discover_year_pages(index_url: str, session: requests.Session, year_from: int | None, year_to: int | None) -> list[dict]:
    soup = _get(index_url, session)
    pages = []
    for a in soup.find_all("a", href=True):
        m = _YEAR_PAGE_RE.search(a["href"])
        if not m:
            continue
        year = int(m.group(1))
        if year_from and year < year_from:
            continue
        if year_to and year > year_to:
            continue
        pages.append({"url": urljoin(BASE_URL, a["href"]), "year": year})
    return pages


def _discover_period_pages(year_url: str, session: requests.Session, period_filter: str) -> list[dict]:
    soup = _get(year_url, session)
    pages = []
    for a in soup.find_all("a", href=True):
        m = _PERIOD_PAGE_RE.search(a["href"])
        if not m:
            continue
        period_name, year = m.group(1), m.group(2)
        is_annual = (period_name == "annual")
        if period_filter == "annual" and not is_annual:
            continue
        if period_filter == "monthly" and is_annual:
            continue
        pages.append({
            "url": urljoin(BASE_URL, a["href"]),
            "year": int(year),
            "period": period_name,
            "is_annual": is_annual,
        })
    return pages


def _discover_download_links(period_url: str, year: int, period: str, session: requests.Session, tables: list[str] | None) -> list[dict]:
    soup = _get(period_url, session)
    links = []
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if "/Documents/Download/" not in href:
            continue

        text = a.get_text(" ", strip=True)

        # Skip PDFs
        if "(PDF" in text or "(pdf" in text:
            continue
        # Only CSVs
        if "(CSV" not in text and "(csv" not in text:
            continue

        # Extract table identifier (e.g. "12 1", "01", "09")
        table_match = re.match(r"Table\s+([\d\s]+)", text, re.IGNORECASE)
        table_id = table_match.group(1).strip() if table_match else ""

        # Filter by requested tables if specified
        if tables:
            if not any(table_id.startswith(t) for t in tables):
                continue

        # Classify
        is_route = bool(re.match(r"12", table_id))
        file_type = "route_stats" if is_route else "airport_stats"

        # Build target filename
        slug = _slugify(re.sub(r"\s*\(CSV document\)", "", text, flags=re.IGNORECASE))
        target_name = f"{file_type}_{period}_{year}_{slug}.csv"

        links.append({
            "url": urljoin(BASE_URL, href),
            "link_text": text,
            "table_id": table_id,
            "file_type": file_type,
            "year": year,
            "period": period,
            "target_filename": target_name,
        })
    return links


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def discover_all(
    year_from: int | None = None,
    year_to: int | None = None,
    period: str = "annual",
    tables: list[str] | None = None,
    sources: dict[str, str] | None = None,
) -> list[dict]:
    """
    Crawl CAA pages and return metadata for all matching CSV download links.

    Parameters
    ----------
    year_from : earliest year to include (inclusive)
    year_to   : latest year to include (inclusive)
    period    : 'annual' (default), 'monthly', or 'all'
    tables    : list of table number prefixes to include, e.g. ['01', '09', '12']
                None = all tables
    sources   : override default INDEX_PAGES
    """
    session = requests.Session()
    all_links: list[dict] = []
    seen_urls: set[str] = set()

    for label, index_url in (sources or INDEX_PAGES).items():
        year_pages = _discover_year_pages(index_url, session, year_from, year_to)

        for yp in year_pages:
            period_pages = _discover_period_pages(yp["url"], session, period)

            for pp in period_pages:
                links = _discover_download_links(pp["url"], pp["year"], pp["period"], session, tables)
                for link in links:
                    if link["url"] not in seen_urls:
                        seen_urls.add(link["url"])
                        all_links.append(link)

    return all_links


def download_all(
    links: list[dict],
    dest_dir: Path | None = None,
    skip_existing: bool = True,
    dry_run: bool = False,
) -> dict[str, list[str]]:
    """
    Download a list of discovered file links.

    Returns dict with keys 'downloaded', 'skipped', 'failed'.
    """
    dest_dir = dest_dir or BRONZE_CAA
    dest_dir.mkdir(parents=True, exist_ok=True)
    results: dict[str, list[str]] = {"downloaded": [], "skipped": [], "failed": []}
    session = requests.Session()

    for link in links:
        dest = dest_dir / link["target_filename"]

        if skip_existing and dest.exists():
            results["skipped"].append(link["target_filename"])
            continue

        if dry_run:
            results["downloaded"].append(link["target_filename"])
            continue

        try:
            _download_file(link["url"], dest, session)
            results["downloaded"].append(link["target_filename"])
        except Exception as e:
            results["failed"].append(f"{link['target_filename']}: {e}")

    return results


# ---------------------------------------------------------------------------
# Download helper
# ---------------------------------------------------------------------------

def _download_file(url: str, dest: Path, session: requests.Session, chunk_size: int = 65_536) -> None:
    resp = session.get(url, headers=HEADERS, stream=True, timeout=60)
    resp.raise_for_status()
    total = int(resp.headers.get("content-length", 0)) or None

    with dest.open("wb") as fh, tqdm(total=total, unit="B", unit_scale=True, desc=dest.name[:45], leave=False) as bar:
        for chunk in resp.iter_content(chunk_size):
            fh.write(chunk)
            bar.update(len(chunk))

    time.sleep(REQUEST_DELAY)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w]+", "_", text)
    return text[:60].strip("_")
