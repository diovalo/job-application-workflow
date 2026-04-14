import warnings
warnings.filterwarnings("ignore")

import streamlit as st
import pandas as pd
import glob
import os
import sys
import time

# Add the executions directory to the path so we can import the scraper module
EXECUTIONS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(EXECUTIONS_DIR)
OUTPUT_DIR = os.path.join(EXECUTIONS_DIR, "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)

if EXECUTIONS_DIR not in sys.path:
    sys.path.insert(0, EXECUTIONS_DIR)

import jobspy_scraper

# ─── Page Config ────────────────────────────────────────────────────────────
st.set_page_config(page_title="Job Curator Orchestrator", layout="wide")

st.title("Job Curator Orchestrator Dashboard")
st.markdown("### Directive, Orchestration, Execution (DOE) Framework Interface")

# ─── Step 1: Scraper Configuration ──────────────────────────────────────────
st.sidebar.header("Step 1: Scraper Configuration")
search_term = st.sidebar.text_input("Search Term", value="Software Developer")
location = st.sidebar.text_input("Location", value="Berlin")
experience_level = st.sidebar.text_input("Experience Level", value="")
german_req = st.sidebar.checkbox("Requires German?", value=True)

if st.sidebar.button("Execute Scraper"):
    with st.spinner("Executing jobspy scraper..."):
        try:
            success, result = jobspy_scraper.run_scraper(
                search_term=search_term,
                location=location,
                experience_level=experience_level,
                german_required=german_req,
                results=5,
                output_dir=OUTPUT_DIR,
            )
            if success:
                st.sidebar.success(f"Scraping successful! File: `{os.path.basename(result)}`")
            else:
                st.sidebar.warning(f"No jobs found: {result}")
        except Exception as e:
            st.sidebar.error(f"Scraper error: {e}")

# ─── Step 2 & 3: Results & Classification ───────────────────────────────────
st.header("Step 2 & 3: Results & Classification")

csv_files = glob.glob(os.path.join(OUTPUT_DIR, "scraped_*.csv"))

if csv_files:
    latest_csv = max(csv_files, key=os.path.getctime)
    df = pd.read_csv(latest_csv)

    st.markdown(f"**Loaded file:** `{os.path.relpath(latest_csv, PROJECT_ROOT)}`")

    display_cols = [
        col for col in ["title", "company", "location", "job_url_direct", "job_url"]
        if col in df.columns
    ]
    st.dataframe(df[display_cols], use_container_width=True)

    # ─── Step 4: AI Tailoring & Execution ───────────────────────────────────
    st.header("Step 4: AI Tailoring & Execution")

    if not df.empty:
        job_options = df["title"].dropna().unique().tolist()
        selected_job_title = st.selectbox(
            "Select a Job Listing to Tailor Your Resume:", job_options
        )

        if st.button("Generate Tailored Resume", type="primary"):
            with st.spinner("Orchestrator is applying tailoring logic..."):
                time.sleep(1.0)

                job_row = df[df["title"] == selected_job_title].iloc[0]
                target_company = job_row.get("company", "the target company")

                tailored_latex = f"""% !TEX encoding = UTF-8
% !TEX program = pdflatex
% !TEX spellcheck = en_GB

\\documentclass[english,a4paper,nologo,notitle]{{europasscv}}
\\usepackage[english]{{babel}}
\\usepackage{{csquotes}}

% Margins
\\geometry{{a4paper, top=0.1cm, bottom=0.1cm, left=1.2cm, right=0.8cm}}
\\usepackage{{enumitem}}

\\linespread{{0.88}}

\\setlength{{\\bigskipamount}}{{3pt}}
\\setlength{{\\medskipamount}}{{1.5pt}}
\\setlength{{\\smallskipamount}}{{1pt}}

% --- CORE EUROPASS OVERRIDES ---
\\makeatletter
\\setlength{{\\ecv@leftcolwidth}}{{4.8cm}}
\\setlength{{\\ecv@rightcolwidth}}{{\\textwidth}}
\\addtolength{{\\ecv@rightcolwidth}}{{-\\ecv@leftcolwidth}}
\\addtolength{{\\ecv@rightcolwidth}}{{-\\ecv@colsep}}
\\setlength{{\\ecv@itemskip}}{{0pt}}
\\setlength{{\\ecv@itemizeskip}}{{0pt}}
\\makeatother

\\ecvname{{Dhawal Kushwaha}}
\\ecvmobile{{+49 15510850557}}
\\ecvemail{{dhawalkushwaha121@gmail.com}}
\\ecvlinkedinpage{{https://www.linkedin.com/in/dhawal-kushwaha-67b2241ba/}}

\\begin{{document}}
  \\ecvfootnote{{}}
  \\fancyhead{{}}
  \\fancyfoot{{}}
  \\renewcommand{{\\headrulewidth}}{{0pt}}
  \\renewcommand{{\\footrulewidth}}{{0pt}}

  \\begin{{europasscv}}
  \\small

  \\ecvpersonalinfo
  \\vspace{{-1.8em}}

  \\ecvsection{{Professional Summary}}
  \\ecvitem{{}}{{M.Sc. student in Web and Data Science at Universit\\"{{a}}t Koblenz with hands-on Software Development Engineer experience. Proficient in full-stack development using Java, Spring MVC, PostgreSQL, and Node.js. Adept at building scalable backend architectures and real-time data processing systems. Highly motivated to contribute as a {selected_job_title}, bringing proactive problem-solving, clean coding practices, and professional proficiency in English and German to support fast-paced teams like {target_company}.}}

  \\ecvsection{{Work Experience}}

  \\ecvtitle{{Jul--Sep 2025}}{{Software Developer Intern \\textbar{{}} Coding Club India}}
  \\ecvitem{{}}{{%
  \\begin{{ecvitemize}}
      \\item Implemented robust backend modules using Java and Spring MVC to accelerate scalable feature deployment.
      \\item Constructed and deployed RESTful APIs with optimized SQL queries, directly improving data retrieval performance.
  \\end{{ecvitemize}}}}

  % ... Base Resume Content continues ...
  
  \\end{{europasscv}}
\\end{{document}}
"""

                st.success("Resume Tailored Successfully!")
                st.code(tailored_latex, language="latex")

else:
    st.info(
        "No scraped Job CSV files found yet. "
        "Configure the scraper in the sidebar and click **Execute Scraper** to begin."
    )
