# Job Hunter — Automated Job Search & Resume Tailoring

An end-to-end job hunting workflow built with Python and Streamlit. Scrape live job listings across multiple boards and locations, automatically tag seniority, score every listing against your base resumes, and generate a tailored LaTeX resume with a Career Coach report — all from one dashboard.

---

## What It Does

| Step | What happens |
|------|-------------|
| **Scrape** | Pulls live listings from Indeed, LinkedIn, Glassdoor, ZipRecruiter, and Google Jobs via JobSpy. Each `site × location` combination runs independently — one failure never kills the rest. |
| **Tag & Score** | Detects seniority (Internship, Werkstudent, Junior, Mid-level, Senior) in EN / DE / FR / NL, classifies the role (SDE, Data Analyst, ML, Java FSD), and estimates a 1-10 base/potential resume score for every job. |
| **Filter** | Narrow results by site, company, title, location, experience level, or minimum base score — all interactively. |
| **Tailor** | Pick a job from the table, click **Tailor**, and get a rewritten LaTeX resume that leads with the keywords the JD cares about. |
| **Coach** | A Career Coach Insights report explains *what changed* between the base and tailored resume, and what the score delta means. |

---

## Project Structure

```
jobApplicationWorkflow/
├── dashboard.py                  # Streamlit UI — run this to start
├── requirements.txt
├── resources/                    # Your base LaTeX resumes
│   ├── sde_resume.txt
│   ├── data_analyst_resume.txt
│   ├── ml_resume.txt
│   └── fsd_java_resume.txt
└── skills/
    └── job_hunter/
        ├── scraper.py            # Multi-site / multi-location JobSpy wrapper
        ├── resume_tailor.py      # Classify -> Tailor -> Score -> Insights pipeline
        └── output/               # Scraped CSVs and tailored .tex files
```

---

## Installation

### Prerequisites

- Python 3.10 or higher
- Git

### Step 1 — Clone the repository

```bash
git clone https://github.com/diovalo/job-application-workflow.git
cd job-application-workflow
```

### Step 2 — Create a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

> If you see an execution policy error, run this once:
> ```powershell
> Set-ExecutionPolicy Unrestricted -Scope CurrentUser
> ```

**Windows (Command Prompt):**
```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

This installs `streamlit`, `pandas`, `python-jobspy`, and `numpy`. The tailor runs entirely offline — no API key needed.

---

## Starting the App

From the project root:

**Windows (PowerShell):**
```powershell
.\.venv\Scripts\Activate.ps1
streamlit run dashboard.py
```

**Windows (Command Prompt):**
```cmd
.venv\Scripts\activate.bat
streamlit run dashboard.py
```

**macOS / Linux:**
```bash
source .venv/bin/activate
streamlit run dashboard.py
```

The browser opens automatically at `http://localhost:8501`.

---

## Using the Dashboard

### 1. Configure your search (sidebar)

| Field | Description | Example |
|-------|-------------|---------|
| **Job Title** | Role or keywords to search for | `Software Developer` |
| **Locations (comma-separated)** | One or more cities/countries | `Berlin, Munich, Hamburg` |
| **Country (for Indeed)** | Required for non-US Indeed searches | `germany` |
| **Job Boards** | Pick one or more sources | `indeed`, `linkedin` |
| **Results per site** | Listings to fetch from each `site × location` combination | `20` |
| **Max listing age** | Dropdown — `15 minutes` to `30 days` | `30 days` |

Click **Search Jobs**.

### 2. Read the results table

Every scraped row is enriched with:

| Column | Meaning |
|--------|---------|
| **Est. Base** | 1-10 estimate of how well your *current* resume already matches this JD |
| **Est. Potential** | 1-10 estimate of how well it *could* match after tailoring |
| **Experience Tag** | Detected seniority (Internship · Werkstudent · Junior/Fresher · Mid-level · Senior) |

The header strip shows total jobs, boards searched, and unique companies.

### 3. Filter

Six filters sit above the table:

- **Site** — multiselect of boards present in the results
- **Search company** — substring match
- **Search title** — substring match
- **Min Base Score** — slider, hide anything below the threshold
- **Experience Level** — multiselect of seniority tags
- **Filter by Location** — multiselect of every unique location string in the dataset

Filters compose, and the caption updates live: *Showing **42** of 117 jobs*.

### 4. Tailor a resume from the dashboard

Below the table:

1. The **Select a job to tailor for** dropdown lists every row that survived the filters.
2. Pick one — three metric cards show its experience level, est. base score, and est. potential.
3. Click **Tailor Resume for Selected Job**.

The dashboard runs the tailor as a subprocess, then renders:

