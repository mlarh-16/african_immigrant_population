"""Fetch African-born population by Canadian province/territory.

Sources:
    2001 Census – Topic-based tabulation (PID 62124)
    2006 Census – Topic-based tabulation (PID 89425)
    2011 National Household Survey – Data table (PID 105411)
    2016 Census – Data table (PID 110525)
    2021 Census – Table 98-10-0307-01 (WDS API)
"""

import io
import re
import time
from urllib.parse import urlencode

import pandas as pd
import requests
from bs4 import BeautifulSoup

from config import Paths
from logger import logger

# StatsCan has SSL-revocation-check issues on Windows
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

SESSION = requests.Session()
SESSION.verify = False
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (research project)"})

DELAY_SECONDS = 2  # polite delay between requests
MAX_RETRIES = 3
RETRY_WAIT = 5  # seconds between retries


# ── Province GIDs for each census year (2001-2016) ───────────────────

YEAR_CONFIG = {
    2001: {
        "base_url": (
            "https://www12.statcan.gc.ca/english/census01/products"
            "/standard/themes/Rp-eng.cfm"
        ),
        "params": {
            "TABID": "2",
            "LANG": "E",
            "A": "R",
            "APATH": "3",
            "DETAIL": "0",
            "DIM": "0",
            "FL": "A",
            "FREE": "0",
            "GC": "01",
            "GL": "-1",
            "GK": "1",
            "GRP": "1",
            "O": "D",
            "PID": "62124",
            "PRID": "0",
            "PTYPE": "55430,53293,55440,55496,71090",
            "S": "0",
            "SHOWALL": "0",
            "SUB": "0",
            "Temporal": "2001",
            "THEME": "43",
            "VID": "0",
            "D1": "0",
            "D2": "0",
            "D3": "0",
            "D4": "0",
            "D5": "0",
            "D6": "0",
        },
        "gids": {
            "Newfoundland and Labrador": "431516",
            "Prince Edward Island": "431522",
            "Nova Scotia": "431525",
            "New Brunswick": "431531",
            "Quebec": "431540",
            "Ontario": "431571",
            "Manitoba": "431619",
            "Saskatchewan": "431624",
            "Alberta": "431633",
            "British Columbia": "431648",
            "Yukon": "431674",
            "Northwest Territories": "431676",
            "Nunavut": "431678",
        },
    },
    2006: {
        "base_url": (
            "https://www12.statcan.gc.ca/census-recensement/2006"
            "/dp-pd/tbt/Rp-eng.cfm"
        ),
        "params": {
            "TABID": "2",
            "LANG": "E",
            "A": "R",
            "APATH": "3",
            "DETAIL": "0",
            "DIM": "0",
            "FL": "A",
            "FREE": "0",
            "GC": "01",
            "GL": "-1",
            "GK": "1",
            "GRP": "1",
            "O": "D",
            "PID": "89425",
            "PRID": "0",
            "PTYPE": "88971,97154",
            "S": "0",
            "SHOWALL": "0",
            "SUB": "0",
            "Temporal": "2006",
            "THEME": "72",
            "VID": "0",
            "D1": "0",
            "D2": "0",
            "D3": "0",
            "D4": "0",
            "D5": "0",
            "D6": "0",
        },
        "gids": {
            "Newfoundland and Labrador": "837929",
            "Prince Edward Island": "837934",
            "Nova Scotia": "837937",
            "New Brunswick": "837943",
            "Quebec": "837953",
            "Ontario": "837983",
            "Manitoba": "838031",
            "Saskatchewan": "838036",
            "Alberta": "838045",
            "British Columbia": "838062",
            "Yukon": "838089",
            "Northwest Territories": "838091",
            "Nunavut": "838093",
        },
    },
    2011: {
        "base_url": (
            "https://www12.statcan.gc.ca/nhs-enm/2011"
            "/dp-pd/dt-td/Rp-eng.cfm"
        ),
        "params": {
            "TABID": "2",
            "LANG": "E",
            "A": "R",
            "APATH": "3",
            "DETAIL": "0",
            "DIM": "0",
            "FL": "A",
            "FREE": "0",
            "GC": "01",
            "GL": "-1",
            "GK": "1",
            "GRP": "0",
            "O": "D",
            "PID": "105411",
            "PRID": "0",
            "PTYPE": "105277",
            "S": "0",
            "SHOWALL": "0",
            "SUB": "0",
            "Temporal": "2013",
            "THEME": "95",
            "VID": "0",
            "D1": "0",
            "D2": "0",
            "D3": "0",
            "D4": "0",
            "D5": "0",
            "D6": "0",
        },
        "gids": {
            "Newfoundland and Labrador": "1118297",
            "Prince Edward Island": "1118298",
            "Nova Scotia": "1118299",
            "New Brunswick": "1118300",
            "Quebec": "1118301",
            "Ontario": "1118302",
            "Manitoba": "1118303",
            "Saskatchewan": "1118304",
            "Alberta": "1118305",
            "British Columbia": "1118306",
            "Yukon": "1118307",
            "Northwest Territories": "1118308",
            "Nunavut": "1118309",
        },
    },
    2016: {
        "base_url": (
            "https://www12.statcan.gc.ca/census-recensement/2016"
            "/dp-pd/dt-td/Rp-eng.cfm"
        ),
        "params": {
            "TABID": "2",
            "LANG": "E",
            "A": "R",
            "APATH": "3",
            "DETAIL": "0",
            "DIM": "0",
            "FL": "A",
            "FREE": "0",
            "GC": "01",
            "GL": "-1",
            "GK": "1",
            "GRP": "1",
            "O": "D",
            "PID": "110525",
            "PRID": "0",
            "PTYPE": "109445",
            "S": "0",
            "SHOWALL": "0",
            "SUB": "0",
            "Temporal": "2017",
            "THEME": "120",
            "VID": "0",
            "D1": "0",
            "D2": "0",
            "D3": "0",
            "D4": "0",
            "D5": "0",
            "D6": "0",
        },
        "gids": {
            "Newfoundland and Labrador": "1341680",
            "Prince Edward Island": "1341681",
            "Nova Scotia": "1341682",
            "New Brunswick": "1341683",
            "Quebec": "1341684",
            "Ontario": "1341685",
            "Manitoba": "1341686",
            "Saskatchewan": "1341687",
            "Alberta": "1341688",
            "British Columbia": "1341689",
            "Yukon": "1341690",
            "Northwest Territories": "1341691",
            "Nunavut": "1341692",
        },
    },
}

