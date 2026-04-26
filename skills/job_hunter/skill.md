---
name: job-hunter
version: "2.0"
description: >
  End-to-end job hunting workflow: scrape listings, classify the role,
  tailor the user's LaTeX resume via a Generator-Critic LLM loop, and
  score both the base and the tailored result.
purpose: >
  From raw job board data to a keyword-optimised, ready-to-submit CV —
  fully automated with Anthropic API quality control.
allowed_tools:
  - run_command
  - view_file
  - write_to_file
  - replace_file_content
  - list_dir
  - search_web
entry_points:
  scrape: skills/job_hunter/scraper.py
  tailor: skills/job_hunter/resume_tailor.py
  ui:     dashboard.py
---

# Job Hunter Skill — 4-Step Workflow

---

## Step 1 — Scrape

Collect fresh job postings from one or more job boards via **JobSpy**.

**Script:** `skills/job_hunter/scraper.py`

```bash
python skills/job_hunter/scraper.py \
  --search_term "Software Developer" \
  --location "Germany" \
  --sites "indeed,linkedin" \
  --country "germany" \
  --results 25
```

| Flag | Default | Purpose |
|------|---------|---------|
| `--search_term` | *(required)* | Job title / keywords |
| `--location` | *(required)* | City, state, or country |
| `--sites` | `indeed` | Comma-separated: `indeed`, `linkedin`, `glassdoor`, `zip_recruiter`, `google` |
| `--country` | `germany` | Country for Indeed (`country_indeed` parameter) |
| `--results` | `20` | Max results per site |
| `--hours_old` | `720` | Only postings newer than N hours (720 = 30 days) |
| `--output_dir` | `skills/job_hunter/output` | Where to write the CSV |

**Output:** A timestamped CSV in `skills/job_hunter/output/`.

---

## Step 2 — Classify

Automatically classify the target job into **one** of four role tracks based on
title and description keywords.

| Role Key | Triggered By |
|----------|-------------|
| `sde` | Software Developer, Engineer, Web Developer, Full-Stack, Backend |
| `data_analyst` | Data Analyst, BI Analyst, Analytics, Reporting, Visualization |
| `ml` | Machine Learning, Deep Learning, Data Scientist, NLP, AI Engineer |
| `fsd_java` | Java Full Stack, Spring Boot, Java Developer, J2EE, Java Backend |

**Base resume files** (in `/resources/`):

| Role Key | File |
|----------|------|
| `sde` | `sde_resume.txt` |
| `data_analyst` | `data_analyst_resume.txt` |
| `ml` | `ml_resume.txt` |
| `fsd_java` | `fsd_java_resume.txt` |

Classification is performed by `resume_tailor.py` automatically.
If the role is ambiguous, pass `--resume` explicitly to override.

---

## Step 3 — Tailor (Generator Subagent)

A **Generator** LLM call rewrites the base resume to maximise keyword
match with the target JD.

**Rules (strictly enforced):**

1. Rewrite the *Professional Summary* section to mirror the JD's language and
   most-valued skills.
2. Re-prioritise and rephrase *experience bullet points* so the most relevant
   achievements appear first and echo JD terminology.
3. **NEVER fabricate** experience, certifications, tools, or metrics.
   Rephrase and re-prioritise existing content only.
4. Keep the LaTeX structure (`europasscv` class, all macros) intact.
5. Only modify content **inside** `\begin{europasscv}…\end{europasscv}`.
   Do NOT alter preamble, packages, or geometry declarations.
6. Output a **complete, compilable** `.tex` file — no placeholders, no comments
   asking the user to fill anything in.

---

## Step 4 — Review (Critic Subagent)

A **Critic** LLM call independently scores both resumes against the JD.

**Scoring rubric (each criterion out of 2 points, total out of 10):**

| Criterion | Description |
|-----------|-------------|
| Keyword Match | Does the resume mirror the JD's required skills and tools? |
| Summary Relevance | Does the Professional Summary address the role directly? |
| Experience Fit | Do bullet points demonstrate relevant achievements? |
| Clarity & Conciseness | Is the content scannable and free of filler? |
| Honesty | No fabrications, inflations, or unsupported claims? |

**Terminal output format (exact):**

```
resume_score_base_selected: <filename>
resume_base_score: <N>/10
potential_tailored_resume_score: <N>/10

<full tailored LaTeX code>
```

---

## Invocation

```bash
python skills/job_hunter/resume_tailor.py \
  --job_csv skills/job_hunter/output/<csv_file>.csv \
  --job_index 0
```

Or let the tailor auto-find the most recent CSV:

```bash
python skills/job_hunter/resume_tailor.py --auto
```

---

## Directory Layout

```
jobApplicationWorkflow/
├── resources/
│   ├── sde_resume.txt
│   ├── data_analyst_resume.txt
│   ├── ml_resume.txt
│   └── fsd_java_resume.txt
├── skills/
│   └── job_hunter/
│       ├── skill.md              ← this file
│       ├── scraper.py            ← Step 1: scrape
│       ├── resume_tailor.py      ← Steps 2-4: classify, tailor, review
│       └── output/               ← CSVs and tailored .tex files
├── dashboard.py                  ← Streamlit UI
└── requirements.txt
```
