# Airtel Telecom Analytics: Network Usage Dashboard

**Domain:** C, Network Usage (Class A, Group 3)
**Intended reader:** Network Capacity Planner
**Decision supported:** understand data demand, subscriber usage patterns and capacity-planning needs.

> Data line: all figures come from `data/network.db` (local, not committed) through SQL queries in `dashboard/app.py`.

## Setup
```bash
git clone <your-repo-url> && cd airtel-network-dashboard
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```
Place your validated SQLite database at `data/network.db` (it is git-ignored). The dashboard reads these tables and views:

| Object | Used for |
|---|---|
| `usage_daily` | one row = one usage-day (customer_id, usage_date, data_mb) |
| `customers` | connection_type, ab_group, device_type, current_plan_id |
| `customer_features` | usage_days, observed_days, total_data_mb per customer (card 3) |
| `v_usage_month` | monthly usage per customer (allowance utilisation) |
| `v_plans_clean` | monthly_gb allowance per plan |
| `validated_results` (optional) | row `T3` with value, p_value, direction, note for the T3 card |

Create the optional T3 table with your validated numbers from the analysis (never guess them):
```sql
CREATE TABLE validated_results (metric TEXT, value REAL, p_value REAL, direction TEXT, note TEXT);
INSERT INTO validated_results VALUES ('T3', NULL, <your p-value>, '<your direction, e.g. B > A, one-tailed>', '<test name>');
```
Until that row exists, the T3 card shows "Not loaded".

## Run
```bash
streamlit run dashboard/app.py
```

## Draggable mascots
The six mascots (three per tab) are draggable anywhere on the page using GSAP Draggable and InertiaPlugin, vendored in `dashboard/assets/js/` so no internet is needed. Positions are remembered in the browser; double-click a mascot to send it back. Code: `dashboard/drag.py`.

## Filters and selector
- **Connection type** and **Experiment group** (All / A / B) in the sidebar update every card, chart and title, except cards tagged FIXED.
- **Each chart has its own filter** (device, age band, region or month) in its header, next to its CHART label. Chart filters narrow that chart on top of the sidebar filters.
- **Select month** (Detail tab) updates the Detail cards and charts and is shown in every Detail title.

## Tabs
- **Overview:** 3 cards, then 4 charts: heatmap (hero), step-area, lollipop, weekday bars.
- **Detail:** month selector + 3 cards (with change vs previous month), then 3 charts: daily load bars, group comparison bars, device bars.

## Metric definitions
See `reports/Metric_Definitions.xlsx` (11 metrics, 9 fields). Key points: data per usage-day and data per calendar day use different denominators and are never mixed; 1 TB = 1,024 GB; groups under 100 subscribers show counts, not rates.

## Fixed cards, caveats, limitations
- Total usage-days (SQL on `usage_daily`) and the T3 card are FIXED and ignore filters.
- T3 shows the validated p-value and direction only; no causal claim.
- Active subscriber (at least one usage-day in the month) and allowance utilisation (monthly MB ÷ plan monthly_gb) should be confirmed against your validated analysis.

## Structure
```
dashboard/app.py          entry point (all queries via q())
dashboard/drag.py         draggable mascots (GSAP)
dashboard/assets/         mascot images and vendored GSAP files (assets/js)
reports/                  Metric_Definitions.xlsx (add sketches here)
data/                     database goes here (git-ignored)
requirements.txt
```

## Third-party code
GSAP (gsap.min.js, Draggable.min.js, InertiaPlugin.min.js) is used under the GSAP standard licence (https://gsap.com/standard-license).
