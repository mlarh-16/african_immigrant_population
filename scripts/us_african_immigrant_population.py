"""Fetch African-born population by U.S. state.

Source:
    Census Bureau ACS 1-Year Estimates, table B05006.
    The "Africa" total variable changed numbering across years:
        2005-2008: B05006_067E
        2009-2021: B05006_091E  (except 2012: B05006_090E)
        2022-2024: B05006_095E

    Available years: 2005-2019, 2021-2024 (2020 skipped due to COVID).
"""

import os
import time

import pandas as pd
import requests

from config import Paths
from logger import logger

API_KEY = os.getenv("CENSUS_API_KEY")
if not API_KEY:
    raise ValueError(
        "CENSUS_API_KEY is not set. "
        "Get one at https://api.census.gov/data/key_signup.html"
    )

BASE_URL = "https://api.census.gov/data/{year}/acs/acs1"
YEARS = list(range(2005, 2025))

# The Africa total variable shifted as the Census Bureau added countries to B05006
AFRICA_VARIABLE = {
    2005: "B05006_067E",
    2006: "B05006_067E",
    2007: "B05006_067E",
    2008: "B05006_067E",
    2009: "B05006_091E",
    2010: "B05006_091E",
    2011: "B05006_091E",
    2012: "B05006_090E",
    2013: "B05006_091E",
    2014: "B05006_091E",
    2015: "B05006_091E",
    2016: "B05006_091E",
    2017: "B05006_091E",
    2018: "B05006_091E",
    2019: "B05006_091E",
    2021: "B05006_091E",
    2022: "B05006_095E",
    2023: "B05006_095E",
    2024: "B05006_095E",
}

DELAY_SECONDS = 2
MAX_RETRIES = 3
RETRY_WAIT = 10
TIMEOUT = 120


def fetch_year(year: int) -> list[dict] | None:
    """Fetch Africa-born population for all states in a given year."""
    variable = AFRICA_VARIABLE.get(year)
    if variable is None:
        logger.warning(f"  {year}: no known Africa variable (skipping)")
        return None

    url = BASE_URL.format(year=year)
    params = {
        "get": f"NAME,{variable}",
        "for": "state:*",
        "key": API_KEY,
    }

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, params=params, timeout=TIMEOUT)

            if resp.status_code == 204 or "not available" in resp.text.lower():
                logger.warning(f"  {year}: dataset not available (skipping)")
                return None

            resp.raise_for_status()
            data = resp.json()
            break
        except requests.RequestException as e:
            if attempt < MAX_RETRIES:
                logger.warning(
                    f"  {year}: attempt {attempt} failed, retrying in {RETRY_WAIT}s..."
                )
                time.sleep(RETRY_WAIT)
            else:
                logger.error(f"  {year}: failed after {MAX_RETRIES} attempts – {e}")
                return None

    # First row is the header: ["NAME", "<variable>", "state"]
    header = data[0]
    rows = data[1:]

    results = []
    for row in rows:
        state_name = row[header.index("NAME")]
        raw_value = row[header.index(variable)]

        population = int(raw_value) if raw_value not in (None, "", "null") else None
        results.append(
            {"state": state_name, "year": year, "african_born_population": population}
        )

    return results


def main():
    """Fetch all years, combine, and save as CSV (long + wide)."""
    logger.info("Starting U.S. African immigrant population pipeline")

    all_results = []

    for year in YEARS:
        year_data = fetch_year(year)

        if year_data is None:
            logger.info(f"  {year}: skipped")
        else:
            logger.info(f"  {year}: {len(year_data)} states fetched")
            all_results.extend(year_data)

        time.sleep(DELAY_SECONDS)

    df = pd.DataFrame(all_results)
    df = df.sort_values(["state", "year"]).reset_index(drop=True)

    # Long format
    long_path = Paths.output / "us_african_immigrant_population_long.csv"
    df.to_csv(long_path, index=False)
    logger.info(f"Saved long format → {long_path}")

    # Wide format
    wide = df.pivot(index="state", columns="year", values="african_born_population")
    wide.columns.name = None
    wide_path = Paths.output / "us_african_immigrant_population_wide.csv"
    wide.to_csv(wide_path)
    logger.info(f"Saved wide format → {wide_path}")

    logger.info("Done")


if __name__ == "__main__":
    main()
