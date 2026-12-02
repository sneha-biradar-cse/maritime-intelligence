"""Download the Ministry of Ports' public 'Basic Port Statistics of India' editions and extract New Mangalore's
country-wise overseas cargo (and all major ports') for each year, then build one multi-year file.

Only public, freely downloadable Ministry publications are fetched (shipmin.gov.in, Transport Research Wing).
NMPA's IPOS records, customs data and DGCI&S port-wise trade data need permission or payment and are NOT fetched.

Polite by design: checks the site's robots.txt, identifies itself, waits between requests, skips files already
downloaded, and records every download (link, size, SHA-256, date) in data/ministry_downloads.csv.

Usage (from the project folder, with the venv active):
  python scripts/fetch_ministry_port_statistics.py                         # last 5 editions (2020-21 to 2024-25)
  python scripts/fetch_ministry_port_statistics.py --years 2022-23 2023-24
  python scripts/fetch_ministry_port_statistics.py --dry-run               # list what would be downloaded
  python scripts/fetch_ministry_port_statistics.py --extras                # also the LPPI report and the sector update
  python scripts/fetch_ministry_port_statistics.py --from-folder "C:\\Users\\me\\Downloads"
        (if the site refuses scripts: download the PDFs in a browser, name each with its year, e.g. BPS_2023-24.pdf)
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import re
import sys
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import extract_bps_countries as ext  # noqa: E402

SITE = "https://shipmin.gov.in"
LISTING = SITE + "/en/transport-reseach/basic-port-statistics?page={page}"     # the Ministry's own spelling of 'research'
SAVE_DIR = ROOT / "nmpa_public_data" / "ministry"
LOG = ROOT / "data" / "ministry_downloads.csv"
COMBINED = ext.OUT_DIR / "major_ports_overseas_cargo_by_country_all_years.csv"
UA = "YellowSense-NMPA-research/1.0 (port statistics for New Mangalore Port Authority; contact via yellowsense.in)"
DELAY_S = 3.0
# links already checked by hand; used if the listing pages cannot be read
KNOWN = {"2024-25": SITE + "/sites/default/files/BPS%202024-25_compressed.pdf",
         "2022-23": SITE + "/sites/default/files/Approve%20BPS%202022-23.pdf"}
EXTRAS = {"LPPI_2024-25.pdf": SITE + "/sites/default/files/Final%20LPPI%202024-25%20new_0.pdf",
          "Update_on_Indian_Ports_Sector_31.03.2025.pdf": SITE + "/sites/default/files/Update%20on%20Indian%20Ports%20Sector%20upto%2031.03.2025_0.pdf"}


def norm_year(text: str) -> str | None:
    """'Basic Port Statistics of India 2023-24' -> '2023-24'; 'Basic Port Statistics 2021-2022' -> '2021-22'."""
    m = re.search(r"(19|20)(\d\d)\s*[-\u2013 ]\s*(?:(19|20))?(\d\d)(?!\d)", text)
    return f"{m.group(1)}{m.group(2)}-{m.group(4)}" if m else None


def parse_listing(page_html: str) -> dict[str, str]:
    """Year -> edition page link, from a listing page."""
    out = {}
    for href, text in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page_html, re.S | re.I):
        t = html.unescape(re.sub(r"<[^>]+>", " ", text)).strip()
        if re.search(r"basic\s+ports?\s+statistics", t, re.I) and not t.lower().startswith("read more"):
            y = norm_year(t)
            if y:
                out.setdefault(y, urljoin(SITE, href))
    for href, text in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>\s*Read more about (.*?)</a>', page_html, re.S | re.I):
        t = html.unescape(re.sub(r"<[^>]+>", " ", text)).strip()
        y = norm_year(t)
        if y and re.search(r"basic\s+ports?\s+statistics", t, re.I):
            out.setdefault(y, urljoin(SITE, href))
    return out


def parse_pdf_link(page_html: str) -> str | None:
    """The PDF attached to an edition page."""
    links = re.findall(r'href="([^"]+\.pdf)"', page_html, re.I)
    return urljoin(SITE, links[0]) if links else None


class Polite:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA
        self.rp = urllib.robotparser.RobotFileParser(SITE + "/robots.txt")
        try:
            self.rp.read()
            self.robots_ok = True
        except Exception:
            self.robots_ok = False
        self.last = 0.0

    def allowed(self, url: str) -> bool:
        return self.rp.can_fetch(UA, url) if self.robots_ok else True

    def get(self, url: str, **kw) -> requests.Response:
        if not self.allowed(url):
            raise PermissionError(f"robots.txt does not allow {url}")
        wait = DELAY_S - (time.time() - self.last)
        if wait > 0:
            time.sleep(wait)
        for attempt in range(3):
            try:
                r = self.s.get(url, timeout=90, **kw)
                self.last = time.time()
                r.raise_for_status()
                return r
            except requests.exceptions.SSLError as e:
                raise SystemExit(f"Secure connection to {SITE} failed ({e}). Check the computer's date and time, or try another "
                                 "network; or download the PDFs in a browser and use --from-folder.") from None
            except requests.RequestException:
                if attempt == 2:
                    raise
                time.sleep(5 * (attempt + 1))


def find_editions(web: Polite, years: list[str]) -> dict[str, str]:
    """Year -> PDF link, from the Ministry's listing pages (falls back to the links checked by hand)."""
    pages: dict[str, str] = {}
    for n in range(0, 5):
        try:
            got = parse_listing(web.get(LISTING.format(page=n)).text)
        except Exception as e:
            print(f"  listing page {n}: not read ({e})")
            break
        if not got:
            break
        pages.update({y: u for y, u in got.items() if y not in pages})
        if all(y in pages for y in years):
            break
    pdfs = {}
    for y in years:
        if y in pages:
            try:
                link = parse_pdf_link(web.get(pages[y]).text)
                if link:
                    pdfs[y] = link
                    continue
            except Exception as e:
                print(f"  {y}: edition page not read ({e})")
        if y in KNOWN:
            pdfs[y] = KNOWN[y]
    return pdfs


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def log(row: dict) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    old = pd.read_csv(LOG) if LOG.exists() else pd.DataFrame()
    pd.concat([old, pd.DataFrame([row])], ignore_index=True).drop_duplicates(subset=["file", "sha256"], keep="last").to_csv(LOG, index=False)


