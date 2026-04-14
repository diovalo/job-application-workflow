# Job Curator Orchestrator

This project is a Job Curation Dashboard built using Streamlit that orchestrates job scraping and AI tailoring according to the Directive, Orchestration, Execution (DOE) framework.

## Setup Instructions

Please follow the steps below to set up and launch the dashboard locally on your machine.

### 1. Create a Virtual Environment (Recommended)

To keep your dependencies isolated, it is highly recommended to use a virtual environment. The environment directory `.venv` already seems to exist in the root folder, but if needed, you can activate it as follows:

**Windows (PowerShell):**
```powershell
.\.venv\Scripts\Activate.ps1
```

*(Note: If you encounter an Execution Policy error on Windows, you may need to run `Set-ExecutionPolicy Unrestricted -Scope CurrentUser` as administrator).*

### 2. Install Dependencies

Install the necessary Python packages using the provided `requirements.txt` file (make sure your virtual environment is activated before running this!):

```shell
pip install -r requirements.txt
```

### 3. Run the Streamlit Application

You must run the dashboard from the **root directory** of this project (the folder you cloned into) so that file paths in the scripts resolve correctly.

```shell
streamlit run executions/streamlit_app.py
```

### 4. Use the Dashboard

Once started, Streamlit will typically open a new tab in your default web browser automatically (usually via `http://localhost:8501`).
- From the sidebar, configure your job search and click **Execute Scraper**.
- Wait for the results to populate and select a desired job listing.
- Click **Generate Tailored Resume** to test out the customized formatting.
