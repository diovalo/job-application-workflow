"""
dashboard.py
============
Streamlit UI for the Job Hunter workflow.

Launch:
    streamlit run dashboard.py
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

SCRAPER_PATH  = Path(__file__).resolve().parent / "skills" / "job_hunter" / "scraper.py"
TAILOR_PATH   = Path(__file__).resolve().parent / "skills" / "job_hunter" / "resume_tailor.py"
RESOURCES_DIR = Path(__file__).resolve().parent / "resources"
ALL_SITES     = ["indeed", "linkedin", "glassdoor", "zip_recruiter", "google"]

DISPLAY_COLS = [
    "Experience Tag", "Est. Base", "Est. Potential",
    "title", "company", "location", "site",
    "date_posted", "job_type", "job_url",
]

EXP_TAG_OPTIONS = ["Internship", "Werkstudent", "Junior/Fresher", "Mid-level", "Senior"]

# ---------------------------------------------------------------------------
# Experience tagger — multilingual (EN / DE / FR / NL)
# ---------------------------------------------------------------------------

_EXP_KEYWORDS: dict[str, list[str]] = {
    "Internship": [
        # EN
        "intern", "internship", "trainee", "apprentice", "placement student",
        # DE
        "praktikant", "praktikantin", "praktikum", "ausbildung", "azubi", "volontariat",
        # FR
        "stagiaire", "stage ", "alternant", "alternance",
        # NL
        "stagiair", "stageplaats",
    ],
    "Werkstudent": [
        # DE
        "werkstudent", "werkstudentin", "studentische hilfskraft", "hiwi",
        # EN
        "working student", "student worker", "student assistant",
    ],
    "Junior/Fresher": [
        # EN
        "junior", "jr.", "fresher", "entry level", "entry-level",
        "graduate", "new grad", "recent graduate", "0-2 years", "1-2 years",
        # DE
        "berufseinsteiger", "absolvent", "einsteiger", "einstieg",
        # FR
        "debutant", "jeune diplome",
        # NL
        "starter", "beginnend",
    ],
    "Senior": [
        # EN
        "senior", "sr.", "lead ", "principal", "staff engineer", "architect",
        "engineering manager", "head of", "director", "vice president",
        "5+ years", "7+ years", "8+ years", "10+ years",
        # DE
        "leitend", "teamleiter", "abteilungsleiter",
        # FR
        "responsable", "lead ",
        # NL
        "hoofd",
    ],
    "Mid-level": [
        # EN
        "mid-level", "medior", "intermediate", "experienced developer",
        "2-5 years", "3-5 years", "4+ years",
        # DE
        "mehrjahrig", "mehrjahrige", "erfahren",
        # FR
        "confirme", "experimente",
        # NL
        "medior", "ervaren",
    ],
}


def tag_experience(title: str, description: str) -> str:
    """Classify job seniority from title + first 600 chars of description."""
    combined = f"{title} {str(description)[:600]}".lower()
    # Priority: Internship and Werkstudent are most specific; Senior before Mid-level
    for tag in ["Internship", "Werkstudent", "Junior/Fresher", "Senior", "Mid-level"]:
        for kw in _EXP_KEYWORDS[tag]:
            if kw in combined:
                return tag
    return "Mid-level"


# ---------------------------------------------------------------------------
# Scoring helpers (offline, no API)
# ---------------------------------------------------------------------------

TECH_VOCAB: set[str] = {
    "react", "next.js", "nextjs", "javascript", "typescript", "html", "css",
    "node.js", "nodejs", "node", "express", "api", "rest", "restful",
    "postgresql", "mysql", "mongodb", "redis", "docker", "aws", "git",
    "agile", "scrum", "figma", "ux", "ui", "frontend", "backend",
    "full stack", "fullstack", "full-stack", "java", "spring", "python",
    "angular", "vue", "deployment", "devops", "ci/cd", "github actions",
    "web security", "authentication", "database", "kotlin", "swift",
    "swiftui", "jetpack", "android", "ios", "responsive", "bootstrap",
    "tailwind", "graphql", "microservices", "linux", "bash",
    "web entwicklung", "webentwicklung", "entwickler",
    "machine learning", "deep learning", "nlp", "tensorflow", "pytorch",
    "data analyst", "tableau", "power bi", "visualization",
    "spring boot", "hibernate", "j2ee",
}

ROLE_KEYWORDS: dict[str, list[str]] = {
    "sde": [
        "software developer", "software engineer", "backend", "fullstack",
        "full-stack", "full stack", "web developer", "web entwickler",
        "sde", "react", "next.js", "node", "frontend",
    ],
    "data_analyst": [
        "data analyst", "business intelligence", "bi analyst", "analytics",
        "reporting analyst", "data visualization", "tableau", "power bi",
    ],
    "ml": [
        "machine learning", "deep learning", "data scientist", "nlp",
        "artificial intelligence", "ai engineer", "ml engineer",
        "tensorflow", "pytorch", "neural network",
    ],
    "fsd_java": [
        "java full stack", "java fullstack", "java developer", "spring boot",
        "j2ee", "java backend", "spring mvc", "hibernate",
    ],
}

RESUME_MAP = {
    "sde":          "sde_resume.txt",
    "data_analyst": "data_analyst_resume.txt",
    "ml":           "ml_resume.txt",
    "fsd_java":     "fsd_java_resume.txt",
}


@st.cache_data(show_spinner=False)
def load_base_resumes() -> dict[str, str]:
    result: dict[str, str] = {}
    for role, filename in RESUME_MAP.items():
        p = RESOURCES_DIR / filename
        if p.exists():
            result[role] = p.read_text(encoding="utf-8").lower()
    return result


def classify_role(title: str, description: str) -> str:
    combined = f"{title} {description}".lower()
    scores   = {
        role: sum(1 for kw in kws if kw in combined)
        for role, kws in ROLE_KEYWORDS.items()
    }
    best = max(scores, key=lambda r: scores[r])
    return best if scores[best] > 0 else "sde"


def _kw_score(text: str, jd_keywords: set[str]) -> float:
    if not jd_keywords:
        return 5.5
    hits = sum(1 for kw in jd_keywords if kw in text)
    raw  = hits / len(jd_keywords)
    return round(max(1.0, min(10.0, 3.0 + raw * 7.0)), 1)


def enrich_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Add Est. Base, Est. Potential, and Experience Tag columns."""
    base_resumes    = load_base_resumes()
    base_scores:    list[float] = []
    pot_scores:     list[float] = []
    exp_tags:       list[str]   = []

    for _, row in df.iterrows():
        title = str(row.get("title",       ""))
        desc  = str(row.get("description", ""))
        if desc == "nan":
            desc = ""

        jd_text     = f"{title} {desc}".lower()
        jd_keywords = {kw for kw in TECH_VOCAB if kw in jd_text}

        role        = classify_role(title, desc)
        resume_text = base_resumes.get(role, "")
        base        = _kw_score(resume_text, jd_keywords)
        potential   = round(min(10.0, base + 2.0), 1)
        exp_tag     = tag_experience(title, desc)

        base_scores.append(base)
        pot_scores.append(potential)
        exp_tags.append(exp_tag)

    df = df.copy()
    df.insert(0, "Experience Tag", exp_tags)
    df.insert(0, "Est. Potential", pot_scores)
    df.insert(0, "Est. Base",      base_scores)
    return df


