"""
resume_tailor.py
================
Claude Skill: job_hunter  ·  Steps 2-4 -- Classify -> Tailor -> Review

Runs fully offline -- no Anthropic API key required.

Workflow
--------
1. Find the most recent scraped CSV (or use --job_csv / --auto).
2. Classify the job role -> select correct base resume from /resources/.
3. CRITIC scores the base resume against the JD (keyword overlap, 1-10).
4. GENERATOR rewrites the summary + reorders bullets to match the JD.
5. CRITIC scores the tailored resume (1-10).
6. Career Coach generates an INSIGHTS report explaining every change.
7. Print structured output, save .tex file.

Structured output (parsed by dashboard.py)
-------------------------------------------
    RESULT_BASE_FILE: sde_resume.txt
    RESULT_BASE_SCORE: 5
    RESULT_TAILORED_SCORE: 7
    LATEX_START
    ...full latex...
    LATEX_END
    INSIGHTS_START
    - bullet 1
    - bullet 2
    INSIGHTS_END

Usage
-----
    python skills/job_hunter/resume_tailor.py --auto
    python skills/job_hunter/resume_tailor.py --job_csv path/to/file.csv --job_index 2
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PROJECT_ROOT      = Path(__file__).resolve().parent.parent.parent
RESOURCES_DIR     = PROJECT_ROOT / "resources"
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
    jd_lower = jd_text.lower()
    return {kw for kw in TECH_VOCAB if kw in jd_lower}


def score_resume_text(resume_text: str, jd_keywords: set[str]) -> int:
    if not jd_keywords:
        return 5
    hits = sum(1 for kw in jd_keywords if kw in resume_text.lower())
    raw  = hits / len(jd_keywords)
    return max(1, min(10, round(3 + raw * 7)))


# ---------------------------------------------------------------------------
# LaTeX parsing helpers
# ---------------------------------------------------------------------------


def split_latex(latex: str) -> tuple[str, str, str]:
    begin_tag = r"\begin{europasscv}"
    end_tag   = r"\end{europasscv}"
    i_begin   = latex.find(begin_tag)
    i_end     = latex.find(end_tag)
    if i_begin == -1 or i_end == -1:
        raise ValueError("Could not locate \\begin{europasscv}...\\end{europasscv}.")
    i_end += len(end_tag)
    return latex[:i_begin], latex[i_begin:i_end], latex[i_end:]


def extract_section(body: str, section_name: str) -> tuple[str, int, int]:
    pattern = rf"\\ecvsection\{{{re.escape(section_name)}\}}(.*?)(?=\\ecvsection|\Z)"
    m = re.search(pattern, body, re.DOTALL)
    if not m:
        return "", -1, -1
    return m.group(1), m.start(), m.end()


def replace_section(body: str, section_name: str, new_content: str) -> str:
    pattern = rf"(\\ecvsection\{{{re.escape(section_name)}\}})(.*?)(?=\\ecvsection|\Z)"
    return re.sub(pattern, lambda m: m.group(1) + new_content, body, flags=re.DOTALL)


# ---------------------------------------------------------------------------
# Tailoring logic (Generator)
# ---------------------------------------------------------------------------

_FRONTEND = ["React", "Next.js", "Angular", "Vue", "JavaScript", "TypeScript",
             "HTML", "CSS", "Bootstrap", "Tailwind", "Figma"]
_BACKEND  = ["Node.js", "Express", "Spring MVC", "REST APIs", "GraphQL",
             "Python", "Java", "Microservices", "Authentication", "Web Security"]
_DB_CLOUD = ["PostgreSQL", "MongoDB", "MySQL", "Redis", "AWS", "Docker",
             "CI/CD", "GitHub Actions", "Jenkins"]


def _pick(candidates: list[str], resume_lower: str, jd_lower: str, n: int) -> list[str]:
    in_both   = [c for c in candidates if c.lower() in jd_lower and c.lower() in resume_lower]
    in_resume = [c for c in candidates if c.lower() in resume_lower and c not in in_both]
    return (in_both + in_resume)[:n]


def build_tailored_summary(jd_text: str, base_latex: str, role: str, title: str) -> str:
    jd_lower   = jd_text.lower()
    base_lower = base_latex.lower()

    fe_skills = _pick(_FRONTEND, base_lower, jd_lower, 3)
    be_skills = _pick(_BACKEND,  base_lower, jd_lower, 3)
    db_skills = _pick(_DB_CLOUD, base_lower, jd_lower, 2)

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
        rf" Proven ability to deliver across the full \textbf{{web development lifecycle}} --"
        rf" from UI design and API integration to performance optimisation and production"
        rf" deployment.{agile_line}{deploy_line}{edu_line}}}"
    )


def bullet_relevance(bullet: str, jd_keywords: set[str]) -> int:
    b_lower = bullet.lower()
    return sum(1 for kw in jd_keywords if kw in b_lower)


def reorder_bullets_in_body(body: str, jd_keywords: set[str]) -> str:
    def sort_itemize(m: re.Match) -> str:
        block = m.group(0)
        items = re.findall(
            r"(\\item\s+.*?)(?=\\item|\\end\{ecvitemize\})", block, re.DOTALL
        )
        if len(items) <= 1:
            return block
        items_sorted = sorted(
            items, key=lambda b: bullet_relevance(b, jd_keywords), reverse=True
        )
        header_m = re.match(r"(.*?\\begin\{ecvitemize\}\s*)", block, re.DOTALL)
        prefix   = header_m.group(1) if header_m else r"\begin{ecvitemize}" + "\n"
        return prefix + "".join(items_sorted) + r"\end{ecvitemize}"

    return re.sub(
        r"\\begin\{ecvitemize\}.*?\\end\{ecvitemize\}",
        sort_itemize,
        body,
        flags=re.DOTALL,
    )


def reorder_skills_section(body: str, jd_keywords: set[str]) -> str:
    skills_content, s_start, _ = extract_section(body, "Technical Skills")
    if s_start == -1:
        return body
    lines      = skills_content.strip().splitlines()
    blue_items = [l for l in lines if r"\ecvblueitem" in l]
    other      = [l for l in lines if r"\ecvblueitem" not in l]
    blue_sorted = sorted(
        blue_items, key=lambda l: bullet_relevance(l, jd_keywords), reverse=True
    )
    new_content = "\n  " + "\n  ".join(other + blue_sorted) + "\n  "
    return replace_section(body, "Technical Skills", new_content)


def tailor_latex(base_latex: str, jd_text: str, role: str, title: str) -> str:
    preamble, body, postamble = split_latex(base_latex)
    jd_keywords = extract_jd_keywords(jd_text)

    new_summary = build_tailored_summary(jd_text, base_latex, role, title)
    body = replace_section(body, "Professional Summary", "\n  " + new_summary + "\n\n  ")
    body = reorder_bullets_in_body(body, jd_keywords)
    body = reorder_skills_section(body, jd_keywords)

    return preamble + body + postamble


# ---------------------------------------------------------------------------
# Career Coach -- Insights generator
# ---------------------------------------------------------------------------


def _strip_latex(text: str) -> str:
    """Remove LaTeX commands, leaving plain text for comparison."""
    text = re.sub(r"\\[a-zA-Z]+\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\[a-zA-Z]+",            "",      text)
    return text.strip()


def generate_insights(
    base_latex: str,
    tailored_latex: str,
    jd_keywords: set[str],
    base_score: int,
    tailored_score: int,
) -> str:
    """
    Career Coach: compare base vs tailored resume and explain every change
    made, why it was made, and how it improves the match score.
    """
    bullets: list[str] = []

    # 1. Summary change
    base_summary_raw,     *_ = extract_section(base_latex,     "Professional Summary")
    tailored_summary_raw, *_ = extract_section(tailored_latex, "Professional Summary")

    base_sum_plain     = _strip_latex(base_summary_raw).lower()
    tailored_sum_plain = _strip_latex(tailored_summary_raw).lower()

    if base_sum_plain != tailored_sum_plain:
        gained_kws = sorted(
            kw for kw in jd_keywords
            if kw in tailored_sum_plain and kw not in base_sum_plain
        )
        lost_kws = sorted(
            kw for kw in jd_keywords
            if kw in base_sum_plain and kw not in tailored_sum_plain
        )
        if gained_kws:
            bullets.append(
                f"**Summary rewritten** to lead with JD-matching keywords: "
                f"`{', '.join(gained_kws[:5])}`. "
                "Recruiters and ATS scanners weight the summary heavily — "
                "placing these terms here maximises first-pass visibility."
            )
        if lost_kws:
            bullets.append(
                f"**Removed from summary**: `{', '.join(lost_kws[:3])}` — "
                "these terms were present in the base but are not required "
                "by this JD, so they were deprioritised to tighten focus."
            )
        if not gained_kws and not lost_kws:
            bullets.append(
                "**Summary reframed** to match the role's language and "
                "seniority level more directly."
            )

    # 2. Bullet reordering
    base_items     = re.findall(
        r"\\item\s+(.*?)(?=\\item|\\end\{ecvitemize\})", base_latex,     re.DOTALL
    )
    tailored_items = re.findall(
        r"\\item\s+(.*?)(?=\\item|\\end\{ecvitemize\})", tailored_latex, re.DOTALL
    )

    base_first3     = [_strip_latex(b)[:80] for b in base_items[:3]]
    tailored_first3 = [_strip_latex(b)[:80] for b in tailored_items[:3]]

    promoted = [t for t in tailored_first3 if t not in base_first3]
    for item in promoted[:2]:
        kws = [kw for kw in jd_keywords if kw in item.lower()]
        if kws:
            bullets.append(
                f"**Promoted bullet** \"{item[:60]}...\" to the top — "
                f"it contains JD keywords `{', '.join(kws[:3])}`, "
                "making your most relevant achievement the first thing a recruiter reads."
            )

    # 3. Skills section reordering
    base_skill_rows     = re.findall(r"\\ecvblueitem\{([^}]+)\}", base_latex)
    tailored_skill_rows = re.findall(r"\\ecvblueitem\{([^}]+)\}", tailored_latex)

    if base_skill_rows and tailored_skill_rows:
        if base_skill_rows[0] != tailored_skill_rows[0]:
            bullets.append(
                f"**Technical Skills reordered**: `{tailored_skill_rows[0]}` "
                f"now leads (was `{base_skill_rows[0]}`). "
                "ATS and human reviewers read left-to-right, top-to-bottom — "
                "your strongest match for this role now appears first."
            )

    # 4. New keywords added anywhere in the tailored document
    all_gained = sorted(
        kw for kw in jd_keywords
        if kw in tailored_latex.lower() and kw not in base_latex.lower()
    )
    if all_gained:
        bullets.append(
            f"**New JD keywords introduced** across the tailored resume: "
            f"`{', '.join(all_gained[:6])}`. "
            "Each adds to the ATS keyword density for this specific posting."
        )

    # 5. Score delta commentary
    delta = tailored_score - base_score
    if delta > 0:
        bullets.append(
            f"**Score improved {base_score}/10 -> {tailored_score}/10 (+{delta} pts)** "
            "by increasing JD keyword density in the summary and top-visible "
            "experience bullets — the sections ATS systems weight most."
        )
    elif delta == 0:
        bullets.append(
            f"**Score held at {base_score}/10** — the base resume already has "
            "strong keyword overlap. The tailoring focused on framing and "
            "prioritisation rather than raw keyword addition."
        )
    else:
        bullets.append(
            f"**Note**: Score moved from {base_score}/10 to {tailored_score}/10. "
            "The rewrite trades some existing keywords for better role framing — "
            "a human reviewer will find the tailored version more compelling."
        )

    if not bullets:
        bullets.append(
            "The base resume is already well-aligned with this JD. "
            "Minor structural adjustments were made for better flow."
        )

    return "\n".join(f"- {b}" for b in bullets)


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------


def run(
    csv_path: Path,
    job_index: int,
    resume_override: str | None = None,
    output_dir: Path | None = None,
) -> None:
    job         = load_job(csv_path, job_index)
    title       = str(job.get("title",       "Unknown Role"))
    company     = str(job.get("company",     "Unknown Company"))
    description = str(job.get("description", ""))

    print("=" * 60)
    print("  Job Hunter - Tailor + Review  (offline mode)")
    print("=" * 60)
    print(f"  Target  : {title}")
    print(f"  Company : {company}")
    print(f"  CSV     : {csv_path.name}")
    print(f"  Row     : {job_index}")
    print()

    if resume_override:
        base_filename = Path(resume_override).name
        role = next((k for k, v in RESUME_MAP.items() if v == base_filename), "sde")
    else:
        role = classify_role(title, description)
        base_filename = RESUME_MAP[role]

    print(f"  Classified role : {role}")
    print(f"  Base resume     : {base_filename}")
    print()

    base_latex  = read_resume(base_filename)
    jd_keywords = extract_jd_keywords(description)

    print("  [1/3] Critic scoring base resume...")
    base_score = score_resume_text(base_latex, jd_keywords)
    print(f"        Score: {base_score}/10")
    print()

    print("  [2/3] Generator tailoring resume...")
    tailored_latex = tailor_latex(base_latex, description, role, title)
    print(f"        Done -- {len(tailored_latex)} chars produced.")
    print()

    print("  [3/3] Critic scoring tailored resume + generating insights...")
    tailored_score = score_resume_text(tailored_latex, jd_keywords)
    insights_text  = generate_insights(
        base_latex, tailored_latex, jd_keywords, base_score, tailored_score
    )
    print(f"        Score: {tailored_score}/10")
    print()

    # Save .tex file
    save_dir = output_dir or DEFAULT_OUTPUT_DIR
    save_dir.mkdir(parents=True, exist_ok=True)
    safe_co  = re.sub(r"[^a-zA-Z0-9]", "_", company).lower().strip("_")
    safe_ti  = re.sub(r"[^a-zA-Z0-9]", "_", title).lower().strip("_")[:50]
    out_path = save_dir / f"tailored_{safe_ti}_{safe_co}.tex"
    out_path.write_text(tailored_latex, encoding="utf-8")

    # Human-readable summary
    print("=" * 60)
    print(f"resume_score_base_selected: {base_filename}")
    print(f"resume_base_score: {base_score}/10")
    print(f"potential_tailored_resume_score: {tailored_score}/10")
    print("=" * 60)
    print()

    # Machine-readable block for dashboard.py
    print(f"RESULT_BASE_FILE: {base_filename}")
    print(f"RESULT_BASE_SCORE: {base_score}")
    print(f"RESULT_TAILORED_SCORE: {tailored_score}")
    print("LATEX_START")
    print(tailored_latex)
    print("LATEX_END")
    print("INSIGHTS_START")
    print(insights_text)
    print("INSIGHTS_END")
    print()
    print(f"[+] Saved -> {out_path.resolve()}")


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
    p.add_argument("--job_index",  type=int, default=0,
                   help="0-based row index of the target job (default 0)")
    p.add_argument("--resume",     default=None,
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
        csv_path        = csv_path,
        job_index       = args.job_index,
        resume_override = args.resume,
        output_dir      = Path(args.output_dir) if args.output_dir else None,
    )


if __name__ == "__main__":
    main()
