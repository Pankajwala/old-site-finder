import requests
import re
import sys
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor, as_completed

if len(sys.argv) != 2:
    print("Usage: python find_old_sites_multi.py urls.txt")
    sys.exit(1)

INPUT_FILE = sys.argv[1]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (OldSiteFinder Multi)"
}

TIMEOUT = 10
YEAR_LIMIT = 2023
PATHS = ["", "/contact", "/about"]
MAX_THREADS = 15
FORM_KEYWORDS = ["contact", "feedback", "support", "message", "help"]

# output files are UNIQUE per input
base = INPUT_FILE.replace(".txt", "")
OLD_OUT = f"{base}_old.txt"
FORM_OUT = f"{base}_old_with_forms.txt"
CHECKED_OUT = f"{base}_checked.txt"
ERROR_OUT = f"{base}_errors.txt"

def extract_years(text):
    return [int(y) for y in re.findall(r'(19\d{2}|20\d{2})', text)]

def has_contact_form(soup):
    for form in soup.find_all("form"):
        text = form.get_text(" ", strip=True).lower()
        action = (form.get("action") or "").lower()
        inputs = " ".join(
            (i.get("name") or "") + (i.get("id") or "") + (i.get("placeholder") or "")
            for i in form.find_all("input")
        ).lower()

        combined = text + action + inputs

        if any(k in combined for k in FORM_KEYWORDS):
            return True
        if form.find("textarea"):
            return True
    return False

def fetch(url):
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT, allow_redirects=True)
    return BeautifulSoup(r.text, "html.parser")

def process_site(site):
    years = []
    has_form = False

    for path in PATHS:
        try:
            soup = fetch(urljoin(site, path))
            footer = soup.find("footer")
            text = footer.get_text(" ", strip=True) if footer else soup.get_text(" ", strip=True)
            years.extend(extract_years(text))

            if has_contact_form(soup):
                has_form = True

        except Exception as e:
            with open(ERROR_OUT, "a") as er:
                er.write(f"{site}{path} | {e}\n")

    if not years:
        return site, None, has_form

    return site, max(years), has_form

# ================= MAIN =================

with open(INPUT_FILE) as f:
    sites = list(set(
        line.strip() for line in f if line.strip().startswith("http")
    ))

print(f"🔎 Loaded {len(sites)} URLs from {INPUT_FILE}")

with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
    futures = [executor.submit(process_site, s) for s in sites]

    for future in as_completed(futures):
        site, year, form = future.result()

        with open(CHECKED_OUT, "a") as c:
            c.write(f"{site} | year={year} | form={form}\n")

        if year and year < YEAR_LIMIT:
            with open(OLD_OUT, "a") as o:
                o.write(f"{site} | year={year}\n")

            if form:
                with open(FORM_OUT, "a") as f:
                    f.write(f"{site} | year={year} | FORM_FOUND\n")
                print(f"🔥 {INPUT_FILE} → OLD + FORM → {site}")

print(f"\n✅ DONE → {INPUT_FILE}")
