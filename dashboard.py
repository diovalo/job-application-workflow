"""
dashboard.py
============
Streamlit UI for the Job Hunter workflow.

Launch:
    streamlit run dashboard.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

SCRAPER_PATH = Path(__file__).resolve().parent / "skills" / "job_hunter" / "scraper.py"
ALL_SITES = ["indeed", "linkedin", "glassdoor", "zip_recruiter", "google"]

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Job Hunter",
    page_icon="💼",
    layout="wide",
)

st.title("💼 Job Hunter")
st.caption("Powered by JobSpy — search multiple job boards in one click.")

# ---------------------------------------------------------------------------
# Sidebar — inputs
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("Search Parameters")

    search_term = st.text_input(
        "Job Title",
        value="Software Developer",
        placeholder="e.g. Data Engineer",
    )

    location = st.text_input(
        "Location",
        value="Germany",
        placeholder="e.g. Berlin, Germany",
    )

    country = st.text_input(
        "Country (for Indeed)",
        value="germany",
        placeholder="e.g. germany, usa, uk",
        help="Passed as country_indeed to JobSpy. Required for non-US Indeed searches.",
    )

    selected_sites = st.multiselect(
        "Job Boards",
        options=ALL_SITES,
        default=["indeed"],
        help="Select one or more job boards to search.",
    )

    results_per_site = st.number_input(
        "Results per site",
        min_value=1,
        max_value=100,
        value=20,
        step=5,
    )

    hours_old = st.number_input(
        "Max listing age (hours)",
        min_value=24,
        max_value=2160,
        value=720,
        step=24,
        help="720 = 30 days",
    )

    run_button = st.button("🔍 Run Scraper", use_container_width=True, type="primary")

# ---------------------------------------------------------------------------
# Run scraper
# ---------------------------------------------------------------------------

if run_button:
    if not search_term.strip():
        st.error("Please enter a Job Title.")
        st.stop()
    if not location.strip():
        st.error("Please enter a Location.")
        st.stop()
    if not selected_sites:
        st.error("Please select at least one job board.")
        st.stop()

    sites_arg = ",".join(selected_sites)
    cmd = [
        sys.executable,
        str(SCRAPER_PATH),
        "--search_term", search_term,
        "--location", location,
        "--sites", sites_arg,
        "--results", str(results_per_site),
        "--hours_old", str(hours_old),
        "--country", country.strip().lower(),
    ]

    with st.spinner(f"Scraping {sites_arg} for **{search_term}** in **{location}**…"):
        result = subprocess.run(cmd, capture_output=True, text=True)

    # ---- Parse saved filepath from scraper stdout ----
    csv_path: str | None = None
    for line in result.stdout.splitlines():
        if line.startswith("[+] Saved  ->"):
            csv_path = line.split("->", 1)[-1].strip()
            break

    # Show raw scraper output in an expander for debugging
    with st.expander("Scraper log", expanded=False):
        st.code(result.stdout or "(no output)", language="text")
        if result.stderr:
            st.code(result.stderr, language="text")

    if result.returncode != 0 or csv_path is None:
        st.error("Scraper returned no results or encountered an error. See the log above.")
        st.stop()

    # ---- Load and display results ----
    try:
        df = pd.read_csv(csv_path)
    except Exception as exc:
        st.error(f"Could not read CSV: {exc}")
        st.stop()

    st.success(f"Found **{len(df)}** job(s) across {sites_arg}.")

    # ---- Summary metrics ----
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Jobs", len(df))
    col2.metric("Job Boards", len(selected_sites))
    if "company" in df.columns:
        col3.metric("Unique Companies", df["company"].nunique())

    st.divider()

    # ---- Filters ----
    filter_cols = st.columns(3)
    site_filter = (
        filter_cols[0].multiselect("Filter by site", options=sorted(df["site"].unique()), default=list(df["site"].unique()))
        if "site" in df.columns else None
    )
    company_search = filter_cols[1].text_input("Search company", placeholder="e.g. Google")
    title_search = filter_cols[2].text_input("Search title", placeholder="e.g. Senior")

    filtered = df.copy()
    if site_filter is not None:
        filtered = filtered[filtered["site"].isin(site_filter)]
    if company_search and "company" in filtered.columns:
        filtered = filtered[filtered["company"].str.contains(company_search, case=False, na=False)]
    if title_search and "title" in filtered.columns:
        filtered = filtered[filtered["title"].str.contains(title_search, case=False, na=False)]

    # ---- Preferred column order ----
    preferred = ["title", "company", "location", "site", "date_posted", "job_type", "job_url"]
    display_cols = [c for c in preferred if c in filtered.columns] + [
        c for c in filtered.columns if c not in preferred
    ]

    st.dataframe(
        filtered[display_cols],
        use_container_width=True,
        hide_index=True,
        column_config={
            "job_url": st.column_config.LinkColumn("Job URL"),
            "date_posted": st.column_config.DateColumn("Date Posted"),
        },
    )

    # ---- Download button ----
    st.download_button(
        label="⬇️ Download CSV",
        data=Path(csv_path).read_bytes(),
        file_name=Path(csv_path).name,
        mime="text/csv",
    )
