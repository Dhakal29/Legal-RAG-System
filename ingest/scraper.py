"""
NKP (Nepal Kanoon Patrika) Ingest Pipeline
===========================================
Scrapes legal judgment data from https://nkp.gov.np

TWO modes:
  1. --mode cases  (default) : Scrapes full judgment text from /full_detail/{id}
                               → stores as .txt files, works 100% programmatically
  2. --mode pdf-list         : Scrapes the PDF catalogue from /nkppdf
                               → saves manifest.json with metadata + PDF URLs for
                                 manual download (PDFs are server-side protected)

Usage:
    python ingest/scraper.py                        # scrape 2 case judgments
    python ingest/scraper.py --limit 5              # scrape 5 judgments
    python ingest/scraper.py --limit 0              # scrape ALL available
    python ingest/scraper.py --mode pdf-list        # catalogue PDF metadata only

WHY PDFs can't be downloaded programmatically:
    nkp.gov.np uses CodeIgniter with broken double-slash hrefs in its HTML
    (href="https://nkp.gov.np//publication/materials/*.pdf") that return HTTP 404
    for all direct requests. This appears to be a server-side bug — the PDFs are
    not served via any accessible route. Full judgment text IS available via the
    /full_detail/{id} pages and is what you should use for RAG.
"""

import os
import re
import json
import time
import argparse
import requests
from bs4 import BeautifulSoup
from pathlib import Path
from datetime import datetime

# ── Config ────────────────────────────────────────────────────────────────────
BASE_URL        = "https://nkp.gov.np"
SEARCH_URL      = f"{BASE_URL}/advance_search"
PDF_LIST_URL    = f"{BASE_URL}/nkppdf"

OUTPUT_DIR      = Path(__file__).parent.parent / "data" / "cases"
PDF_DIR         = Path(__file__).parent.parent / "data" / "raw_pdfs"
MANIFEST        = Path(__file__).parent.parent / "data" / "manifest.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,ne;q=0.8",
    "Referer": BASE_URL,
}
DELAY = 1.2   # polite delay between requests (seconds)


# ── Helpers ───────────────────────────────────────────────────────────────────
def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    s.get(BASE_URL, timeout=20)      # establish session / cookies
    return s


def save_manifest(records: list[dict]) -> None:
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    existing = {}
    if MANIFEST.exists():
        with open(MANIFEST, encoding="utf-8") as f:
            for item in json.load(f):
                existing[item.get("id", item.get("filename", ""))] = item
    for rec in records:
        key = rec.get("id", rec.get("filename", ""))
        existing[key] = rec
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(list(existing.values()), f, ensure_ascii=False, indent=2)
    print(f"\n[manifest] Saved {len(existing)} total records → {MANIFEST}")


# ── Mode 1: Scrape case judgment text ─────────────────────────────────────────
def get_case_ids(session: requests.Session, limit: int) -> list[int]:
    """Collect case IDs from the search results page."""
    print(f"[scraper] Fetching case list from: {SEARCH_URL}")
    r = session.get(SEARCH_URL, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "lxml")

    ids = []
    for a in soup.find_all("a", href=True):
        m = re.search(r"/full_detail/(\d+)", a["href"])
        if m:
            case_id = int(m.group(1))
            if case_id not in ids:
                ids.append(case_id)

    if limit > 0:
        ids = ids[:limit]
    print(f"[scraper] Found {len(ids)} case ID(s) to scrape.")
    return ids


def scrape_case(session: requests.Session, case_id: int) -> dict | None:
    """Scrape a single case detail page and return structured data."""
    url = f"{BASE_URL}/full_detail/{case_id}"
    try:
        r = session.get(url, headers={**HEADERS, "Referer": SEARCH_URL}, timeout=30)
        r.raise_for_status()
    except Exception as e:
        print(f"  ✗ Failed to fetch case {case_id}: {e}")
        return None

    soup = BeautifulSoup(r.text, "lxml")

    # Extract title / decision number
    title_tag = soup.find("h1") or soup.find("h2") or soup.find("h3")
    title = title_tag.get_text(strip=True) if title_tag else f"Case {case_id}"

    # Extract all visible text as full content (Nepali legal text)
    # Remove nav/footer boilerplate
    for tag in soup.find_all(["nav", "footer", "script", "style"]):
        tag.decompose()
    full_text = soup.get_text(separator="\n", strip=True)

    # Extract key metadata fields using simple text patterns
    meta = {"part": "", "year": "", "month": "", "issue": "",
            "decision_date": "", "court": ""}
    text_lines = full_text.split("\n")
    for i, line in enumerate(text_lines):
        if "भाग" in line and i + 1 < len(text_lines):
            meta["part"] = text_lines[i + 1].strip()
        if "साल" in line and i + 1 < len(text_lines):
            meta["year"] = text_lines[i + 1].strip()
        if "महिना" in line and i + 1 < len(text_lines):
            meta["month"] = text_lines[i + 1].strip()
        if "अंक" in line and i + 1 < len(text_lines):
            meta["issue"] = text_lines[i + 1].strip()
        if "फैसला मिति" in line:
            meta["decision_date"] = line.replace("फैसला मिति", "").replace(":", "").strip()
        if "सर्वोच्च अदालत" in line:
            meta["court"] = line.strip()

    return {
        "id"            : case_id,
        "url"           : url,
        "title"         : title,
        "text"          : full_text,
        "char_count"    : len(full_text),
        "scraped_at"    : datetime.utcnow().isoformat() + "Z",
        **meta,
    }


