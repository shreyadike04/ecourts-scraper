# eCourts Cause List Scraper (Playwright)

## Features
- Download cause lists (per judge or full page) for a given State / District / Court Complex / Date.
- Search by CNR or Case Type+Number+Year and check whether listed on a given date (today/tomorrow).
- Save outputs as JSON; download PDFs (either direct PDF links or HTML->PDF).
- CLI and simple FastAPI web UI included.

## Setup (Linux / macOS / Windows WSL recommended)
1. Create virtual env:
   python3 -m venv venv
   source venv/bin/activate   # on Windows: venv\\Scripts\\activate

2. Install Python deps:
   pip install -r requirements.txt

3. Install Playwright browsers:
   playwright install

   If `playwright` CLI not found, run:
   python -m playwright install

4. Run CLI examples below.

## CLI usage examples

### Check a case by CNR for today and download any PDFs:
python ecourts_scraper.py case --cnr ABCD123456 --when today --download-pdf

### Check case by type+number+year:
python ecourts_scraper.py case --case-type CR --case-number 123 --case-year 2025 --when today --download-pdf

### Download entire cause list for a complex (all judges, save PDFs):
python ecourts_scraper.py causelist --state "Delhi" --district "New Delhi" --complex "Tis Hazari Court Complex" --date 2025-10-16 --download-pdfs --all-judges

### Use headed mode to debug (visible browser):
python ecourts_scraper.py causelist --state "Delhi" --district "New Delhi" --complex "Tis Hazari Court Complex" --date 2025-10-16 --headful

## Run Web UI
uvicorn web_app.main:app --reload --port 8000

Open http://127.0.0.1:8000 and use the form.

## Output
- JSON and PDFs are saved in `outputs/` by default.
- Each run saves a `*.json` summary with `cause_lists` entries.

## Troubleshooting & notes
- If selectors fail (page structure changed), adjust selectors in `scraper/playwright_scraper.py`, especially:
  - `_open_cause_list_page()` and `_select_dropdown_by_text()` selectors.
  - The button selection logic (search button).
- If site returns CAPTCHA or blocks, try small delays or run headful mode and solve captcha manually for that session, or use the court-specific backup site like `https://newdelhi.dcourts.gov.in/cause-list-%e2%81%84-daily-board/` with a slight adaptation to the scraper.
- Respect the server (do not hammer with many parallel requests). Default concurrency is 4.

## Deliverables suggestion for submission
- GitHub repo: include this code & README, `requirements.txt`, and sample outputs (one JSON + sample PDFs).
- Demo video: record a short screen capture showing `pip install`, `playwright install`, and a run of the CLI downloading cause lists. Upload the video to YouTube/Google Drive and provide the link.