- The base resume that was auto-selected (e.g. `sde_resume.txt`)
- Actual base score and actual tailored score with the delta
- The full tailored LaTeX (copy or download as `.tex`)
- A **Career Coach Insights** panel explaining what changed and why

### 5. Logs

Both the scraper and tailor expose a collapsible **log** block underneath their output. Open it whenever something looks wrong.

---

## Running the Resume Tailor from the Terminal

The tailor also works standalone. By default it picks up the most recent scraped CSV.

```bash
# Auto mode — finds the latest CSV automatically
python skills/job_hunter/resume_tailor.py --auto

# Target a specific CSV and row
python skills/job_hunter/resume_tailor.py \
    --job_csv skills/job_hunter/output/jobs_software_developer_indeed_20260426.csv \
    --job_index 0

# Force a specific base resume
python skills/job_hunter/resume_tailor.py --auto --resume resources/fsd_java_resume.txt
```

The output is structured for parsing — the dashboard reads it directly:

```
RESULT_BASE_FILE: sde_resume.txt
RESULT_BASE_SCORE: 6
RESULT_TAILORED_SCORE: 8
LATEX_START
% !TEX encoding = UTF-8
...full LaTeX...
LATEX_END
INSIGHTS_START
- Summary rewritten to lead with JD-matching keywords: react, typescript
- Reordered skills: Frontend bullet promoted to top
- Score raised from 6/10 to 8/10
INSIGHTS_END
```

The `.tex` file is also saved to `skills/job_hunter/output/`.

---

## Viewing Your Tailored Resume

The tailor outputs a `.tex` (LaTeX) file. To compile it to a PDF:

**Easiest — Overleaf (no install required):**
1. Go to [overleaf.com](https://overleaf.com) and create a free account
2. New Project → Blank Project
3. Delete the default content, paste in your `.tex` contents
4. Click **Recompile**

**VS Code (local):**
1. Install the **LaTeX Workshop** extension
2. Install **MiKTeX** from [miktex.org](https://miktex.org/download)
3. Open the `.tex` file → `Ctrl+Alt+B` to build, `Ctrl+Alt+V` to preview

---

## Base Resumes

Your base resumes live in `/resources/`. Each is a LaTeX file using the `europasscv` document class.

| File | Used for |
|------|----------|
| `sde_resume.txt` | Software Developer, Web Developer, Full Stack |
| `data_analyst_resume.txt` | Data Analyst, BI Analyst, Analytics |
| `ml_resume.txt` | ML Engineer, Data Scientist, AI Engineer |
| `fsd_java_resume.txt` | Java Full Stack, Spring Boot, Java Backend |

The tailor automatically picks the right file based on the job title and description. Override with `--resume`.

To add a new role: drop a new `.tex` file into `/resources/` and add an entry to `ROLE_KEYWORDS` and `RESUME_MAP` in `skills/job_hunter/resume_tailor.py`.

---

## Running the Scraper Directly (No UI)

```bash
python skills/job_hunter/scraper.py \
    --search_term "Data Analyst" \
    --location "Berlin, Munich, Hamburg" \
    --sites "indeed,linkedin" \
    --country "germany" \
    --results 25 \
    --hours_old 168
```

| Argument | Default | Description |
|----------|---------|-------------|
| `--search_term` | required | Job title or keywords |
| `--location` | required | One or more locations, comma-separated (`Berlin, Munich`) |
| `--sites` | `indeed` | Comma-separated: `indeed`, `linkedin`, `glassdoor`, `zip_recruiter`, `google` |
| `--country` | `germany` | Country for Indeed (`country_indeed` parameter) |
| `--results` | `20` | Max results per site × location |
| `--hours_old` | `720` | Only fetch listings newer than N hours. Floats allowed (`0.25` = 15 minutes). |
| `--output_dir` | `skills/job_hunter/output` | Where to save the CSV |

Each `site × location` is scraped independently — if Indeed/Berlin fails, LinkedIn/Munich still runs.

---

## Troubleshooting

**`UnicodeEncodeError` in the terminal**

Set the encoding before running:
```bash
PYTHONIOENCODING=utf-8 python skills/job_hunter/resume_tailor.py --auto
```

**Scraper returns 0 results on Indeed Germany**

Make sure `--country germany` is set. Indeed requires this for non-US searches.

**`streamlit: command not found`**

Your virtual environment is not activated. Run the activate command for your OS first.

**Dashboard shows "scraper returned no results"**

Open the **Scraper log** expander below the error — it shows per-site / per-location status. Common causes: rate-limiting on a single board, a typo in `--country`, or `Max listing age` set too tight.

**Filters cleared themselves after re-running the search**

Streamlit re-initializes multiselect defaults whenever the underlying dataset changes. Re-apply filters after a new search.