def run_cases_mode(session: requests.Session, limit: int) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    ids = get_case_ids(session, limit)
    results = []

    print(f"\n[pipeline] Scraping {len(ids)} case(s)...\n")
    for idx, case_id in enumerate(ids, 1):
        dest_txt = OUTPUT_DIR / f"case_{case_id}.txt"
        dest_json = OUTPUT_DIR / f"case_{case_id}.json"

        if dest_txt.exists():
            print(f"  [{idx}/{len(ids)}] SKIP (cached): case_{case_id}.txt")
            with open(dest_json, encoding="utf-8") as f:
                results.append(json.load(f))
            continue

        print(f"  [{idx}/{len(ids)}] Scraping: {BASE_URL}/full_detail/{case_id}")
        data = scrape_case(session, case_id)
        if data:
            # Save full text
            with open(dest_txt, "w", encoding="utf-8") as f:
                f.write(data["title"] + "\n\n")
                f.write(data["text"])

            # Save JSON metadata + text
            with open(dest_json, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            print(f"             → Saved: case_{case_id}.txt  ({data['char_count']:,} chars | {data['title'][:50]})")
            results.append(data)
        time.sleep(DELAY)

    save_manifest(results)

    print("\n✅ Case scraping complete!")
    for rec in results:
        print(f"  ✓ [{rec.get('year','')} {rec.get('month','')}] {rec['title'][:60]}")
        print(f"      → {OUTPUT_DIR}/case_{rec['id']}.txt  ({rec['char_count']:,} chars)")


# ── Mode 2: PDF catalogue  ────────────────────────────────────────────────────
def run_pdf_list_mode(session: requests.Session) -> None:
    """
    Scrapes the PDF listing page and saves a manifest.
    NOTE: The PDFs at nkp.gov.np//publication/materials/*.pdf return HTTP 404
    for all programmatic requests due to a server-side routing bug (CodeIgniter
    with double-slash hrefs). The manifest documents the URLs for reference,
    but actual PDF download must be done manually via browser.
    """
    print(f"[scraper] Fetching PDF catalogue: {PDF_LIST_URL}")
    r = session.get(PDF_LIST_URL, headers={**HEADERS, "Referer": BASE_URL}, timeout=30)
    r.raise_for_status()

    soup = BeautifulSoup(r.text, "lxml")
    table = soup.find("table")
    if not table:
        raise RuntimeError("PDF listing table not found on page!")

    rows = table.find("tbody").find_all("tr") if table.find("tbody") else table.find_all("tr")[1:]

    records = []
    for row in rows:
        cols = row.find_all("td")
        a_tag = row.find("a", href=lambda h: h and ".pdf" in h)
        if not cols or not a_tag:
            continue

        def col(i): return cols[i].get_text(strip=True) if i < len(cols) else ""

        records.append({
            "sn"      : col(0),
            "year"    : col(1),
            "month"   : col(2),
            "part"    : col(3),
            "issue"   : col(4),
            "pdf_url" : a_tag["href"],
            "filename": a_tag["href"].split("/")[-1],
            "note"    : "PDF returns HTTP 404 — server-side routing bug. Download manually from browser.",
        })

    print(f"[scraper] Catalogued {len(records)} PDF entries.")
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    save_manifest(records)

    print("\n📋 PDF Catalogue saved to manifest.json")
    print("⚠️  Direct programmatic download is blocked (HTTP 404 on all PDF URLs).")
    print("   → Open each URL manually in your browser to download.")
    print(f"\nFirst 5 entries:")
    for rec in records[:5]:
        print(f"  [{rec['year']} {rec['month']}] Part {rec['part']} Issue {rec['issue']}")
        print(f"    URL: {rec['pdf_url']}")


# ── Entry point ───────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="NKP Legal Data Scraper")
    parser.add_argument("--mode", choices=["cases", "pdf-list"], default="cases",
                        help="'cases' = scrape judgment text (default); 'pdf-list' = catalogue PDFs")
    parser.add_argument("--limit", type=int, default=2,
                        help="Max items to process (0 = all). Default: 2")
    args = parser.parse_args()

    print(f"\n{'='*60}")
    print(f"  NKP Legal Ingest Pipeline — mode: {args.mode}")
    print(f"{'='*60}\n")

    with make_session() as session:
        if args.mode == "cases":
            run_cases_mode(session, args.limit)
        else:
            run_pdf_list_mode(session)


if __name__ == "__main__":
    main()
