import argparse
import csv
import os
from datetime import datetime
from jobspy import scrape_jobs

def run_scraper(search_term, location, experience_level="", german_required=False, results=20, output_dir=None):
    final_search_term = search_term
    if experience_level:
        final_search_term += f" {experience_level}"
    if german_required:
        final_search_term += " German"

    print(f"[*] Starting job scrape with query: '{final_search_term}' in '{location}'")
    print(f"[*] Target Sites: LinkedIn, Indeed")

    jobs = scrape_jobs(
        site_name=["indeed", "linkedin"],
        search_term=final_search_term,
        location=location,
        results_wanted=results,
        hours_old=72,  # Limits search to recent jobs
    )

    if jobs is None or jobs.empty:
        print("[-] No jobs found for the given criteria.")
        return False, "No jobs found for the given criteria."

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_term = search_term.replace(" ", "_").lower()
    filename = f"scraped_{safe_term}_{timestamp}.csv"

    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
        output_file = os.path.join(output_dir, filename)
    else:
        output_file = filename

    jobs.to_csv(output_file, quoting=csv.QUOTE_NONNUMERIC, escapechar="\\", index=False)

    print(f"[+] Successfully scraped {len(jobs)} jobs.")
    print(f"[+] Saved to: {os.path.abspath(output_file)}")
    return True, output_file

def main():
    parser = argparse.ArgumentParser(description="Job scraper using JobSpy framework (Execution Layer)")
    parser.add_argument("--search_term", type=str, required=True, help="Job title or search keyword")
    parser.add_argument("--location", type=str, required=True, help="Location to search in")
    parser.add_argument("--experience_level", type=str, default="", help="Optional experience level (e.g., 'Junior', 'Senior')")
    parser.add_argument("--german_required", action="store_true", help="Flag to include German language in the search")
    parser.add_argument("--results", type=int, default=20, help="Number of results wanted per site")
    
    args = parser.parse_args()
    
    try:
        run_scraper(
            search_term=args.search_term,
            location=args.location,
            experience_level=args.experience_level,
            german_required=args.german_required,
            results=args.results
        )
    except Exception as e:
        print(f"[-] An error occurred during scraping: {e}")

if __name__ == "__main__":
    main()
