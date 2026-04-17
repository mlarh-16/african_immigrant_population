"""Fact-check the Canada pipeline results.

Cross-validation:
    1. Fetch the Canada-level Africa total for each census year.
    2. Compare against the sum of all provinces from our output.
    3. Spot-check individual provinces via CSV downloads (2001, 2006).
"""

import io
import re
import time

import pandas as pd
import requests
from bs4 import BeautifulSoup

from config import Paths
from logger import logger

import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.verify = False
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (research project)"})

DELAY = 2

# ── Canada-level GIDs (2001-2016) ───────────────────────────────────

CANADA_GIDS = {
    2001: {
        "base_url": (
            "https://www12.statcan.gc.ca/english/census01/products"
            "/standard/themes/Rp-eng.cfm"
        ),
        "params": {
            "TABID": "2", "LANG": "E", "A": "R", "APATH": "3",
            "DETAIL": "0", "DIM": "0", "FL": "A", "FREE": "0",
            "GC": "0", "GL": "-1", "GK": "0", "GRP": "1", "O": "D",
            "PID": "62124", "PRID": "0",
            "PTYPE": "55430,53293,55440,55496,71090",
            "S": "0", "SHOWALL": "0", "SUB": "0",
            "Temporal": "2001", "THEME": "43", "VID": "0",
            "GID": "431515",
            "D1": "0", "D2": "0", "D3": "0", "D4": "0", "D5": "0", "D6": "0",
        },
    },
    2006: {
        "base_url": (
            "https://www12.statcan.gc.ca/census-recensement/2006"
            "/dp-pd/tbt/Rp-eng.cfm"
        ),
        "params": {
            "TABID": "2", "LANG": "E", "A": "R", "APATH": "3",
            "DETAIL": "0", "DIM": "0", "FL": "A", "FREE": "0",
            "GC": "0", "GL": "-1", "GK": "0", "GRP": "1", "O": "D",
            "PID": "89425", "PRID": "0", "PTYPE": "88971,97154",
            "S": "0", "SHOWALL": "0", "SUB": "0",
            "Temporal": "2006", "THEME": "72", "VID": "0",
            "GID": "837928",
            "D1": "0", "D2": "0", "D3": "0", "D4": "0", "D5": "0", "D6": "0",
        },
    },
    2011: {
        "base_url": (
            "https://www12.statcan.gc.ca/nhs-enm/2011"
            "/dp-pd/dt-td/Rp-eng.cfm"
        ),
        "params": {
            "TABID": "2", "LANG": "E", "A": "R", "APATH": "3",
            "DETAIL": "0", "DIM": "0", "FL": "A", "FREE": "0",
            "GC": "0", "GL": "-1", "GK": "0", "GRP": "0", "O": "D",
            "PID": "105411", "PRID": "0", "PTYPE": "105277",
            "S": "0", "SHOWALL": "0", "SUB": "0",
            "Temporal": "2013", "THEME": "95", "VID": "0",
            "GID": "1118296",
            "D1": "0", "D2": "0", "D3": "0", "D4": "0", "D5": "0", "D6": "0",
        },
    },
    2016: {
        "base_url": (
            "https://www12.statcan.gc.ca/census-recensement/2016"
            "/dp-pd/dt-td/Rp-eng.cfm"
        ),
        "params": {
            "TABID": "2", "LANG": "E", "A": "R", "APATH": "3",
            "DETAIL": "0", "DIM": "0", "FL": "A", "FREE": "0",
            "GC": "0", "GL": "-1", "GK": "0", "GRP": "1", "O": "D",
            "PID": "110525", "PRID": "0", "PTYPE": "109445",
            "S": "0", "SHOWALL": "0", "SUB": "0",
            "Temporal": "2017", "THEME": "120", "VID": "0",
            "GID": "1341679",
            "D1": "0", "D2": "0", "D3": "0", "D4": "0", "D5": "0", "D6": "0",
        },
    },
}

# ── 2021 WDS API ─────────────────────────────────────────────────────

WDS_URL = (
    "https://www150.statcan.gc.ca/t1/tbl1/en"
    "/dtl!downloadDbLoadingData-nonTraduit.action"
)

# ── Spot-check: CSV downloads for 2001/2006 individual provinces ─────

CSV_SPOT_CHECKS = {
    2001: {
        "url": (
            "https://www12.statcan.gc.ca/english/census01/products"
            "/standard/themes/File.cfm"
        ),
        "params_template": {
            "S": "0", "LANG": "E", "A": "R", "PID": "62124",
            "D1": "0", "D2": "0", "D3": "0", "D4": "0", "D5": "0", "D6": "0",
            "OFT": "CSV",
        },
        "checks": {
            "Ontario": "431571",
            "Quebec": "431540",
            "Alberta": "431633",
        },
    },
    2006: {
        "url": (
            "https://www12.statcan.gc.ca/census-recensement/2006"
            "/dp-pd/tbt/File.cfm"
        ),
        "params_template": {
            "S": "0", "LANG": "E", "A": "R", "PID": "89425",
            "D1": "0", "D2": "0", "D3": "0", "D4": "0", "D5": "0", "D6": "0",
            "OFT": "CSV",
        },
        "checks": {
            "Ontario": "837983",
            "Quebec": "837953",
            "Alberta": "838045",
        },
    },
}


