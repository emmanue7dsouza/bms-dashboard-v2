import os
import pandas as pd
import numpy as np
import streamlit as st
import altair as alt
from dotenv import load_dotenv

# Optional OpenAI insights
OPENAI_AVAILABLE = True
try:
    from openai import OpenAI
except Exception:
    OPENAI_AVAILABLE = False

st.set_page_config(page_title="BMS Dashboard v2", layout="wide")
load_dotenv()

SHEET_URL = os.getenv("SHEET_URL", "").strip()
WORKSHEET_NAME = os.getenv("WORKSHEET_NAME", "Data")
REFRESH_SECS = int(os.getenv("REFRESH_SECS", "15"))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()

st.markdown("""
<style>
div[data-testid="stMetric"] {
  background: #0f172a11;
  border: 1px solid #1f2937;
  padding: 12px;
  border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)

st.title("📊 BMS Live Dashboard — v2")
st.caption("Google Sheets → Streamlit. Auto-refreshing KPIs, charts, and filters.")

# Sheets auth
import gspread
from google.oauth2.service_account import Credentials

def ensure_service_account_file():
    if os.path.exists("service_account.json"):
        return True
    try:
        from streamlit.runtime.secrets import secrets
        if "service_account_json" in secrets:
            with open("service_account.json", "w", encoding="utf-8") as f:
                f.write(secrets["service_account_json"])
            return True
    except Exception:
        pass
    return False

if not ensure_service_account_file():
    st.error("Missing service_account.json. Place your Google service account key next to this app, "
             "or add `service_account_json` in Streamlit secrets.")
    st.stop()

if not SHEET_URL:
    st.error("SHEET_URL is not set. Put it in your .env (local) or Secrets (Cloud).")
    st.stop()

scopes = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]
creds = Credentials.from_service_account_file("service_account.json", scopes=scopes)
gc = gspread.authorize(creds)

try:
    sh = gc.open_by_url(SHEET_URL)
    ws = sh.worksheet(WORKSHEET_NAME)
except Exception as e:
    st.error(f"Could not open the Google Sheet/worksheet: {e}")
    st.stop()

@st.cache_data(ttl=5)
def load_df():
    data = ws.get_all_records()
    df = pd.DataFrame(data)
    df.columns = [c.strip() for c in df.columns]

    for c in ["Start Date","Update Date"]:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")
    if "Month" in df.columns:
        mp = pd.to_datetime(df["Month"], errors="coerce")
        if mp.notna().mean() > 0.5:
            df["Month"] = mp.dt.to_period("M").astype(str)

    for c in ["Sign Ups","FTD","Deposit","Trading Vol","Rev"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    def sdiv(a,b):
        with np.errstate(divide='ignore', invalid='ignore'):
            return np.where((b==0) | pd.isna(b), np.nan, a/b)

    if all(c in df.columns for c in ["FTD","Sign Ups"]):
        df["FTD Conversion"] = sdiv(df["FTD"], df["Sign Ups"])
    if all(c in df.columns for c in ["Rev","Sign Ups"]):
        df["ARPU"] = sdiv(df["Rev"], df["Sign Ups"])
    if all(c in df.columns for c in ["Rev","FTD"]):
        df["Rev/FTD"] = sdiv(df["Rev"], df["FTD"])
    if all(c in df.columns for c in ["Deposit","FTD"]):
        df["Avg Deposit/FTD"] = sdiv(df["Deposit"], df["FTD"])
    if all(c in df.columns for c in ["Rev","Trading Vol"]):
        df["Take Rate"] = sdiv(df["Rev"], df["Trading Vol"])

    return df

df = load_df()
if df.empty:
    st.warning("The worksheet is empty. Add rows to the sheet to see charts.")
    st.stop()

# Filters
st.sidebar.header("Filters")
refresh = st.sidebar.slider("Auto-refresh (seconds)", 5, 120, REFRESH_SECS, 5)

def multiselect_all(label, s):
    vals = sorted([v for v in s.dropna().unique().tolist()])
    return st.sidebar.multiselect(label, vals, default=vals)

sel_month = multiselect_all("Month", df["Month"].astype(str)) if "Month" in df.columns else None
sel_exch  = multiselect_all("Exchange", df["Exchange"]) if "Exchange" in df.columns else None
sel_host  = multiselect_all("Host", df["Host"]) if "Host" in df.columns else None
sel_runby = multiselect_all("Run by", df["Run by"]) if "Run by" in df.columns else None
sel_help  = multiselect_all("Data Help - Exch/School", df["Data Help - Exch/School"]) if "Data Help - Exch/School" in df.columns else None
sel_type  = multiselect_all("Show/Prod/School", df["Show/Prod/School"]) if "Show/Prod/School" in df.columns else None

fdf = df.copy()
if sel_month is not None: fdf = fdf[fdf["Month"].astype(str).isin(sel_month)]
if sel_exch is not None:  fdf = fdf[fdf["Exchange"].isin(sel_exch)]
if sel_host is not None:  fdf = fdf[fdf["Host"].isin(sel_host)]
if sel_runby is not None: fdf = fdf[fdf["Run by"].isin(sel_runby)]
if sel_help is not None:  fdf = fdf[fdf["Data Help - Exch/School"].isin(sel_help)]
if sel_type is not None:  fdf = fdf[fdf["Show/Prod/School"].isin(sel_type)]

# KPIs
def fmt_int(x): return "-" if pd.isna(x) else f"{x:,.0f}"
def fmt_pct(x): return "-" if pd.isna(x) else f"{x:.1%}"

tot_su = fdf["Sign Ups"].sum() if "Sign Ups" in fdf else np.nan
tot_ftd = fdf["FTD"].sum() if "FTD" in fdf else np.nan
tot_dep = fdf["Deposit"].sum() if "Deposit" in fdf else np.nan
tot_vol = fdf["Trading Vol"].sum() if "Trading Vol" in fdf else np.nan
tot_rev = fdf["Rev"].sum() if "Rev" in fdf else np.nan
conv = (tot_ftd / tot_su) if pd.notna(tot_su) and tot_su != 0 else np.nan

a,b,c,d,e,f = st.columns(6)
a.metric("Sign Ups", fmt_int(tot_su))
b.metric("FTD", fmt_int(tot_ftd))
c.metric("Deposit", fmt_int(tot_dep))
d.metric("Trading Vol", fmt_int(tot_vol))
e.metric("Rev", fmt_int(tot_rev))
f.metric("FTD Conversion", fmt_pct(conv))

# Trend
st.subheader("Trend")
time_opts = []
if "Month" in fdf.columns: time_opts.append("Month")
for t in ["Start Date","Update Date"]:
    if t in fdf.columns: time_opts.append(t)

if time_opts:
    tsel = st.selectbox("Time axis", time_opts, index=0)
    msel = st.selectbox("Metric", [c for c in ["Sign Ups","FTD","Deposit","Trading Vol","Rev"] if c in fdf.columns], index=0)
    tdata = fdf[[tsel, msel]].dropna()
    if tsel == "Month":
        tdata = tdata.sort_values(by=tsel)
        xenc = alt.X(f"{tsel}:O", title="Month")
    else:
        tdata = tdata.sort_values(by=tsel)
        xenc = alt.X(f"{tsel}:T", title=tsel)
    line = alt.Chart(tdata).mark_line(point=True).encode(
        x=xenc, y=alt.Y(f"{msel}:Q", title=msel), tooltip=[tsel, msel]
    ).properties(height=360)
    st.altair_chart(line, use_container_width=True)
else:
    st.info("No time axis available.")

# Conversion by Exchange & Revenue share
c1, c2 = st.columns(2)
if all(c in fdf.columns for c in ["Exchange","Sign Ups","FTD"]):
    conv_by_ex = (
        fdf.groupby("Exchange")[["Sign Ups","FTD"]].sum()
        .assign(Conversion=lambda d: d["FTD"]/d["Sign Ups"].replace({0:np.nan}))
        .reset_index()
    )
    bar = alt.Chart(conv_by_ex).mark_bar().encode(
        x=alt.X("Exchange:N", sort='-y'),
        y=alt.Y("Conversion:Q", axis=alt.Axis(format="%")),
        tooltip=["Exchange","Sign Ups","FTD",alt.Tooltip("Conversion:Q", format=".1%")]
    ).properties(title="FTD Conversion by Exchange", height=320)
    c1.altair_chart(bar, use_container_width=True)

if all(c in fdf.columns for c in ["Exchange","Rev"]):
    rev_share = fdf.groupby("Exchange", dropna=False)["Rev"].sum().reset_index()
    total = rev_share["Rev"].sum()
    if total > 0:
        rev_share["Share"] = rev_share["Rev"]/total
        pie = alt.Chart(rev_share).mark_arc().encode(
            theta="Share:Q",
            color="Exchange:N",
            tooltip=["Exchange", alt.Tooltip("Rev:Q", format=",.0f"), alt.Tooltip("Share:Q", format=".1%")]
        ).properties(title="Revenue Share by Exchange", height=320)
        c2.altair_chart(pie, use_container_width=True)

# Leaderboards
st.subheader("Leaderboards")
l1, l2 = st.columns(2)

def leaderboard(group_col):
    keep = ["Sign Ups","FTD","Deposit","Trading Vol","Rev"]
    present = [c for c in keep if c in fdf.columns]
    if group_col in fdf.columns and present:
        g = (fdf.groupby(group_col, dropna=False)[present].sum()
             .sort_values(by="Rev" if "Rev" in present else present[-1], ascending=False))
        return g.head(15)
    return pd.DataFrame()

with l1:
    st.markdown("**Top Exchanges (by Rev)**")
    st.dataframe(leaderboard("Exchange"))
with l2:
    st.markdown("**Top Hosts (by Rev)**")
    st.dataframe(leaderboard("Host"))

# Pivot
if "Month" in fdf.columns and "Exchange" in fdf.columns and "Rev" in fdf.columns:
    st.subheader("Month × Exchange (Rev)")
    piv = fdf.pivot_table(index="Month", columns="Exchange", values="Rev", aggfunc="sum").fillna(0)
    st.dataframe(piv.style.format("{:,.0f}"), use_container_width=True)

# AI Insights
if OPENAI_API_KEY and OPENAI_AVAILABLE:
    try:
        client = OpenAI(api_key=OPENAI_API_KEY)
        sample = fdf.tail(80).to_csv(index=False)
        prompt = (
            "You are a data analyst for a crypto media company. Using the CSV, provide 5 concise insights "
            "on trends, conversion, exchange concentration, host performance, and take rate changes. "
            "Audience is non-technical. Keep it tight and actionable.\n\nCSV:\n" + sample
        )
        with st.expander("AI Insights (ChatGPT)"):
            with st.spinner("Analyzing..."):
                resp = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2,
                    max_tokens=220,
                )
                st.markdown(resp.choices[0].message.content.strip())
    except Exception as e:
        st.caption(f"(AI insights unavailable: {e})")
else:
    st.caption("Set OPENAI_API_KEY to enable AI insights.")

# Raw + Export
st.subheader("Raw Data")
st.dataframe(fdf, use_container_width=True)
csv = fdf.to_csv(index=False).encode("utf-8")
st.download_button("Download filtered CSV", csv, "bms_filtered.csv", "text/csv")

# Refresh
st.experimental_rerun() if refresh else None
