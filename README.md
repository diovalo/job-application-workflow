# Job Hunter — Automated Job Search & Resume Tailoring

An end-to-end job hunting workflow built with Python and Streamlit. Scrape live job listings from multiple job boards, automatically classify the role, and generate a tailored LaTeX resume — all from a single dashboard.

---

## What It Does

| Step | What happens |
|------|-------------|
| **Scrape** | Pulls live job listings from Indeed, LinkedIn, Glassdoor, and more via JobSpy |
| **Classify** | Detects the role type (SDE, Data Analyst, ML Engineer, Java Full Stack) |
| **Tailor** | Rewrites your resume summary and reorders bullets to match the job description |
| **Review** | Scores both the base and tailored resume so you can see the improvement |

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
        ├── scraper.py            # Job board scraper (JobSpy)
        ├── resume_tailor.py      # Classify → Tailor → Score pipeline
        └── output/               # Scraped CSVs and tailored .tex files
```

---

## Installation

### Prerequisites

- Python 3.10 or higher
- Git

### Step 1 — Clone the repository

```bash
git clone <your-repo-url>
cd jobApplicationWorkflow
```

### Step 2 — Create a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

> If you see an execution policy error, run this first (one time only):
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

This installs: `streamlit`, `pandas`, `python-jobspy`, `numpy`, `anthropic`.

---

## Starting the App

Every time you want to use the dashboard, run these two commands from the project root:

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

Your browser will open automatically at `http://localhost:8501`.

---

## Using the Dashboard

### 1. Configure your search (sidebar)

| Field | Description | Example |
|-------|-------------|---------|
| **Job Title** | Role or keywords to search for | `Software Developer` |
| **Location** | City or country | `Germany` |
| **Country (for Indeed)** | Required for non-US Indeed searches | `germany` |
| **Job Boards** | Pick one or more sources | `indeed`, `linkedin` |
| **Results per site** | How many listings to fetch | `20` |
| **Max listing age** | Only show jobs newer than N hours | `720` (30 days) |

### 2. Run the scraper

Click **Run Scraper**. The scraper contacts the selected job boards and returns matching listings.

- A summary shows total jobs found, boards searched, and unique companies
- Use the inline filters to narrow by site, company name, or job title
- Click any **Job URL** to open the original posting
- Use **Download CSV** to save the full results

### 3. View the scraper log

Expand the **Scraper log** section to see the raw output if something looks wrong.

---

## Using the Resume Tailor (Terminal)

The resume tailor runs from the terminal. It automatically picks up the most recent scraped CSV and tailors your resume for the first job in the list.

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

**Output printed to terminal:**
```
resume_score_base_selected: sde_resume.txt
resume_base_score: 5/10
potential_tailored_resume_score: 7/10

% !TEX encoding = UTF-8
...full LaTeX code...
```

The tailored `.tex` file is also saved automatically to `skills/job_hunter/output/`.

---

## Viewing Your Tailored Resume

The tailor outputs a `.tex` (LaTeX) file. To view it as a PDF:

**Easiest — Overleaf (no install required):**
1. Go to [overleaf.com](https://overleaf.com) and create a free account
2. New Project → Blank Project
3. Delete the default content, paste in your `.tex` file contents
4. Click **Recompile** — PDF appears instantly on the right

**VS Code (local):**
1. Install the **LaTeX Workshop** extension
2. Install **MiKTeX** from [miktex.org](https://miktex.org/download)
3. Open the `.tex` file and press `Ctrl+Alt+B` to build, `Ctrl+Alt+V` to preview

---

## Base Resumes

Your base resumes live in `/resources/`. Each is a LaTeX file using the `europasscv` document class.

| File | Used for |
|------|----------|
| `sde_resume.txt` | Software Developer, Web Developer, Full Stack |
| `data_analyst_resume.txt` | Data Analyst, BI Analyst, Analytics |
| `ml_resume.txt` | ML Engineer, Data Scientist, AI Engineer |
| `fsd_java_resume.txt` | Java Full Stack, Spring Boot, Java Backend |

The tailor automatically selects the right file based on the job title and description. You can override this with `--resume`.

To add a new role, create a new `.tex` file in `/resources/` and add an entry to `ROLE_KEYWORDS` and `RESUME_MAP` in `skills/job_hunter/resume_tailor.py`.

---

## Running the Scraper Directly (No UI)

```bash
python skills/job_hunter/scraper.py \
    --search_term "Data Analyst" \
    --location "Berlin" \
    --sites "indeed,linkedin" \
    --country "germany" \
    --results 25
```

| Argument | Default | Description |
|----------|---------|-------------|
| `--search_term` | required | Job title or keywords |
| `--location` | required | City or country |
| `--sites` | `indeed` | Comma-separated: `indeed`, `linkedin`, `glassdoor`, `zip_recruiter`, `google` |
| `--country` | `germany` | Country for Indeed (`country_indeed` parameter) |
| `--results` | `20` | Max results per site |
| `--hours_old` | `720` | Only fetch listings newer than N hours |
| `--output_dir` | `skills/job_hunter/output` | Where to save the CSV |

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

Your virtual environment is not activated. Run the activate command for your OS first, then retry.

**Dashboard shows scraper error but log is empty**

Check that `skills/job_hunter/scraper.py` exists and that all packages from `requirements.txt` are installed in your active virtual environment.