def download(web: Polite, url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 10_000:
        print(f"  already have {dest.name} ({dest.stat().st_size / 1e6:.1f} MB), skipped")
        return dest
    r = web.get(url, stream=True)
    if "pdf" not in r.headers.get("Content-Type", "").lower() and not url.lower().endswith(".pdf"):
        raise ValueError(f"{url} did not return a PDF")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    with open(tmp, "wb") as f:
        for chunk in r.iter_content(1 << 16):
            f.write(chunk)
    with open(tmp, "rb") as f:
        if f.read(4) != b"%PDF":
            tmp.unlink()
            raise ValueError(f"{url} is not a PDF file")
    tmp.replace(dest)
    log({"year_or_title": dest.stem, "url": url, "file": str(dest.relative_to(ROOT)), "bytes": dest.stat().st_size,
         "sha256": sha256(dest), "downloaded_at": dt.datetime.now().isoformat(timespec="seconds")})
    print(f"  downloaded {dest.name} ({dest.stat().st_size / 1e6:.1f} MB)")
    return dest


def extract_all(files: dict[str, Path]) -> pd.DataFrame:
    frames = []
    for y, path in sorted(files.items()):
        print(f"\n{y}: extracting country tables from {path.name} ...")
        try:
            d = ext.extract(path, y)
        except Exception as e:
            print(f"  not extracted: {e}")
            continue
        c = d[~d.is_total]
        for direction, g in c.groupby("direction"):
            print(f"  {direction}: NMPA {g.nmpa_000_tonnes.sum():,.0f} thousand t, all major ports {g.all_major_ports_000_tonnes.sum():,.0f}")
        bad = ext.check(d)
        print(f"  pages found: {d.attrs['pages']}")
        print("  cargo groups not matching their printed total: " + (str(bad) if bad else "none"))
        frames.append(d.assign(year=y))
    if frames:
        all_ = pd.concat(frames, ignore_index=True)
        all_.to_csv(COMBINED, index=False)
        print(f"\nCombined file: {COMBINED.relative_to(ROOT)} ({len(all_)} rows, years {sorted(all_.year.unique())})")
        nm = all_[~all_.is_total].groupby(["year", "direction"]).nmpa_000_tonnes.sum().unstack().round(0)
        print("NMPA overseas cargo by year (thousand tonnes):\n" + nm.to_string())
        return all_
    return pd.DataFrame()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--years", nargs="*", default=["2020-21", "2021-22", "2022-23", "2023-24", "2024-25"])
    ap.add_argument("--dry-run", action="store_true", help="only list what would be downloaded")
    ap.add_argument("--extras", action="store_true", help="also download the LPPI 2024-25 report and the sector update")
    ap.add_argument("--from-folder", type=Path, help="use PDFs already downloaded by hand (file names must contain the year)")
    a = ap.parse_args()
    files: dict[str, Path] = {}
    if a.from_folder:
        for p in sorted(a.from_folder.glob("*.pdf")):
            y = norm_year(p.stem.replace("_", " "))
            if y and y in a.years and ("bps" in p.stem.lower() or "basic" in p.stem.lower() or "port" in p.stem.lower()):
                files[y] = p
        print(f"Using {len(files)} PDF(s) from {a.from_folder}: {sorted(files)}")
    else:
        web = Polite()
        print(f"robots.txt read: {web.robots_ok}. Finding editions {a.years} on {SITE} ...")
        pdfs = find_editions(web, a.years)
        missing = [y for y in a.years if y not in pdfs]
        for y, u in sorted(pdfs.items()):
            print(f"  {y}: {u}")
        if missing:
            print(f"  not found: {missing} (download by hand from {LISTING.format(page=0)} and use --from-folder)")
        if a.extras:
            for name, u in EXTRAS.items():
                print(f"  extra: {name}: {u}")
        if a.dry_run:
            return
        for y, u in sorted(pdfs.items()):
            try:
                files[y] = download(web, u, SAVE_DIR / f"BPS_{y}.pdf")
            except Exception as e:
                print(f"  {y}: download failed ({e})")
        if a.extras:
            for name, u in EXTRAS.items():
                try:
                    download(web, u, SAVE_DIR / name)
                except Exception as e:
                    print(f"  {name}: download failed ({e})")
    extract_all(files)


if __name__ == "__main__":
    main()
