# Runway Tracker ( Vibe Coded )

Runway Tracker is a Streamlit app for modeling startup cash runway across multiple companies. It lets you track recurring monthly spend, one-time spend, cash on hand, and runway targets, then visualize funding gaps with charts and export data to CSV.

## Features

- Multi-company management with persistent storage
- Company financial setup:
  - Cash on hand
  - Target runway (months)
- Spending input:
  - Recurring spend items (monthly cost)
  - One-time spend items
  - Delayed start for each expense: `after n months` (where `n` starts at `0`)
  - Custom categories with stable, persisted colors
- Runway metrics:
  - Monthly burn
  - Total one-time costs
  - Cash required for target runway
  - Additional cash needed
  - Estimated current runway (months)
- Visual analysis with Plotly:
  - Pie and bar charts by category
  - Top recurring spend items
  - Cash-required runway curve
- CSV export of combined recurring + one-time spend data

## Tech Stack

- Python 3.13+
- Streamlit
- Pandas
- Plotly
- SQLite (local file: `runway_analysis.db`)

## Installation

### Option 1: Using `uv` (recommended)

```bash
uv sync
```

### Option 2: Using `pip`

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -U pip
pip install streamlit pandas plotly
```

## Run the App

```bash
streamlit run main.py
```

Then open the local Streamlit URL shown in your terminal (usually `http://localhost:8501`).

## How It Works

1. Add a company from the sidebar.
2. Set cash on hand and target runway months.
3. Add spend categories.
4. Add recurring and/or one-time spend items.
5. Review runway metrics and visual analysis.
6. Export company spend data as CSV.

All data is persisted in SQLite, so entries remain available after app restarts.

## Key Calculations

- Recurring item total for a runway horizon `H`: `monthly_cost * max(H - start_after_months, 0)`
- One-time item total for runway horizon `H`: included only when `start_after_months < H`
- `required_for_target = delayed_recurring_total + delayed_one_time_total`
- `additional_needed = max(required_for_target - cash_on_hand, 0)`
- `current_runway_months`: simulated month-by-month using delayed one-time and recurring starts

## Project Structure

```text
.
|-- main.py               # Streamlit app
|-- pyproject.toml        # Project metadata + dependencies
|-- uv.lock               # Locked dependency graph (uv)
|-- runway_analysis.db    # SQLite database file (created/used by app)
`-- README.md
```

## Notes

- The app initializes required SQLite tables automatically on startup.
- Category names are unique per company.
- Category colors are deterministic and persisted, so charts stay visually consistent.
- 100% vibe coded.
