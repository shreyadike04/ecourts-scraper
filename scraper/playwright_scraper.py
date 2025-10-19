"""
playwright_scraper.py
Core Playwright-based scraper for eCourts.
Uses Playwright to reproduce user actions on the cause_list page (state->district->complex->date)
and to find/download PDFs or print page sections to PDF.
"""
import re
import asyncio
from typing import Optional, Dict, Any, List
from datetime import date
import os
import time
import json
from playwright.sync_api import sync_playwright, TimeoutError as PWTimeoutError
from utils.pdf_utils import safe_filename, save_pdf_bytes_from_response

BASE_URL = "https://services.ecourts.gov.in/ecourtindia_v6/?p=cause_list/"

class EcourtsPlaywrightScraper:
    def __init__(self, headful: bool = False, timeout: int = 30000):
        self._play = sync_playwright().start()
        browser_type = self._play.chromium
        self.browser = browser_type.launch(headless=not headful)
        self.context = self.browser.new_context()
        self.page = self.context.new_page()
        self.page.set_default_timeout(timeout)

    def close(self):
        try:
            self.context.close()
            self.browser.close()
            self._play.stop()
        except Exception:
            pass

    # ---------- Helpers ----------
    def _wait_short(self):
        time.sleep(0.5)

    def _safe_text(self, el):
        try:
            return el.inner_text().strip()
        except Exception:
            return ""

    # ---------- Core functions ----------
    def _open_cause_list_page(self):
        self.page.goto(BASE_URL)
        # wait for main form (the page uses JS to populate dropdowns)
        try:
            self.page.wait_for_selector("select#state", timeout=10000)
        except PWTimeoutError:
            # Try an alternate selector
            pass

    def _select_dropdown_by_text(self, selector: str, visible_text: str):
        """
        Select an <option> whose visible text matches visible_text (exact or partial).
        """
        # Try to select by value if available
        opts = self.page.query_selector_all(f"{selector} option")
        for o in opts:
            text = o.inner_text().strip()
            value = o.get_attribute("value") or ""
            if text == visible_text or visible_text.lower() in text.lower():
                val = value
                self.page.select_option(selector, val)
                return True
        # Fallback: if exact text not found, try partial match
        for o in opts:
            text = o.inner_text().strip()
            value = o.get_attribute("value") or ""
            if visible_text.lower() in text.lower():
                self.page.select_option(selector, value)
                return True
        return False

    def fetch_cause_list_for_complex(self, state: str, district: str, complex_name: str, on_date: date,
                                     download_pdfs: bool = True, all_judges: bool = True,
                                     concurrency: int = 4, out_dir: str = ".") -> Dict[str, Any]:
        """
        Main function: navigate form, pick state/district/complex, set date, fetch result,
        extract judge sections, and download PDFs (or save page->pdf).
        Returns structured JSON.
        """
        result = {
            "query": {"state": state, "district": district, "complex": complex_name, "date": on_date.isoformat()},
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "source": BASE_URL,
            "cause_lists": [],
            "errors": []
        }
        try:
            self._open_cause_list_page()
            # 1) Select state
            ok = self._select_dropdown_by_text("select#state", state)
            self._wait_short()
            if not ok:
                result["errors"].append(f"State '{state}' not found in dropdown.")
                return result

            # 2) Select district
            # The district dropdown is likely populated after selecting state; wait then select
            self.page.wait_for_selector("select#district", timeout=10000)
            ok = self._select_dropdown_by_text("select#district", district)
            self._wait_short()
            if not ok:
                result["errors"].append(f"District '{district}' not found.")
                return result

            # 3) Select court complex
            self.page.wait_for_selector("select#court_complex", timeout=10000)
            ok = self._select_dropdown_by_text("select#court_complex", complex_name)
            self._wait_short()
            if not ok:
                result["errors"].append(f"Court complex '{complex_name}' not found.")
                return result

            # 4) Set date input - try common patterns
            # Try input with id 'cause_list_date' or name 'cause_list_date' or 'date'
            for sel in ["#cause_list_date", "input[name='cause_list_date']", "input#date", "input[type='date']"]:
                try:
                    el = self.page.query_selector(sel)
                    if el:
                        el.fill(on_date.isoformat())
                        break
                except Exception:
                    continue

            # 5) Click 'Search' or similar button
            # Try a few button selectors
            btn_selectors = [
                "button#searchbtn", "button:has-text('Search')", "button:has-text('Get Cause List')",
                "input[type='submit']"
            ]
            clicked = False
            for bs in btn_selectors:
                try:
                    b = self.page.query_selector(bs)
                    if b:
                        b.click()
                        clicked = True
                        break
                except Exception:
                    continue
            if not clicked:
                # fallback: press Enter on date field
                try:
                    input_field = self.page.query_selector("input[type='date']")
                    if input_field:
                        input_field.press("Enter")
                except Exception:
                    pass

            # wait for results to load; the actual container may vary
            self.page.wait_for_load_state("networkidle", timeout=20000)
            self._wait_short()

            # now capture result sections — find judge blocks or PDF links
            # heuristics: look for .cause-list, .judges, .clPdf, a[href*='.pdf']
            # First, collect direct PDF links on page:
            pdf_links = []
            anchors = self.page.query_selector_all("a")
            for a in anchors:
                try:
                    href = a.get_attribute("href") or ""
                    if href.lower().endswith(".pdf") or "/download/" in href.lower():
                        txt = a.inner_text().strip()
                        pdf_links.append({"text": txt, "href": href})
                except Exception:
                    continue

            # If direct PDF links found and download requested
            date_str = on_date.isoformat()
            safe_complex = safe_filename(complex_name)
            complex_dir = os.path.join(out_dir, safe_complex + "_" + date_str)
            os.makedirs(complex_dir, exist_ok=True)

            # If PDF links available, download or record them
            if pdf_links:
                for i, p in enumerate(pdf_links, start=1):
                    href = p["href"]
                    # If href is relative, construct absolute
                    if href.startswith("/"):
                        href = "https://services.ecourts.gov.in" + href
                    # Use Playwright context to get bytes (since some links require session headers)
                    try:
                        resp = self.context.request.get(href)
                        if resp.status == 200:
                            filename = safe_filename(f"{complex_name}_{date_str}_{i}.pdf")
                            outpath = os.path.join(complex_dir, filename)
                            with open(outpath, "wb") as f:
                                f.write(resp.body())
                            result["cause_lists"].append({
                                "title": p["text"],
                                "href": href,
                                "saved_to": outpath
                            })
                        else:
                            result["errors"].append(f"Failed to download PDF {href} (status {resp.status})")
                    except Exception as e:
                        result["errors"].append(f"Exception downloading PDF {href}: {e}")
                return result

            # If no direct PDFs, parse judge sections and print-to-pdf each section
            # Heuristic: find containers with large text blocks that look like cause lists
            candidates = self.page.query_selector_all("div.cause-list, div.causelistbox, div.judge, .causeList, .cause_list")
            if not candidates:
                # fallback: attempt to find large <div> sections
                all_divs = self.page.query_selector_all("div")
                # choose divs with many lines/text length
                scored = []
                for d in all_divs:
                    txt = d.inner_text()[:500]
                    if txt and len(txt) > 200:
                        scored.append((len(txt), d))
                scored.sort(reverse=True, key=lambda x: x[0])
                candidates = [d for _, d in scored[:6]]

            if not candidates:
                # If still none, save full page to PDF
                filename = safe_filename(f"{complex_name}_{date_str}_fullpage.pdf")
                outpath = os.path.join(complex_dir, filename)
                try:
                    self.page.pdf(path=outpath, format="A4")
                    result["cause_lists"].append({"title": "full_page", "saved_to": outpath})
                except Exception as e:
                    result["errors"].append(f"Failed to save full page PDF: {e}")
                return result

            # For each candidate, try to create a PDF by clipping or opening in new page and printing
            idx = 1
            for c in candidates:
                try:
                    title = self._safe_text(c)
                    # open a new page and set its content to the candidate's innerHTML (to produce clean PDF)
                    html = c.inner_html()
                    p2 = self.context.new_page()
                    # Add basic style to the fragment so PDF looks okay
                    wrapper = f"<html><head><meta charset='utf-8'><style>body{{font-family: Arial, sans-serif;}}</style></head><body>{html}</body></html>"
                    p2.set_content(wrapper, wait_until="networkidle")
                    filename = safe_filename(f"{complex_name}_{date_str}_{idx}.pdf")
                    outpath = os.path.join(complex_dir, filename)
                    p2.pdf(path=outpath, format="A4")
                    p2.close()
                    result["cause_lists"].append({"title": title[:80], "saved_to": outpath})
                    idx += 1
                except Exception as e:
                    result["errors"].append(f"Error saving section {idx}: {e}")
            return result

        except Exception as e:
            result["errors"].append(str(e))
            return result

    # ---------- Case search ----------
    def search_by_cnr(self, cnr: str, on_date: date, download_pdf: bool = False, out_dir: str = ".") -> Dict[str, Any]:
        """
        Search by CNR using search page. This function simulates entering CNR and checks results for given date.
        """
        result = {"query": {"cnr": cnr, "date": on_date.isoformat()}, "found": False, "listings": [], "errors": []}
        try:
            # There is usually a search page for case details; try known search URL
            search_url = "https://services.ecourts.gov.in/ecourtindia_v6/?p=case_status/cnr_search"
            self.page.goto(search_url)
            self.page.wait_for_load_state("networkidle")
            # find CNR input
            inp = None
            for sel in ["input#cnr", "input[name='cnr']", "input[type='text']"]:
                try:
                    el = self.page.query_selector(sel)
                    if el:
                        inp = el
                        break
                except Exception:
                    continue
            if not inp:
                result["errors"].append("CNR input field not found on search page.")
                return result
            inp.fill(cnr)
            # submit form (try pressing Enter)
            inp.press("Enter")
            self.page.wait_for_load_state("networkidle", timeout=15000)
            # Now read the result page for cause list / listing info
            # Look for a table or listing area
            # Heuristics: find rows with date or court name
            rows = self.page.query_selector_all("table tr") or []
            for r in rows:
                text = r.inner_text().strip()
                if text:
                    # try to detect date in text
                    m = re.search(r"\d{2}-\d{2}-\d{4}|\d{4}-\d{2}-\d{2}", text)
                    if m:
                        listed_on = m.group(0)
                    else:
                        listed_on = None
                    if on_date.isoformat() in (listed_on or "") or (listed_on and on_date.strftime("%d-%m-%Y") in text):
                        # extract serial and court name heuristically
                        # serial may be a number, find digit sequences
                        sn = re.search(r"Serial\s*No[:\s]*([0-9]+)", text, re.I)
                        serial_no = sn.group(1) if sn else None
                        # court name fallback: look for 'Court' word
                        court_match = re.search(r"([A-Za-z\s.&,-]{5,60}Court[A-Za-z\s.&,-]*)", text)
                        court_name = court_match.group(1).strip() if court_match else None
                        entry = {"text": text[:300], "listed_on": listed_on or on_date.isoformat(), "serial_no": serial_no, "court_name": court_name}
                        result["listings"].append(entry)
            # If found listing entries, set found
            if result["listings"]:
                result["found"] = True
            # Optionally try to download PDF (if link)
            if download_pdf:
                links = self.page.query_selector_all("a")
                for a in links:
                    try:
                        href = a.get_attribute("href") or ""
                        if ".pdf" in href.lower():
                            # download
                            if href.startswith("/"):
                                href = "https://services.ecourts.gov.in" + href
                            resp = self.context.request.get(href)
                            if resp.status == 200:
                                safe = safe_filename(f"{cnr}_{on_date.isoformat()}.pdf")
                                outpath = os.path.join(out_dir, safe)
                                with open(outpath, "wb") as f:
                                    f.write(resp.body())
                                result.setdefault("pdfs", []).append(outpath)
                    except Exception:
                        pass

            return result
        except Exception as e:
            result["errors"].append(str(e))
            return result

    def search_by_case(self, case_type: str, case_number: str, case_year: str, on_date: date,
                       download_pdf: bool = False, out_dir: str = ".") -> Dict[str, Any]:
        """
        Search by Case Type + Number + Year. Uses search flows on the site, similar to CNR search.
        """
        # Simple approach: try the standard case search URL and fill fields; implementation similar to CNR
        result = {"query": {"type": case_type, "number": case_number, "year": case_year, "date": on_date.isoformat()}, "found": False, "listings": [], "errors": []}
        try:
            search_url = "https://services.ecourts.gov.in/ecourtindia_v6/?p=case_status/case_search"
            self.page.goto(search_url)
            self.page.wait_for_load_state("networkidle")
            # find fields (heuristic)
            try:
                self.page.fill("input[name='case_type']", case_type)
                self.page.fill("input[name='case_no']", case_number)
                self.page.fill("input[name='case_year']", case_year)
            except Exception:
                # try alternative input names
                inputs = self.page.query_selector_all("input")
                for i in inputs:
                    nm = i.get_attribute("name") or ""
                    if 'type' in nm and not case_type.isnumeric():
                        i.fill(case_type)
                    if 'no' in nm and case_number.isnumeric():
                        i.fill(case_number)
                    if 'year' in nm:
                        i.fill(case_year)
            # submit form
            try:
                btn = self.page.query_selector("button[type='submit'], input[type='submit']")
                if btn:
                    btn.click()
            except Exception:
                pass
            self.page.wait_for_load_state("networkidle", timeout=15000)
            # parse results just like CNR
            rows = self.page.query_selector_all("table tr") or []
            for r in rows:
                text = r.inner_text().strip()
                if not text:
                    continue
                # look for date
                if on_date.isoformat() in text or on_date.strftime("%d-%m-%Y") in text:
                    sn = re.search(r"Serial\s*No[:\s]*([0-9]+)", text, re.I)
                    serial_no = sn.group(1) if sn else None
                    court_match = re.search(r"([A-Za-z\s.&,-]{5,60}Court[A-Za-z\s.&,-]*)", text)
                    court_name = court_match.group(1).strip() if court_match else None
                    result["listings"].append({"text": text[:300], "listed_on": on_date.isoformat(),
                                               "serial_no": serial_no, "court_name": court_name})
            if result["listings"]:
                result["found"] = True

            # PDF downloads if requested (same as above)
            if download_pdf:
                links = self.page.query_selector_all("a")
                for a in links:
                    try:
                        href = a.get_attribute("href") or ""
                        if ".pdf" in href.lower():
                            if href.startswith("/"):
                                href = "https://services.ecourts.gov.in" + href
                            resp = self.context.request.get(href)
                            if resp.status == 200:
                                safe = safe_filename(f"{case_type}_{case_number}_{on_date.isoformat()}.pdf")
                                outpath = os.path.join(out_dir, safe)
                                with open(outpath, "wb") as f:
                                    f.write(resp.body())
                                result.setdefault("pdfs", []).append(outpath)
                    except Exception:
                        pass

            return result
        except Exception as e:
            result["errors"].append(str(e))
            return result
