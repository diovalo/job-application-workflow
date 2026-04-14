# Job Curator Directive (Orchestration Layer)

This is the master directive for the AI Orchestrator to facilitate the job curation workflow. Please execute the following steps precisely in order:

Step 1: Orchestration. Run the jobspy_scraper.py execution script to pull job listings and read the resulting CSV.

Step 2: Classification. Evaluate each scraped job description and strictly classify it as one of four roles: Software Developer, Data Analyst, Machine Learning (ML), or Java Full Stack. If it does not fit these categories, discard it.

Step 3: Selection. Based on the classification, retrieve the corresponding base .tex resume from the resources folder.

Step 4: Tailoring & Constraints. Compare the job description to the selected resume. Tailor the summary and experience bullet points to match the job requirements. CRITICAL: Do not fabricate experience. You must output the final result as raw, valid LaTeX code in a single copyable block. Do not alter the overarching document structure or packages.
