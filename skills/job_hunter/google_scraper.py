"""
google_scraper.py
=================
Claude Skill: job_hunter  ·  Phase 1 — Scrape

Scrape job listings using JobSpy's Google backend with a natural-language
search term so the scraper works correctly without any site: operator.

Usage
-----
    python skills/job_hunter/google_scraper.py \
        --search_term "Software Developer" \
        --location "Germany" \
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
DEFAULT_OUTPUT_DIR: str = str(Path(__file__).resolve().parent / "output")

# ---------------------------------------------------------------------------
# Query builder
# ---------------------------------------------------------------------------


def build_google_query(
    search_term: str,
    location: str,
    experience_level: str = "",
    german_required: bool = False,
) -> str:
    """Build a natural-language Google search query for JobSpy.

    Example output::

        Software Developer jobs in Germany Senior
    """
    parts: list[str] = [search_term, "jobs", "in", location]
    if experience_level:
        parts.append(experience_level)
    if german_required:
        parts.append("German")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Core scraper
# ---------------------------------------------------------------------------


def run_scraper(
    search_term: str,
    location: str,
    *,
    experience_level: str = "",
    german_required: bool = False,
    results: int = DEFAULT_RESULTS,
    hours_old: int = DEFAULT_HOURS_OLD,
    output_dir: str | None = None,
) -> tuple[bool, str]:
    """Execute the Google scrape via JobSpy and save results to CSV.

    Returns
    -------
    (success, message_or_filepath)
    """
    google_query = build_google_query(
        search_term, location, experience_level, german_required
    )

    print("=" * 60)
    print("  Job Hunter — Google Scraper")
    print("=" * 60)
    print(f"  Google query  : {google_query}")
    print(f"  Location      : {location}")
    print(f"  Max results   : {results}")
    print(f"  Max age       : {hours_old}h")
    print("=" * 60)
    print()

    try:
        jobs = scrape_jobs(
            site_name=["google"],
            search_term=search_term,
            google_search_term=google_query,
            location=location,
            results_wanted=results,
            hours_old=hours_old,
        )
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
    filename = f"google_{safe_term}_{timestamp}.csv"
    filepath = os.path.join(target_dir, filename)

    jobs.to_csv(filepath, quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)

    print(f"[+] Scraped {len(jobs)} job(s).")
    print(f"[+] Saved  → {os.path.abspath(filepath)}")

    # Quick preview
    preview_cols = [c for c in ["title", "company", "location", "date_posted", "job_url"] if c in jobs.columns]
    if preview_cols:
        print()
        print(jobs[preview_cols].head(10).to_string(index=False))

    return True, filepath


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Google job scraper (Claude Skill: job_hunter)"
    )
    p.add_argument("--search_term", required=True, help="Job title / keywords")
    p.add_argument("--location", required=True, help="Geographic location")
    p.add_argument("--experience_level", default="", help="e.g. 'Junior', 'Senior'")
    p.add_argument("--german_required", action="store_true", help="Append 'German'")
    p.add_argument("--results", type=int, default=DEFAULT_RESULTS)
    p.add_argument("--hours_old", type=int, default=DEFAULT_HOURS_OLD)
    p.add_argument("--output_dir", default=None)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    ok, _ = run_scraper(
        search_term=args.search_term,
        location=args.location,
        experience_level=args.experience_level,
        german_required=args.german_required,
        results=args.results,
        hours_old=args.hours_old,
        output_dir=args.output_dir,
    )
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
