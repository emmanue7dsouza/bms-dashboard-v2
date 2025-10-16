
# BMS Live Dashboard — v2 (Google Sheets → Streamlit)

Upgraded dashboard tailored for your schema with better KPIs, cleaner UI, and Streamlit Cloud-friendly secrets.

## Columns expected
- Month, Start Date, Update Date
- Exchange, Link ref, Host
- Sign Ups, FTD, Deposit, Trading Vol, Rev
- Data Help - Exch/School, Show/Prod/School, Run by

## Features
- KPI header (totals + conversion, ARPU, Rev/FTD, Avg Deposit/FTD, Take Rate)
- Trend chart (Month or Start/Update Date)
- Conversion by Exchange & Revenue share pie
- Leaderboards (Exchange, Host)
- Pivot: Month × Exchange (Rev)
- Filters for Month/Exchange/Host/Run by/Type/Help
- Raw data & CSV download
- **Secrets handling**: works locally with `service_account.json` and on Streamlit Cloud with `service_account_json` in secrets

## Local quick start
1) Put `service_account.json` here and share your Sheet with that service-account email.
2) Copy `.env.example` to `.env` and fill `SHEET_URL` (and optional `OPENAI_API_KEY`).
3) Install and run:
```bash
python -m venv .venv
# Windows
.\.venv\Scripts\activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Streamlit Cloud deploy
- Push to GitHub → Deploy from GitHub
- In **Settings → Secrets** paste:
```
SHEET_URL="https://..."
WORKSHEET_NAME="Data"
REFRESH_SECS="15"
OPENAI_API_KEY=""
service_account_json = """
{ ...paste entire Google service account JSON... }
"""
```
- Access Control: require email sign-in + allowlist.