def parse_africa_from_html(html: str) -> int | None:
    """Parse the Africa total from an HTML census table."""
    soup = BeautifulSoup(html, "lxml")
    for th in soup.find_all("th"):
        for sup in th.find_all("sup"):
            sup.decompose()
        if th.get_text(strip=True) == "Africa":
            td = th.find_next_sibling("td")
            if td is None:
                tr = th.find_parent("tr")
                if tr:
                    td = tr.find("td")
            if td:
                raw = td.get_text(strip=True).replace(",", "").replace("\xa0", "")
                try:
                    return int(raw)
                except ValueError:
                    return None
    return None


def parse_africa_from_csv(text: str) -> int | None:
    """Parse the Africa total from a StatsCan CSV download."""
    for line in text.splitlines():
        # The label column may have leading spaces: "    Africa"
        # Use csv module logic: split on comma, strip quotes and whitespace
        cells = [c.strip().strip('"').strip() for c in line.split(",")]
        if cells and cells[0] == "Africa":
            # Second cell is the total
            val = cells[1].replace(",", "").replace(" ", "")
            try:
                return int(val)
            except ValueError:
                continue
    return None


def check_canada_totals(our_data: pd.DataFrame):
    """Compare sum of provinces against Canada-level totals."""
    logger.info("=== Check 1: Province sums vs. Canada totals ===")
    all_pass = True

    # 2001-2016: HTML scraping of Canada-level pages
    for year, config in CANADA_GIDS.items():
        resp = SESSION.get(config["base_url"], params=config["params"], timeout=60)
        canada_total = parse_africa_from_html(resp.text)

        province_sum = our_data.loc[our_data["year"] == year, "african_born_population"].sum()

        match = "PASS" if canada_total == province_sum else "MISMATCH"
        if match != "PASS":
            all_pass = False
        logger.info(
            f"  {year}: Canada total = {canada_total:>10,}  |  "
            f"Province sum = {province_sum:>10,}  |  {match}"
        )
        time.sleep(DELAY)

    # 2021: WDS API for Canada (member ID 1)
    params = {
        "pid": "9810030701",
        "latestN": "0",
        "startDate": "20210101",
        "endDate": "20210101",
        "csvLocale": "en",
        "selectedMembers": f"[[1],[1],[1],[135],[1]]",
    }
    resp = SESSION.get(WDS_URL, params=params, timeout=60)
    df_api = pd.read_csv(io.StringIO(resp.text))
    canada_total = int(df_api.iloc[0]["VALUE"])

    province_sum = our_data.loc[our_data["year"] == 2021, "african_born_population"].sum()

    match = "PASS" if canada_total == province_sum else "MISMATCH"
    if match != "PASS":
        all_pass = False
    logger.info(
        f"  2021: Canada total = {canada_total:>10,}  |  "
        f"Province sum = {province_sum:>10,}  |  {match}"
    )

    return all_pass


def spot_check_csv(our_data: pd.DataFrame):
    """Spot-check individual provinces via CSV downloads (2001, 2006)."""
    logger.info("=== Check 2: Spot-checks via CSV download (2001, 2006) ===")
    all_pass = True

    for year, config in CSV_SPOT_CHECKS.items():
        for province, gid in config["checks"].items():
            params = {**config["params_template"], "GID": gid}
            resp = SESSION.get(config["url"], params=params, timeout=60)

            csv_value = parse_africa_from_csv(resp.text)
            our_value = our_data.loc[
                (our_data["year"] == year) & (our_data["province"] == province),
                "african_born_population",
            ].iloc[0]

            if csv_value is None:
                logger.warning(f"  {year} {province}: CSV parse failed")
                all_pass = False
                continue

            match = "PASS" if csv_value == our_value else "MISMATCH"
            if match != "PASS":
                all_pass = False
            logger.info(
                f"  {year} {province}: CSV = {csv_value:>10,}  |  "
                f"Ours = {our_value:>10,}  |  {match}"
            )
            time.sleep(DELAY)

    return all_pass


def main():
    logger.info("Loading pipeline output...")
    long_path = Paths.output / "canada_african_immigrant_population_long.csv"
    our_data = pd.read_csv(long_path)

    pass_1 = check_canada_totals(our_data)
    pass_2 = spot_check_csv(our_data)

    if pass_1 and pass_2:
        logger.info("=== ALL CHECKS PASSED ===")
    else:
        logger.warning("=== SOME CHECKS FAILED – review above ===")


if __name__ == "__main__":
    main()