# ---------------------------------------------------------------------------
# Tailor output parser
# ---------------------------------------------------------------------------


def parse_tailor_output(stdout: str) -> dict | None:
    result: dict        = {}
    latex_lines:    list[str] = []
    insights_lines: list[str] = []
    in_latex    = False
    in_insights = False

    for line in stdout.splitlines():
        if   line.startswith("RESULT_BASE_FILE:"):
            result["base_file"] = line.split(":", 1)[1].strip()
        elif line.startswith("RESULT_BASE_SCORE:"):
            try:   result["base_score"]     = int(line.split(":", 1)[1].strip())
            except ValueError: pass
        elif line.startswith("RESULT_TAILORED_SCORE:"):
            try:   result["tailored_score"] = int(line.split(":", 1)[1].strip())
            except ValueError: pass
        elif line.strip() == "LATEX_START":
            in_latex = True
        elif line.strip() == "LATEX_END":
            in_latex = False
        elif line.strip() == "INSIGHTS_START":
            in_insights = True
        elif line.strip() == "INSIGHTS_END":
            in_insights = False
        elif in_latex:
            latex_lines.append(line)
        elif in_insights:
            insights_lines.append(line)

    result["latex"]    = "\n".join(latex_lines).strip()
    result["insights"] = "\n".join(insights_lines).strip()

    if "base_score" in result and "tailored_score" in result and result["latex"]:
        return result
    return None


# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Job Hunter", page_icon="💼", layout="wide")

st.title("💼 Job Hunter")
st.caption("Powered by JobSpy — scrape, score, tag, and tailor resumes in one place.")

# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------

