#!/usr/bin/env python3
"""
ecourts_scraper.py
CLI entry for the eCourts cause list & case-checker tool.
"""
import os
import sys
import json
import click
from datetime import datetime, timedelta
from scraper.playwright_scraper import EcourtsPlaywrightScraper

OUT_DIR = os.path.join(os.getcwd(), "outputs")
os.makedirs(OUT_DIR, exist_ok=True)

def iso_date_or_today(ctx, param, value):
    if value is None:
        return datetime.now().date().isoformat()
    return value

@click.group()
def cli():
    """eCourts Scraper CLI"""
    pass

@cli.command()
@click.option('--cnr', help='CNR number (exact).')
@click.option('--case-type', help='Case type (if not CNR), e.g. "CR".')
@click.option('--case-number', help='Case number (if not CNR).')
@click.option('--case-year', help='Case year (if not CNR).')
@click.option('--date', callback=iso_date_or_today, help='Date YYYY-MM-DD (default: today).')
@click.option('--when', type=click.Choice(['today','tomorrow','date']), default='today', help='Check listing for today or tomorrow.')
@click.option('--download-pdf', is_flag=True, help='Download PDF(s) if available.')
@click.option('--headful', is_flag=True, help='Run browser in headed mode (useful for debugging).')
def case(cnr, case_type, case_number, case_year, date, when, download_pdf, headful):
    """Search for a case (CNR or CaseType+Number+Year) and check if listed."""
    scraper = EcourtsPlaywrightScraper(headful=headful)
    try:
        if when == 'today':
            check_date = datetime.now().date()
        elif when == 'tomorrow':
            check_date = datetime.now().date() + timedelta(days=1)
        else:
            check_date = datetime.fromisoformat(date).date()

        print(f"[+] Checking listing for date: {check_date.isoformat()}")

        if cnr:
            res = scraper.search_by_cnr(cnr, check_date, download_pdf=download_pdf, out_dir=OUT_DIR)
        else:
            if not (case_type and case_number and case_year):
                print("ERROR: provide either --cnr or (--case-type, --case-number, --case-year).")
                sys.exit(1)
            res = scraper.search_by_case(case_type, case_number, case_year, check_date, download_pdf=download_pdf, out_dir=OUT_DIR)

        outpath = os.path.join(OUT_DIR, f"case_search_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        with open(outpath, 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        print(f"[+] Saved output JSON -> {outpath}")
    finally:
        scraper.close()

@cli.command()
@click.option('--state', required=True, help='State name as shown in eCourts dropdown (case sensitive).')
@click.option('--district', required=True, help='District name as shown.')
@click.option('--complex', 'complex_name', required=True, help='Court complex name.')
@click.option('--date', callback=iso_date_or_today, help='Date YYYY-MM-DD (default: today).')
@click.option('--download-pdfs', is_flag=True, help='Download PDF(s) for all judges in complex.')
@click.option('--all-judges', is_flag=True, help='Download cause list for all judges in the complex.')
@click.option('--concurrency', default=4, help='Parallel downloads.')
@click.option('--headful', is_flag=True, help='Run browser in headed mode (useful for debugging).')
def causelist(state, district, complex_name, date, download_pdfs, all_judges, concurrency, headful):
    """Download cause list(s) for a given court complex and date."""
    scraper = EcourtsPlaywrightScraper(headful=headful)
    try:
        check_date = datetime.fromisoformat(date).date()
        print(f"[+] Fetching cause list for {state} / {district} / {complex_name} on {check_date.isoformat()}")
        res = scraper.fetch_cause_list_for_complex(state, district, complex_name, check_date,
                                                    download_pdfs=download_pdfs, all_judges=all_judges,
                                                    concurrency=concurrency, out_dir=OUT_DIR)
        outpath = os.path.join(OUT_DIR, f"causelist_{complex_name.replace(' ','_')}_{check_date.isoformat()}.json")
        with open(outpath, 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=2)
        print(f"[+] Saved output JSON -> {outpath}")
    finally:
        scraper.close()

if __name__ == '__main__':
    cli()
