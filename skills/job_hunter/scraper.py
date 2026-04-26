"""
scraper.py
==========
Claude Skill: job_hunter  ·  Phase 1 -- Scrape

Scrape job listings via JobSpy across one or more job boards.
Each site is scraped individually with a try/except so a blocked or
broken site never kills results from the others.

Supports: indeed, linkedin, glassdoor, zip_recruiter, google.

Usage
-----
    python skills/job_hunter/scraper.py \
        --search_term "Software Developer" \
        --location "Berlin, Munich, Hamburg" \
        --sites "indeed,linkedin,glassdoor" \
        --country "germany" \
        --results 25

Requirements
------------
    pip install python-jobspy pandas
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
from jobspy import scrape_jobs

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

DEFAULT_HOURS_OLD: float = 720      # 30 days
DEFAULT_RESULTS:   int = 20
DEFAULT_SITES: list[str] = ["indeed"]
DEFAULT_OUTPUT_DIR: str = str(Path(__file__).resolve().parent / "output")

SUPPORTED_SITES = {"indeed", "linkedin", "glassdoor", "zip_recruiter", "google"}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def parse_sites(raw: str) -> list[str]:
    sites = [s.strip().lower() for s in raw.split(",") if s.strip()]
    invalid = [s for s in sites if s not in SUPPORTED_SITES]
    if invalid:
        raise ValueError(
            f"Unsupported site(s): {invalid}. Choose from {sorted(SUPPORTED_SITES)}"
        )
    return sites


def build_google_query(search_term: str, location: str) -> str:
    return f"{search_term} jobs in {location}"


# ---------------------------------------------------------------------------
# Core scraper — per-site with graceful fallback
# ---------------------------------------------------------------------------


def scrape_single_site(
    site: str,
    search_term: str,
    location: str,
    results: int,
    hours_old: int,
    country: str,
    google_query: str | None,
) -> pd.DataFrame | None:
    """Scrape one site, returning a DataFrame or None on failure."""
    kwargs: dict = dict(
        site_name=[site],
        search_term=search_term,
        location=location,
        results_wanted=results,
        hours_old=hours_old,
        country_indeed=country,
    )
    if site == "google" and google_query:
        kwargs["google_search_term"] = google_query

    try:
        result = scrape_jobs(**kwargs)
        if result is not None and not result.empty:
            print(f"  [+] {site:15s} -> {len(result):>3} job(s) found")
            return result
        else:
            print(f"  [-] {site:15s} -> 0 jobs found")
            return None
    except Exception as exc:
        short = str(exc)[:120].replace("\n", " ")
        print(f"  [!] {site:15s} -> FAILED: {short}")
        return None


def run_scraper(
    search_term: str,
    location: str,
    *,
    sites: list[str] | None = None,
    results: int = DEFAULT_RESULTS,
    hours_old: float = DEFAULT_HOURS_OLD,
    country: str = "germany",
    output_dir: str | None = None,
) -> tuple[bool, str]:
    """Scrape each site and location individually and combine results.

    location may be a comma-separated string (e.g. "Berlin, Munich, Hamburg").
    Returns (success, csv_filepath_or_error_message).
    """
    site_list     = sites or DEFAULT_SITES
    location_list = [loc.strip() for loc in location.split(",") if loc.strip()]

    print("=" * 60)
    print("  Job Hunter -- Multi-Site / Multi-Location Scraper")
    print("=" * 60)
    print(f"  Sites       : {', '.join(site_list)}")
    print(f"  Search term : {search_term}")
    print(f"  Locations   : {', '.join(location_list)}")
    print(f"  Country     : {country}")
    print(f"  Max results : {results} per site / location")
    print(f"  Max age     : {hours_old}h")
    print("=" * 60)
    print()

    # ---- Scrape each location x site with individual fallback ----
    all_dfs: list[pd.DataFrame] = []
    for loc in location_list:
        google_query = build_google_query(search_term, loc) if "google" in site_list else None
        if len(location_list) > 1:
            print(f"  >> Location: {loc}")
        for site in site_list:
            df = scrape_single_site(
                site, search_term, loc, results, hours_old, country, google_query
            )
            if df is not None:
                all_dfs.append(df)
        if len(location_list) > 1:
            print()

    print()

    if not all_dfs:
        msg = "No jobs found from any site or location."
        print(f"[-] {msg}")
        return False, msg

    jobs = pd.concat(all_dfs, ignore_index=True)

    # ---- Write CSV ----
    target_dir = output_dir or DEFAULT_OUTPUT_DIR
    os.makedirs(target_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_term = search_term.replace(" ", "_").lower()
    sites_tag = "_".join(sorted(site_list))
    filename  = f"jobs_{safe_term}_{sites_tag}_{timestamp}.csv"
    filepath  = os.path.join(target_dir, filename)

    jobs.to_csv(filepath, quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)

    n_locs = len(location_list)
    print(f"[+] Total scraped : {len(jobs)} job(s) across {len(site_list)} site(s), {n_locs} location(s).")
    print(f"[+] Saved  -> {os.path.abspath(filepath)}")

    preview_cols = [
        c for c in ["title", "company", "location", "date_posted", "job_url"]
        if c in jobs.columns
    ]
    if preview_cols:
        print()
        print(jobs[preview_cols].head(10).to_string(index=False))

    return True, os.path.abspath(filepath)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Multi-site job scraper (Claude Skill: job_hunter)"
    )
    p.add_argument("--search_term", required=True, help="Job title / keywords")
    p.add_argument("--location",    required=True, help="Geographic location")
    p.add_argument(
        "--sites",
        default=",".join(DEFAULT_SITES),
        help="Comma-separated: indeed,linkedin,glassdoor,zip_recruiter,google",
    )
    p.add_argument("--results",   type=int, default=DEFAULT_RESULTS, help="Results per site")
    p.add_argument("--hours_old", type=float, default=DEFAULT_HOURS_OLD)
    p.add_argument("--country",   default="germany",
                   help="Country for Indeed (e.g. germany, usa, uk)")
    p.add_argument("--output_dir", default=None)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    try:
        site_list = parse_sites(args.sites)
    except ValueError as exc:
        print(f"[-] {exc}")
        sys.exit(1)

    ok, _ = run_scraper(
        search_term=args.search_term,
        location=args.location,
        sites=site_list,
        results=args.results,
        hours_old=args.hours_old,
        country=args.country,
        output_dir=args.output_dir,
    )
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
