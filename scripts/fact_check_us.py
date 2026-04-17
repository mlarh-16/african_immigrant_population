"""Fact-check the U.S. pipeline results.

Cross-validation:
    1. Fetch the national Africa total (for=us:*) for each year and compare
       against the sum of all states from our output.
    2. Spot-check a few states by fetching them individually (for=state:XX).
"""

import os
import time

import pandas as pd
import requests

from config import Paths
from logger import logger

API_KEY = os.getenv("CENSUS_API_KEY")
if not API_KEY:
    raise ValueError("CENSUS_API_KEY is not set.")

BASE_URL = "https://api.census.gov/data/{year}/acs/acs1"
TIMEOUT = 120
DELAY = 2

# Import the year-to-variable mapping from the main script
from us_african_immigrant_population import AFRICA_VARIABLE

# Spot-check these states (FIPS codes)
SPOT_CHECKS = {
    "California": "06",
    "New York": "36",
    "Texas": "48",
    "Kansas": "20",
    "Alaska": "02",
    "Wyoming": "56",
    "Vermont": "50",
}


def api_call(year: int, geo: str) -> list | None:
    """Make a single Census API call. Returns parsed JSON or None."""
    variable = AFRICA_VARIABLE.get(year)
    if variable is None:
        return None
    url = BASE_URL.format(year=year)
    params = {
        "get": f"NAME,{variable}",
        "for": geo,
        "key": API_KEY,
    }
    try:
        resp = requests.get(url, params=params, timeout=TIMEOUT)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException:
        return None


def check_national_totals(our_data: pd.DataFrame):
    """Compare sum of states against national-level API totals."""
    logger.info("=== Check 1: State sums vs. national totals ===")
    all_pass = True
    years = sorted(our_data["year"].unique())

    for year in years:
        data = api_call(year, "us:*")
        if data is None:
            logger.warning(f"  {year}: national total not available")
            continue

        header = data[0]
        variable = AFRICA_VARIABLE[year]
        national_total = int(data[1][header.index(variable)])
        state_sum = our_data.loc[our_data["year"] == year, "african_born_population"].sum()

        diff = state_sum - national_total
        match = "PASS" if abs(diff) == 0 else f"DIFF {diff:+,}"
        if diff != 0:
            all_pass = False
        logger.info(
            f"  {year}: National = {national_total:>10,}  |  "
            f"State sum = {state_sum:>10,}  |  {match}"
        )
        time.sleep(DELAY)

    return all_pass


def spot_check_states(our_data: pd.DataFrame):
    """Spot-check individual states via single-state API calls."""
    logger.info("=== Check 2: Spot-checks (CA, NY, TX) ===")
    all_pass = True

    # Pick 3 sample years spread across the range
    years = sorted(our_data["year"].unique())
    sample_years = [years[0], years[len(years) // 2], years[-1]]

    for year in sample_years:
        for state_name, fips in SPOT_CHECKS.items():
            data = api_call(year, f"state:{fips}")
            if data is None:
                logger.warning(f"  {year} {state_name}: API call failed")
                all_pass = False
                continue

            header = data[0]
            variable = AFRICA_VARIABLE[year]
            raw_api = data[1][header.index(variable)]
            api_value = int(raw_api) if raw_api not in (None, "", "null") else None

            our_row = our_data.loc[
                (our_data["year"] == year) & (our_data["state"] == state_name),
                "african_born_population",
            ]
            our_value = our_row.iloc[0] if len(our_row) > 0 else None
            our_value = None if pd.isna(our_value) else int(our_value)

            match = "PASS" if api_value == our_value else "MISMATCH"
            if match != "PASS":
                all_pass = False

            api_str = f"{api_value:>10,}" if api_value is not None else "      null"
            our_str = f"{our_value:>10,}" if our_value is not None else "      null"
            logger.info(
                f"  {year} {state_name}: API = {api_str}  |  "
                f"Ours = {our_str}  |  {match}"
            )
            time.sleep(DELAY)

    return all_pass


def main():
    logger.info("Loading pipeline output...")
    long_path = Paths.output / "us_african_immigrant_population_long.csv"
    our_data = pd.read_csv(long_path)

    pass_1 = check_national_totals(our_data)
    pass_2 = spot_check_states(our_data)

    if pass_1 and pass_2:
        logger.info("=== ALL CHECKS PASSED ===")
    else:
        logger.warning("=== SOME CHECKS FAILED – review above ===")


if __name__ == "__main__":
    main()