for key in ("df", "csv_path", "tailor_result"):
    if key not in st.session_state:
        st.session_state[key] = None

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.header("Search Parameters")

    search_term = st.text_input("Job Title", value="Software Developer",
                                placeholder="e.g. Data Engineer")
    location    = st.text_input(
        "Locations (comma-separated)", value="Germany",
        placeholder="e.g. Berlin, Munich, Hamburg",
        help="Enter one or more locations separated by commas.",
    )
    country     = st.text_input(
        "Country (for Indeed)", value="germany",
        placeholder="e.g. germany, usa, uk",
        help="Passed as country_indeed to JobSpy. Required for non-US Indeed searches.",
    )
    selected_sites = st.multiselect(
        "Job Boards", options=ALL_SITES, default=["indeed"],
        help="Select one or more job boards to search.",
    )
    results_per_site = st.number_input(
        "Results per site", min_value=1, max_value=100, value=20, step=5
    )
    _AGE_OPTIONS = {
        "15 minutes":   0.25,
        "30 minutes":   0.5,
        "1 hour":       1,
        "3 hours":      3,
        "6 hours":      6,
        "12 hours":     12,
        "24 hours":     24,
        "2 days":       48,
        "3 days":       72,
        "1 week":       168,
        "2 weeks":      336,
        "30 days":      720,
    }
    age_label = st.selectbox(
        "Max listing age",
        options=list(_AGE_OPTIONS.keys()),
        index=len(_AGE_OPTIONS) - 1,  # default: 30 days
        help="Only fetch listings newer than this.",
    )
    hours_old = _AGE_OPTIONS[age_label]
    run_button = st.button("Search Jobs", use_container_width=True, type="primary")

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
        sys.executable, str(SCRAPER_PATH),
        "--search_term", search_term,
        "--location",    location,
        "--sites",       sites_arg,
        "--results",     str(results_per_site),
        "--hours_old",   str(hours_old),
        "--country",     country.strip().lower(),
    ]

    loc_display = location.strip()
    with st.spinner(f"Scraping {sites_arg} for **{search_term}** in **{loc_display}**..."):
        proc = subprocess.run(
            cmd, capture_output=True, text=True,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )

    csv_path: str | None = None
    for line in proc.stdout.splitlines():
        if line.startswith("[+] Saved  ->"):
            csv_path = line.split("->", 1)[-1].strip()
            break

    with st.expander("Scraper log", expanded=False):
        st.code(proc.stdout or "(no output)", language="text")
        if proc.stderr:
            st.code(proc.stderr, language="text")

    if proc.returncode != 0 or csv_path is None:
        st.error("Scraper returned no results or encountered an error. See the log above.")
        st.stop()

    try:
        raw_df = pd.read_csv(csv_path)
    except Exception as exc:
        st.error(f"Could not read CSV: {exc}")
        st.stop()

    with st.spinner("Enriching results with scores and experience tags..."):
        enriched_df = enrich_dataframe(raw_df)

    st.session_state.df           = enriched_df
    st.session_state.csv_path     = csv_path
    st.session_state.tailor_result = None

# ---------------------------------------------------------------------------
# Main results panel
# ---------------------------------------------------------------------------

