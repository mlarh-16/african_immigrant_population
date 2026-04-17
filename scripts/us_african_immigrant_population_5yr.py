"""Fetch African-born population by U.S. state using ACS 5-Year estimates.

Source:
    Census Bureau ACS 5-Year Estimates, table B05006.
    The 5-year estimates pool data over a 5-year window, giving larger
    sample sizes so that all states publish values (unlike the 1-year).

    Each dataset is labeled by its start year:
        e.g. the 2009 release covers 2005-2009 → labeled as 2005.

    The "Africa" total variable changed numbering across releases:
        2009-2021: B05006_091E  (except 2012: B05006_090E)
        2022-2023: B05006_095E

    Available releases: 2009-2023 (labeled as 2005-2019).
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

BASE_URL = "https://api.census.gov/data/{year}/acs/acs5"

# release_year → (period label, Africa variable)
# Non-overlapping 5-year windows only
RELEASES = {
    2009: ("2005-2009", "B05006_091E"),
    2014: ("2010-2014", "B05006_091E"),
    2019: ("2015-2019", "B05006_091E"),
    2023: ("2019-2023", "B05006_095E"),
}

DELAY_SECONDS = 2
MAX_RETRIES = 3
RETRY_WAIT = 10
TIMEOUT = 120


def fetch_release(release_year: int, start_year: str, variable: str) -> list[dict] | None:
    """Fetch Africa-born population for all states from a 5-year release."""
    url = BASE_URL.format(year=release_year)
    params = {
        "get": f"NAME,{variable}",
        "for": "state:*",
        "key": API_KEY,
    }

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, params=params, timeout=TIMEOUT)

            if resp.status_code == 204 or "not available" in resp.text.lower():
                logger.warning(f"  {start_year}: dataset not available (skipping)")
                return None

            resp.raise_for_status()
            data = resp.json()
            break
        except requests.RequestException as e:
            if attempt < MAX_RETRIES:
                logger.warning(
                    f"  {start_year}: attempt {attempt} failed, "
                    f"retrying in {RETRY_WAIT}s..."
                )
                time.sleep(RETRY_WAIT)
            else:
                logger.error(
                    f"  {start_year}: failed after {MAX_RETRIES} attempts – {e}"
                )
                return None

    header = data[0]
    rows = data[1:]

    results = []
    for row in rows:
        state_name = row[header.index("NAME")]
        raw_value = row[header.index(variable)]

        population = int(raw_value) if raw_value not in (None, "", "null") else None
        results.append(
            {"state": state_name, "period": start_year, "african_born_population": population}
        )

    return results


def main():
    """Fetch all releases, combine, and save as CSV (long + wide)."""
    logger.info("Starting U.S. African immigrant population pipeline (ACS 5-Year)")

    all_results = []

    for release_year, (start_year, variable) in RELEASES.items():
        year_data = fetch_release(release_year, start_year, variable)

        if year_data is None:
            logger.info(f"  {start_year}: skipped")
        else:
            nulls = sum(1 for r in year_data if r["african_born_population"] is None)
            logger.info(f"  {start_year} (ACS {release_year}): {len(year_data)} states, {nulls} nulls")
            all_results.extend(year_data)

        time.sleep(DELAY_SECONDS)

    df = pd.DataFrame(all_results)
    df = df.sort_values(["state", "period"]).reset_index(drop=True)

    # Long format
    long_path = Paths.output / "us_african_immigrant_population_5yr_long.csv"
    df.to_csv(long_path, index=False)
    logger.info(f"Saved long format → {long_path}")

    # Wide format
    wide = df.pivot(index="state", columns="period", values="african_born_population")
    wide.columns.name = None
    wide_path = Paths.output / "us_african_immigrant_population_5yr_wide.csv"
    wide.to_csv(wide_path)
    logger.info(f"Saved wide format → {wide_path}")

    logger.info("Done")


if __name__ == "__main__":
    main()
