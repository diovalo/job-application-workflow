"""
resume_tailor.py
================
Claude Skill: job_hunter  ·  Steps 2-4 — Classify → Tailor → Review

Runs fully offline — no Anthropic API key required.

Workflow
--------
1. Find the most recent scraped CSV (or use --job_csv / --auto).
2. Classify the job role → select correct base resume from /resources/.
3. CRITIC scores the base resume against the JD (keyword overlap, 1-10).
4. GENERATOR rewrites the summary + reorders bullets to match the JD.
5. CRITIC scores the tailored resume (1-10).
6. Print four required outputs + the final LaTeX, save .tex file.

Usage
-----
    python skills/job_hunter/resume_tailor.py --auto
    python skills/job_hunter/resume_tailor.py --job_csv path/to/file.csv --job_index 0
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
RESOURCES_DIR = PROJECT_ROOT / "resources"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "output"

ROLE_KEYWORDS: dict[str, list[str]] = {
    "sde": [
        "software developer", "software engineer", "backend", "fullstack",
        "full-stack", "full stack", "web developer", "web entwickler",
        "application developer", "sde", "react", "next.js", "node",
        "frontend", "frontend developer",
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

RESUME_MAP: dict[str, str] = {
    "sde":          "sde_resume.txt",
    "data_analyst": "data_analyst_resume.txt",
    "ml":           "ml_resume.txt",
    "fsd_java":     "fsd_java_resume.txt",
}

# Tech/role vocabulary used for keyword-overlap scoring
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
}

# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------


def find_latest_csv(output_dir: Path) -> Path:
    csvs = sorted(output_dir.glob("*.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not csvs:
        raise FileNotFoundError(f"No CSV files found in {output_dir}")
    return csvs[0]


def load_job(csv_path: Path, index: int) -> dict:
    df = pd.read_csv(csv_path)
    if index < 0 or index >= len(df):
        raise IndexError(f"--job_index {index} out of range (CSV has {len(df)} rows).")
    return df.iloc[index].to_dict()


def read_resume(filename: str) -> str:
    path = RESOURCES_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Base resume not found: {path}")
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------


def classify_role(title: str, description: str) -> str:
    combined = f"{title} {description}".lower()
    scores = {
        role: sum(1 for kw in kws if kw in combined)
        for role, kws in ROLE_KEYWORDS.items()
    }
    best = max(scores, key=lambda r: scores[r])
    return best if scores[best] > 0 else "sde"


# ---------------------------------------------------------------------------
# Keyword scoring (Critic)
# ---------------------------------------------------------------------------


def extract_jd_keywords(jd_text: str) -> set[str]:
    """Return the subset of TECH_VOCAB that appears in the JD."""
    jd_lower = jd_text.lower()
    return {kw for kw in TECH_VOCAB if kw in jd_lower}


def score_resume_text(resume_text: str, jd_keywords: set[str]) -> int:
    """Score 1-10: how many JD tech keywords appear in the resume text."""
    if not jd_keywords:
        return 5
    resume_lower = resume_text.lower()
    hits = sum(1 for kw in jd_keywords if kw in resume_lower)
    raw = hits / len(jd_keywords)
    # Scale: 0% overlap → 3, 100% overlap → 10
    return max(1, min(10, round(3 + raw * 7)))


# ---------------------------------------------------------------------------
# LaTeX parsing helpers
# ---------------------------------------------------------------------------


def split_latex(latex: str) -> tuple[str, str, str]:
    """Return (preamble, body, postamble) split on \\begin/end{europasscv}."""
    begin_tag = r"\begin{europasscv}"
    end_tag = r"\end{europasscv}"
    i_begin = latex.find(begin_tag)
    i_end = latex.find(end_tag)
    if i_begin == -1 or i_end == -1:
        raise ValueError("Could not locate \\begin{europasscv}…\\end{europasscv}.")
    i_end += len(end_tag)
    return latex[:i_begin], latex[i_begin:i_end], latex[i_end:]


def extract_section(body: str, section_name: str) -> tuple[str, int, int]:
    """Return (content, start_idx, end_idx) for a named \\ecvsection."""
    pattern = rf"\\ecvsection\{{{re.escape(section_name)}\}}(.*?)(?=\\ecvsection|\Z)"
    m = re.search(pattern, body, re.DOTALL)
    if not m:
        return "", -1, -1
    return m.group(1), m.start(), m.end()


def replace_section(body: str, section_name: str, new_content: str) -> str:
    """Replace the content inside a named section."""
    pattern = rf"(\\ecvsection\{{{re.escape(section_name)}\}})(.*?)(?=\\ecvsection|\Z)"
    # Use a lambda so LaTeX backslashes in new_content are never treated as
    # regex escape sequences.
    return re.sub(pattern, lambda m: m.group(1) + new_content, body, flags=re.DOTALL)


# ---------------------------------------------------------------------------
# Tailoring logic (Generator)
# ---------------------------------------------------------------------------

# Ordered list of known frontend/backend/db/tool terms for summary building
_FRONTEND = ["React", "Next.js", "Angular", "Vue", "JavaScript", "TypeScript",
             "HTML", "CSS", "Bootstrap", "Tailwind", "Figma"]
_BACKEND  = ["Node.js", "Express", "Spring MVC", "REST APIs", "GraphQL",
             "Python", "Java", "Microservices", "Authentication", "Web Security"]
_DB_CLOUD = ["PostgreSQL", "MongoDB", "MySQL", "Redis", "AWS", "Docker",
             "CI/CD", "GitHub Actions", "Jenkins"]


def _pick(candidates: list[str], resume_lower: str, jd_lower: str, n: int) -> list[str]:
    """Pick up to n items that appear in both resume and JD (JD-match priority)."""
    in_both = [c for c in candidates if c.lower() in jd_lower and c.lower() in resume_lower]
    in_resume = [c for c in candidates if c.lower() in resume_lower and c not in in_both]
    ordered = in_both + in_resume
    return ordered[:n]


def build_tailored_summary(jd_text: str, base_latex: str, role: str, title: str) -> str:
    """Generate a JD-aligned Professional Summary using resume facts + JD keywords."""
    jd_lower = jd_text.lower()
    base_lower = base_latex.lower()

    fe_skills  = _pick(_FRONTEND, base_lower, jd_lower, 3)
    be_skills  = _pick(_BACKEND,  base_lower, jd_lower, 3)
    db_skills  = _pick(_DB_CLOUD, base_lower, jd_lower, 2)

    fe_str = ", ".join(fe_skills) if fe_skills else "JavaScript, HTML, CSS"
    be_str = ", ".join(be_skills) if be_skills else "REST APIs, backend services"
    db_str = ", ".join(db_skills) if db_skills else "PostgreSQL"

    agile_line = (
        r" Experienced collaborating in \textbf{Agile/Scrum} teams with iterative delivery."
        if any(k in jd_lower for k in ["agile", "scrum", "sprint"]) else ""
    )

    deploy_line = (
        r" Familiar with \textbf{deployment workflows}, CI/CD pipelines, and cloud hosting."
        if any(k in jd_lower for k in ["deployment", "devops", "ci/cd", "docker", "aws"]) else ""
    )

    edu_m = re.search(r"M\.Sc[^\\]+", base_latex)
    edu_line = (
        rf" Currently deepening expertise through an \textbf{{{edu_m.group(0).strip()}}}."
        if edu_m else ""
    )

    return (
        rf"\ecvitem{{}}{{Results-driven \textbf{{Full Stack Web Developer}} with hands-on"
        rf" experience building complete web applications from \textbf{{responsive frontend"
        rf" interfaces}} ({fe_str}) through to \textbf{{scalable backend services}}"
        rf" ({be_str}) and \textbf{{database systems}} ({db_str})."
        rf" Proven ability to deliver across the full \textbf{{web development lifecycle}} —"
        rf" from UI design and API integration to performance optimisation and production"
        rf" deployment.{agile_line}{deploy_line}{edu_line}}}"
    )


def bullet_relevance(bullet: str, jd_keywords: set[str]) -> int:
    b_lower = bullet.lower()
    return sum(1 for kw in jd_keywords if kw in b_lower)


def reorder_bullets_in_body(body: str, jd_keywords: set[str]) -> str:
    """
    For each \\begin{ecvitemize}...\\end{ecvitemize} block, sort \\item lines
    by descending JD-keyword relevance.
    """
    def sort_itemize(m: re.Match) -> str:
        block = m.group(0)
        items = re.findall(r"(\\item\s+.*?)(?=\\item|\\end\{ecvitemize\})", block, re.DOTALL)
        if len(items) <= 1:
            return block
        items_sorted = sorted(items, key=lambda b: bullet_relevance(b, jd_keywords), reverse=True)
        header_m = re.match(r"(.*?\\begin\{ecvitemize\}\s*)", block, re.DOTALL)
        prefix = header_m.group(1) if header_m else r"\begin{ecvitemize}" + "\n"
        return prefix + "".join(items_sorted) + r"\end{ecvitemize}"

    return re.sub(
        r"\\begin\{ecvitemize\}.*?\\end\{ecvitemize\}",
        sort_itemize,
        body,
        flags=re.DOTALL,
    )


def reorder_skills_section(body: str, jd_keywords: set[str]) -> str:
    """Re-sort \\ecvblueitem lines in Technical Skills by JD keyword hits."""
    skills_content, s_start, s_end = extract_section(body, "Technical Skills")
    if s_start == -1:
        return body

    lines = skills_content.strip().splitlines()
    blue_items = [l for l in lines if r"\ecvblueitem" in l]
    other_lines = [l for l in lines if r"\ecvblueitem" not in l]

    blue_items_sorted = sorted(
        blue_items,
        key=lambda l: bullet_relevance(l, jd_keywords),
        reverse=True,
    )
    new_content = "\n  " + "\n  ".join(other_lines + blue_items_sorted) + "\n  "
    return replace_section(body, "Technical Skills", new_content)


def tailor_latex(base_latex: str, jd_text: str, role: str, title: str) -> str:
    """Produce a fully tailored LaTeX document."""
    preamble, body, postamble = split_latex(base_latex)
    jd_keywords = extract_jd_keywords(jd_text)

    # 1. Rewrite Professional Summary
    new_summary = build_tailored_summary(jd_text, base_latex, role, title)
    body = replace_section(body, "Professional Summary", "\n  " + new_summary + "\n\n  ")

    # 2. Reorder bullets by JD relevance
    body = reorder_bullets_in_body(body, jd_keywords)

    # 3. Reorder Technical Skills section
    body = reorder_skills_section(body, jd_keywords)

    return preamble + body + postamble


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------


def run(
    csv_path: Path,
    job_index: int,
    resume_override: str | None = None,
    output_dir: Path | None = None,
) -> None:
    job = load_job(csv_path, job_index)
    title       = str(job.get("title", "Unknown Role"))
    company     = str(job.get("company", "Unknown Company"))
    description = str(job.get("description", ""))

    print("=" * 60)
    print("  Job Hunter - Tailor + Review  (offline mode)")
    print("=" * 60)
    print(f"  Target  : {title}")
    print(f"  Company : {company}")
    print(f"  CSV     : {csv_path.name}")
    print()

    # Classify
    if resume_override:
        base_filename = Path(resume_override).name
        role = next((k for k, v in RESUME_MAP.items() if v == base_filename), "sde")
    else:
        role = classify_role(title, description)
        base_filename = RESUME_MAP[role]

    print(f"  Classified role : {role}")
    print(f"  Base resume     : {base_filename}")
    print()

    base_latex = read_resume(base_filename)
    jd_keywords = extract_jd_keywords(description)

    # Score base
    print("  [1/3] Critic scoring base resume…")
    base_score = score_resume_text(base_latex, jd_keywords)
    print(f"        Score: {base_score}/10")
    print()

    # Tailor
    print("  [2/3] Generator tailoring resume…")
    tailored_latex = tailor_latex(base_latex, description, role, title)
    print(f"        Done — {len(tailored_latex)} chars produced.")
    print()

    # Score tailored
    print("  [3/3] Critic scoring tailored resume…")
    tailored_score = score_resume_text(tailored_latex, jd_keywords)
    print(f"        Score: {tailored_score}/10")
    print()

    # Save
    save_dir = output_dir or DEFAULT_OUTPUT_DIR
    save_dir.mkdir(parents=True, exist_ok=True)
    safe_co   = re.sub(r"[^a-zA-Z0-9]", "_", company).lower().strip("_")
    safe_ti   = re.sub(r"[^a-zA-Z0-9]", "_", title).lower().strip("_")[:50]
    out_path  = save_dir / f"tailored_{safe_ti}_{safe_co}.tex"
    out_path.write_text(tailored_latex, encoding="utf-8")

    # Required output block
    div = "=" * 60
    print(div)
    print(f"resume_score_base_selected: {base_filename}")
    print(f"resume_base_score: {base_score}/10")
    print(f"potential_tailored_resume_score: {tailored_score}/10")
    print(div)
    print()
    print(tailored_latex)
    print()
    print(f"[+] Saved → {out_path.resolve()}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Offline resume tailor + reviewer (Claude Skill: job_hunter)"
    )
    grp = p.add_mutually_exclusive_group()
    grp.add_argument("--auto",    action="store_true",
                     help="Auto-find the most recent CSV in skills/job_hunter/output/")
    grp.add_argument("--job_csv", default=None,
                     help="Path to a specific CSV from scraper.py")
    p.add_argument("--job_index", type=int, default=0,
                   help="0-based row index of the target job (default 0)")
    p.add_argument("--resume",    default=None,
                   help="Override base resume (e.g. resources/fsd_java_resume.txt)")
    p.add_argument("--output_dir", default=None,
                   help="Where to write the tailored .tex file")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)

    if args.job_csv:
        csv_path = Path(args.job_csv)
    else:
        csv_path = find_latest_csv(DEFAULT_OUTPUT_DIR)
        print(f"  Auto-selected CSV: {csv_path.name}")

    run(
        csv_path    = csv_path,
        job_index   = args.job_index,
        resume_override = args.resume,
        output_dir  = Path(args.output_dir) if args.output_dir else None,
    )


if __name__ == "__main__":
    main()