# ── 2021: WDS API configuration ─────────────────────────────────────

WDS_2021_URL = (
    "https://www150.statcan.gc.ca/t1/tbl1/en"
    "/dtl!downloadDbLoadingData-nonTraduit.action"
)

# Member IDs from table 98-10-0307-01 cube metadata
# Dimension order: Geography, Age, Gender, Place of birth, Immigrant status
PROVINCE_MEMBER_IDS_2021 = {
    "Newfoundland and Labrador": 2,
    "Prince Edward Island": 386,
    "Nova Scotia": 488,
    "New Brunswick": 602,
    "Quebec": 884,
    "Ontario": 2265,
    "Manitoba": 2892,
    "Saskatchewan": 3155,
    "Alberta": 4125,
    "British Columbia": 4568,
    "Yukon": 5349,
    "Northwest Territories": 5386,
    "Nunavut": 5434,
}
AFRICA_MEMBER_ID = 135  # "Africa" in Place of birth (290)


# ── Parsing ──────────────────────────────────────────────────────────


def _parse_africa_total(html: str) -> int | None:
    """Extract the Africa-born population from an HTML census table.

    Finds the row header whose text is exactly "Africa" and returns the
    numeric value from the first data column (total across all categories).
    """
    soup = BeautifulSoup(html, "lxml")

    for th in soup.find_all("th"):
        # Strip footnote markers (<sup> elements)
        for sup in th.find_all("sup"):
            sup.decompose()
        text = th.get_text(strip=True)

        if text == "Africa":
            # First <td> sibling holds the total
            td = th.find_next_sibling("td")
            if td is None:
                tr = th.find_parent("tr")
                if tr:
                    td = tr.find("td")

            if td:
                raw = td.get_text(strip=True).replace(",", "").replace("\xa0", "")
                if raw in ("x", "X", "...", "F", ""):
                    return None  # suppressed data
                try:
                    return int(raw)
                except ValueError:
                    logger.warning(f"Could not parse Africa value: '{raw}'")
                    return None

    logger.warning("Africa row not found in HTML table")
    return None


