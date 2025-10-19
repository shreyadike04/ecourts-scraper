"""
FastAPI web UI for the eCourts scraper.
Provides a minimal form where user picks state/district/complex/date and triggers backend scraping.
"""
from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from datetime import datetime, date
import os
from scraper.playwright_scraper import EcourtsPlaywrightScraper

app = FastAPI()
BASE_OUT = os.path.join(os.getcwd(), "outputs")
os.makedirs(BASE_OUT, exist_ok=True)

@app.get("/", response_class=HTMLResponse)
def index():
    # simple HTML form; for production use templates
    return """
    <html><body>
    <h2>eCourts Cause List Downloader (Simple UI)</h2>
    <form method="post" action="/fetch" >
      State: <input name="state" value="" required/><br/>
      District: <input name="district" value="" required/><br/>
      Court Complex: <input name="complex" value="" required/><br/>
      Date (YYYY-MM-DD): <input name="date" value="{today}" required/><br/>
      <input type="submit" value="Fetch Cause List" />
    </form>
    </body></html>
    """.format(today=date.today().isoformat())

@app.post("/fetch")
def fetch(state: str = Form(...), district: str = Form(...), complex: str = Form(...), date: str = Form(...)):
    scraper = EcourtsPlaywrightScraper(headful=False)
    try:
        out = scraper.fetch_cause_list_for_complex(state, district, complex, datetime.fromisoformat(date).date(),
                                                    download_pdfs=True, all_judges=True, out_dir=BASE_OUT)
        return JSONResponse(out)
    finally:
        scraper.close()
