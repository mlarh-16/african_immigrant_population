# Migration Data Project

This is a project to gather data on African immigrant population in the U.S. and Canada.

The aim is to be able to get a time series visualization of that population's evolution through time for each state, or province. In other words, the evolution of African immigrant population for Idaho, Quebec and so on.

## Data Sources and Methodology

### Canada -- Statistics Canada Census

- **Source**: Statistics Canada census/NHS topic-based tabulations (2001-2016) and WDS API (2021)
- **Variable**: "Africa" row in place-of-birth tables (total foreign-born from Africa)
- **Coverage**: All 13 provinces and territories, census years 2001, 2006, 2011, 2016, 2021
- **Note**: 2011 data comes from the National Household Survey (NHS), not the long-form census

| Census Year | Data Source | Table/PID |
|---|---|---|
| 2001 | Census topic-based tabulation | PID 62124 |
| 2006 | Census topic-based tabulation | PID 89425 |
| 2011 | NHS data table | PID 105411 |
| 2016 | Census data table | PID 110525 |
| 2021 | Table 98-10-0307-01 (WDS API) | PID 9810030701 |

### United States -- Census Bureau ACS

Two datasets are produced:

**ACS 1-Year Estimates** (annual, 2005-2024 excluding 2020):
- **Source**: Census Bureau ACS 1-Year API, table B05006
- **Variable**: Total foreign-born from Africa (estimate only). The variable number changed over time:
  - 2005-2008: B05006_067E
  - 2009-2021: B05006_091E (except 2012: B05006_090E)
  - 2022-2024: B05006_095E
- **Limitation**: ~22-26 states return null each year due to small sample sizes. The national total is higher than the sum of states because suppressed state-level values are still included in the national computation.

**ACS 5-Year Estimates** (non-overlapping periods):
- **Source**: Census Bureau ACS 5-Year API, table B05006
- **Periods**: 2005-2009, 2010-2014, 2015-2019, 2019-2023
- **Advantage**: All 50 states + DC have data (no nulls). Only Puerto Rico is missing after the first period.
- **Note**: The last two periods share 2019 because the 2024 5-year release is not yet available.

## Links

### United States

- ACS 1-year API overview: https://www.census.gov/data/developers/data-sets/acs-1year.html
- ACS 5-year API overview: https://www.census.gov/data/developers/data-sets/acs-5year.html
- B05006 group variables (2024): https://api.census.gov/data/2024/acs/acs1/groups/B05006.html
- API key signup: https://api.census.gov/data/key_signup.html

### Canada

- Census Datasets portal: https://www12.statcan.gc.ca/datasets/index-eng.cfm
- 2021 table 98-10-0307-01: https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810030701
- Web Data Service guide: https://www.statcan.gc.ca/en/developers/wds/user-guide
- Previous censuses hub: https://www12.statcan.gc.ca/census-recensement/pc-eng.cfm

## Fact-Checking Notes

- **Canada**: Province sums vs. Canada totals differ by 5-15 due to StatsCan rounding each value to the nearest 5 independently. Individual province spot-checks (via CSV download) match exactly.
- **U.S. 1-Year**: State sums are 3-8% below national totals due to suppressed state-level values. Individual state spot-checks match exactly.
- **U.S. 5-Year**: Full state coverage eliminates the suppression issue.
