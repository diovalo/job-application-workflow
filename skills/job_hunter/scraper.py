"""
scraper.py
==========
Claude Skill: job_hunter  ·  Phase 1 — Scrape

Scrape job listings via JobSpy across one or more job boards.
Supports: indeed, linkedin, glassdoor, zip_recruiter, google.

Usage
-----
    python skills/job_hunter/scraper.py \
        --search_term "Software Developer" \
        --location "Germany" \
        --sites "indeed,linkedin" \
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

from jobspy import scrape_jobs

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------

DEFAULT_HOURS_OLD: int = 720  # 30 days
DEFAULT_RESULTS: int = 20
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
        raise ValueError(f"Unsupported site(s): {invalid}. Choose from {SUPPORTED_SITES}")
    return sites


def build_google_query(search_term: str, location: str) -> str:
    return f"{search_term} jobs in {location}"


# ---------------------------------------------------------------------------
# Core scraper
# ---------------------------------------------------------------------------


def run_scraper(
    search_term: str,
    location: str,
    *,
    sites: list[str] | None = None,
    results: int = DEFAULT_RESULTS,
    hours_old: int = DEFAULT_HOURS_OLD,
    country: str = "germany",
    output_dir: str | None = None,
) -> tuple[bool, str]:
    """Execute the JobSpy scrape and save results to CSV.

    Returns
    -------
    (success, message_or_filepath)
    """
    site_list = sites or DEFAULT_SITES

    google_query = build_google_query(search_term, location) if "google" in site_list else None

    print("=" * 60)
    print("  Job Hunter — Multi-Site Scraper")
    print("=" * 60)
    print(f"  Sites         : {', '.join(site_list)}")
    print(f"  Search term   : {search_term}")
    print(f"  Location      : {location}")
    print(f"  Country       : {country}")
    print(f"  Max results   : {results} per site")
    print(f"  Max age       : {hours_old}h")
    if google_query:
        print(f"  Google query  : {google_query}")
    print("=" * 60)
    print()

    kwargs: dict = dict(
        site_name=site_list,
        search_term=search_term,
        location=location,
        results_wanted=results,
        hours_old=hours_old,
        country_indeed=country,
    )
    if google_query:
        kwargs["google_search_term"] = google_query

    try:
        jobs = scrape_jobs(**kwargs)
    except Exception as exc:
        msg = f"JobSpy error: {exc}"
        print(f"[-] {msg}")
        return False, msg

    if jobs is None or jobs.empty:
        msg = "No jobs found for the given criteria."
        print(f"[-] {msg}")
        return False, msg

    # ---- Write CSV ----
    target_dir = output_dir or DEFAULT_OUTPUT_DIR
    os.makedirs(target_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_term = search_term.replace(" ", "_").lower()
    sites_tag = "_".join(sorted(site_list))
    filename = f"jobs_{safe_term}_{sites_tag}_{timestamp}.csv"
    filepath = os.path.join(target_dir, filename)

    jobs.to_csv(filepath, quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)

    print(f"[+] Scraped {len(jobs)} job(s).")
    print(f"[+] Saved  -> {os.path.abspath(filepath)}")

    preview_cols = [c for c in ["title", "company", "location", "date_posted", "job_url"] if c in jobs.columns]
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
    p.add_argument("--location", required=True, help="Geographic location")
    p.add_argument(
        "--sites",
        default=",".join(DEFAULT_SITES),
        help="Comma-separated list of job boards (indeed,linkedin,glassdoor,zip_recruiter,google)",
    )
    p.add_argument("--results", type=int, default=DEFAULT_RESULTS, help="Results per site")
    p.add_argument("--hours_old", type=int, default=DEFAULT_HOURS_OLD)
    p.add_argument("--country", default="germany", help="Country for Indeed (e.g. germany, usa, uk)")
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