# ── Data fetching ────────────────────────────────────────────────────


def fetch_2001_to_2016() -> list[dict]:
    """Scrape HTML census tables for 2001, 2006, 2011, and 2016."""
    results = []

    for year, config in YEAR_CONFIG.items():
        logger.info(f"── {year} ──")

        for province, gid in config["gids"].items():
            params = {**config["params"], "GID": gid}

            value = None
            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    resp = SESSION.get(config["base_url"], params=params, timeout=60)
                    resp.raise_for_status()
                    value = _parse_africa_total(resp.text)
                    break
                except requests.RequestException as e:
                    if attempt < MAX_RETRIES:
                        logger.warning(
                            f"  {province}: attempt {attempt} failed, "
                            f"retrying in {RETRY_WAIT}s..."
                        )
                        time.sleep(RETRY_WAIT)
                    else:
                        logger.error(
                            f"  {province}: failed after {MAX_RETRIES} attempts – {e}"
                        )

            if value is not None:
                logger.info(f"  {province}: {value:,}")
            else:
                logger.warning(f"  {province}: no data")

            results.append(
                {"province": province, "year": year, "african_born_population": value}
            )

            time.sleep(DELAY_SECONDS)

    return results


def fetch_2021() -> list[dict]:
    """Fetch 2021 data from the StatsCan WDS API (table 98-10-0307-01)."""
    logger.info("── 2021 ──")

    geo_ids = list(PROVINCE_MEMBER_IDS_2021.values())
    selected = f"[{geo_ids},{[1]},{[1]},{[AFRICA_MEMBER_ID]},{[1]}]"

    params = {
        "pid": "9810030701",
        "latestN": "0",
        "startDate": "20210101",
        "endDate": "20210101",
        "csvLocale": "en",
        "selectedMembers": selected,
    }

    try:
        resp = SESSION.get(WDS_2021_URL, params=params, timeout=60)
        resp.raise_for_status()
    except requests.RequestException as e:
        logger.error(f"  2021 API request failed: {e}")
        return []

    df = pd.read_csv(io.StringIO(resp.text))

    results = []
    for _, row in df.iterrows():
        province = row["GEO"]
        value = row["VALUE"]

        population = int(value) if pd.notna(value) else None
        if population is not None:
            logger.info(f"  {province}: {population:,}")
        else:
            logger.warning(f"  {province}: no data")

        results.append(
            {"province": province, "year": 2021, "african_born_population": population}
        )

    return results


# ── Main pipeline ────────────────────────────────────────────────────


def main():
    """Fetch all years, combine, and save as CSV (long + wide)."""
    logger.info("Starting Canada African immigrant population pipeline")

    results = fetch_2001_to_2016()
    results.extend(fetch_2021())

    df = pd.DataFrame(results)
    df = df.sort_values(["province", "year"]).reset_index(drop=True)

    # Long format
    long_path = Paths.output / "canada_african_immigrant_population_long.csv"
    df.to_csv(long_path, index=False)
    logger.info(f"Saved long format → {long_path}")

    # Wide format
    wide = df.pivot(index="province", columns="year", values="african_born_population")
    wide.columns.name = None
    wide_path = Paths.output / "canada_african_immigrant_population_wide.csv"
    wide.to_csv(wide_path)
    logger.info(f"Saved wide format → {wide_path}")

    logger.info("Done")


if __name__ == "__main__":
    main()