if st.session_state.df is not None:
    df       = st.session_state.df
    csv_path = st.session_state.csv_path

    # ---- Metrics ----
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Jobs",       len(df))
    c2.metric("Job Boards",       df["site"].nunique()    if "site"    in df.columns else "-")
    c3.metric("Unique Companies", df["company"].nunique() if "company" in df.columns else "-")

    st.divider()

    # ---- Filters ----
    st.subheader("Filter Results")

    row1_c1, row1_c2, row1_c3 = st.columns(3)
    site_options = sorted(df["site"].dropna().unique().tolist()) if "site" in df.columns else []
    site_filter     = row1_c1.multiselect("Site",           options=site_options, default=site_options)
    company_search  = row1_c2.text_input("Search company",  placeholder="e.g. Google")
    title_search    = row1_c3.text_input("Search title",    placeholder="e.g. Senior")

    row2_c1, row2_c2 = st.columns([1, 2])
    min_base_score = row2_c1.slider(
        "Min Base Score", min_value=1.0, max_value=10.0, value=1.0, step=0.5,
        help="Hide jobs whose estimated base score falls below this threshold.",
    )
    exp_tag_filter = row2_c2.multiselect(
        "Experience Level", options=EXP_TAG_OPTIONS, default=EXP_TAG_OPTIONS,
        help="Filter by detected seniority level.",
    )

    loc_options = sorted(df["location"].dropna().unique().tolist()) if "location" in df.columns else []
    loc_filter = st.multiselect(
        "Filter by Location", options=loc_options, default=loc_options,
        help="Select one or more scraped locations to show.",
    )

    # Apply all filters
    filtered = df.copy()
    if site_filter and "site" in filtered.columns:
        filtered = filtered[filtered["site"].isin(site_filter)]
    if company_search and "company" in filtered.columns:
        filtered = filtered[
            filtered["company"].str.contains(company_search, case=False, na=False)
        ]
    if title_search and "title" in filtered.columns:
        filtered = filtered[
            filtered["title"].str.contains(title_search, case=False, na=False)
        ]
    if min_base_score > 1.0 and "Est. Base" in filtered.columns:
        filtered = filtered[filtered["Est. Base"] >= min_base_score]
    if exp_tag_filter and len(exp_tag_filter) < len(EXP_TAG_OPTIONS) and "Experience Tag" in filtered.columns:
        filtered = filtered[filtered["Experience Tag"].isin(exp_tag_filter)]
    if loc_filter and len(loc_filter) < len(loc_options) and "location" in filtered.columns:
        filtered = filtered[filtered["location"].isin(loc_filter)]

    st.caption(f"Showing **{len(filtered)}** of {len(df)} jobs")

    # ---- Table ----
    show_cols  = [c for c in DISPLAY_COLS if c in filtered.columns]
    display_df = filtered[show_cols].reset_index(drop=True)

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "job_url":        st.column_config.LinkColumn("Job URL"),
            "date_posted":    st.column_config.DateColumn("Date Posted"),
            "Est. Base":      st.column_config.NumberColumn("Est. Base",      format="%.1f / 10"),
            "Est. Potential": st.column_config.NumberColumn("Est. Potential", format="%.1f / 10"),
            "Experience Tag": st.column_config.TextColumn("Exp. Level"),
        },
    )

    st.download_button(
        label="Download CSV",
        data=Path(csv_path).read_bytes(),
        file_name=Path(csv_path).name,
        mime="text/csv",
    )

    # -----------------------------------------------------------------------
    # Tailor section
    # -----------------------------------------------------------------------

    st.divider()
    st.subheader("Tailor Resume for a Job")

    if filtered.empty:
        st.info("No jobs match the current filters. Adjust filters above to select a job.")
    else:
        job_labels = {
            f"{row.get('title','?')} @ {row.get('company','?')}  "
            f"[{row.get('site','?')}] [{row.get('Experience Tag','?')}]": idx
            for idx, row in filtered.iterrows()
        }

        selected_label   = st.selectbox(
            "Select a job to tailor for",
            options=list(job_labels.keys()),
            help="Choose the job you want to tailor your resume for.",
        )
        selected_csv_idx = job_labels[selected_label]
        sel_row          = filtered.loc[selected_csv_idx]

        sm1, sm2, sm3 = st.columns(3)
        sm1.metric("Experience Level",  sel_row.get("Experience Tag", "?"))
        sm2.metric("Est. Base Score",   f"{sel_row.get('Est. Base', '?')} / 10")
        sm3.metric("Est. Potential",    f"{sel_row.get('Est. Potential', '?')} / 10")

        tailor_button = st.button(
            "Tailor Resume for Selected Job",
            type="primary",
            use_container_width=True,
        )

        if tailor_button:
            cmd = [
                sys.executable, str(TAILOR_PATH),
                "--job_csv",   csv_path,
                "--job_index", str(selected_csv_idx),
            ]
            with st.spinner("Running tailor pipeline (classify -> rewrite -> score -> insights)..."):
                tailor_proc = subprocess.run(
                    cmd, capture_output=True, text=True,
                    env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                )

            with st.expander("Tailor log", expanded=False):
                st.code(tailor_proc.stdout or "(no output)", language="text")
                if tailor_proc.stderr:
                    st.code(tailor_proc.stderr, language="text")

            parsed = parse_tailor_output(tailor_proc.stdout)
            if parsed:
                st.session_state.tailor_result = parsed
            else:
                st.error("Could not parse tailor output. Check the tailor log above.")

    # ---- Display tailor result ----
    tr = st.session_state.tailor_result
    if tr:
        st.divider()
        st.subheader("Tailoring Result")

        delta = tr["tailored_score"] - tr["base_score"]
        r1, r2, r3 = st.columns(3)
        r1.success(f"Base resume used: **{tr['base_file']}**")
        r2.metric("Actual Base Score",     f"{tr['base_score']} / 10")
        r3.metric("Actual Tailored Score", f"{tr['tailored_score']} / 10",
                  delta=f"+{delta}" if delta >= 0 else str(delta))

        # LaTeX output
        st.markdown("#### Tailored Resume (LaTeX)")
        st.caption("Paste into [Overleaf](https://overleaf.com) to compile your PDF.")
        st.code(tr["latex"], language="latex")

        st.download_button(
            label="Download .tex file",
            data=tr["latex"].encode("utf-8"),
            file_name="tailored_resume.tex",
            mime="text/plain",
        )

        # Career Coach Insights
        if tr.get("insights"):
            st.markdown("#### Career Coach Insights")
            st.info(tr["insights"])
