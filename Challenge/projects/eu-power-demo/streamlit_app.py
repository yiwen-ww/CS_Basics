
import streamlit as st
import pandas as pd
import numpy as np
import io
import requests

# ------------------------------
# Config
# ------------------------------
st.set_page_config(page_title="EU Power Fundamentals – Streamlit Demo", layout="wide")
st.title("EU Power Fundamentals – Streamlit Demo")
st.caption("Data source: Open Power System Data (OPSD) – time_series (latest). This app auto-downloads public CSV from OPSD.")

# Countries commonly discussed on E.ON Desks
COUNTRY_CHOICES = ["DE", "FR", "GB", "NL", "BE", "ES", "IT", "PL", "SE", "NO", "DK"]

# OPSD 'latest' CSV (hourly, singleindex). If the link changes, edit here.
OPSD_LATEST_URL = "https://data.open-power-system-data.org/time_series/latest/time_series_60min_singleindex.csv"

@st.cache_data(show_spinner=True, ttl=60*30)
def load_opsd():
    # Download CSV into memory (streaming)
    resp = requests.get(OPSD_LATEST_URL, timeout=60)
    resp.raise_for_status()
    # Use BytesIO to avoid temp files
    buffers = io.BytesIO(resp.content)
    # Parse only necessary dtypes when possible
    df = pd.read_csv(buffers, low_memory=False)
    # Standard OPSD column name for the timestamp has historically been 'utc_timestamp'
    # Fall back to any column containing 'timestamp' if needed.
    ts_col = "utc_timestamp"
    if ts_col not in df.columns:
        candidates = [c for c in df.columns if "timestamp" in c.lower()]
        if len(candidates) == 0:
            raise ValueError("No timestamp column found in OPSD dataset.")
        ts_col = candidates[0]
    df[ts_col] = pd.to_datetime(df[ts_col], utc=True, errors="coerce")
    df = df.set_index(ts_col).sort_index()
    return df

@st.cache_data(show_spinner=False)
def list_signals(df, country):
    # Heuristics: search columns for a given country prefix and common keywords
    prefix = f"{country}_"
    cols = [c for c in df.columns if c.startswith(prefix)]
    # Group by themes
    load_cols   = [c for c in cols if "load" in c.lower() and "actual" in c.lower()]
    wind_cols   = [c for c in cols if "wind" in c.lower() and "generation" in c.lower() and "actual" in c.lower()]
    solar_cols  = [c for c in cols if "solar" in c.lower() and "generation" in c.lower() and "actual" in c.lower()]
    price_cols  = [c for c in cols if "day_ahead_price" in c.lower() or ("price" in c.lower() and "day" in c.lower())]

    forecast_cols = [c for c in cols if "forecast" in c.lower() and "load" in c.lower()]
    # Return buckets
    return {
        "load_actual": load_cols,
        "wind_actual": wind_cols,
        "solar_actual": solar_cols,
        "price_day_ahead": price_cols,
        "load_forecast": forecast_cols
    }

def subset_df(df, columns, start, end):
    # Safely slice dataframe
    sub = df.copy()
    if start is not None:
        sub = sub[sub.index >= pd.to_datetime(start)]
    if end is not None:
        sub = sub[sub.index <= pd.to_datetime(end)]
    existing = [c for c in columns if c in sub.columns]
    if not existing:
        return pd.DataFrame(index=sub.index)
    return sub[existing]

def zscore(s, win=30):
    return (s - s.rolling(win).mean()) / s.rolling(win).std(ddof=0)

# Sidebar Controls
st.sidebar.header("Controls")
country = st.sidebar.selectbox("Country (area code)", COUNTRY_CHOICES, index=0)
days_back = st.sidebar.slider("Lookback (days)", min_value=30, max_value=365*2, value=180, step=10)
end_date = pd.Timestamp.utcnow().normalize()
start_date = end_date - pd.Timedelta(days=days_back)

st.sidebar.markdown("**Strategy demo (on day-ahead price)**")
z_win = st.sidebar.slider("Z-score window (days)", 10, 90, 30, 5)
z_th = st.sidebar.slider("Signal threshold (σ)", 0.5, 3.0, 1.0, 0.1)
cost_bp = st.sidebar.slider("Round-trip cost (bps of price)", 0, 50, 10, 1)

# Load data
with st.spinner("Downloading OPSD 'latest' time series..."):
    try:
        df = load_opsd()
    except Exception as e:
        st.error(f"Failed to load OPSD data: {e}")
        st.stop()

buckets = list_signals(df, country)
st.subheader(f"Available signals for {country}")
st.write({k: len(v) for k, v in buckets.items()})

# Time-windowed views
st.markdown("### Load / Wind / Solar (Actuals)")
ldf = subset_df(df, buckets["load_actual"], start_date, end_date)
wdf = subset_df(df, buckets["wind_actual"], start_date, end_date)
sdf = subset_df(df, buckets["solar_actual"], start_date, end_date)

cols = st.columns(3)
with cols[0]:
    if not ldf.empty:
        st.line_chart(ldf, height=250, use_container_width=True)
    else:
        st.info("No 'load actual' series found for this area.")
with cols[1]:
    if not wdf.empty:
        st.line_chart(wdf, height=250, use_container_width=True)
    else:
        st.info("No 'wind generation actual' series found for this area.")
with cols[2]:
    if not sdf.empty:
        st.line_chart(sdf, height=250, use_container_width=True)
    else:
        st.info("No 'solar generation actual' series found for this area.")

# Forecast error if available
st.markdown("### Load Forecast Error (if forecast available)")
if buckets["load_forecast"] and buckets["load_actual"]:
    # Just pick first forecast and first actual for demo purposes
    lf = subset_df(df, [buckets["load_forecast"][0]], start_date, end_date)
    la = subset_df(df, [buckets["load_actual"][0]], start_date, end_date)
    if not lf.empty and not la.empty:
        fe = (la.iloc[:,0] - lf.iloc[:,0]).to_frame(name="load_forecast_error")
        st.line_chart(fe, height=250, use_container_width=True)
    else:
        st.info("No overlapping forecast/actual series to compute errors.")
else:
    st.info("No load forecast series found.")

# Price & simple z-score strategy
st.markdown("### Day-ahead Price & Simple Z-score Strategy (Demo)")
pdf = subset_df(df, buckets["price_day_ahead"], start_date, end_date)

if pdf.empty:
    st.warning("No day-ahead price series detected for this country in OPSD. Try another country (e.g., DE/FR/NL/BE/ES/IT/PL/SE/NO/DK).")
else:
    # Choose the first price column
    px_name = pdf.columns[0]
    px = pdf[px_name].rename("price")
    st.line_chart(px, height=260, use_container_width=True)

    z = zscore(px, win=z_win)
    long_sig = (z <= -z_th).astype(int)
    short_sig = (z >=  z_th).astype(int) * -1
    pos = (long_sig + short_sig).replace(0, np.nan).ffill().fillna(0)  # hold until exit/opposite
    # Simple returns: diff price (hourly) normalized by price level (to mimic % move)
    ret = px.pct_change().fillna(0.0)
    # Apply transaction cost on position flips
    flips = pos.diff().abs().fillna(0.0)
    round_trip_cost = (cost_bp / 10000.0) * flips  # bps cost applied on flips
    strat_ret = pos.shift(1).fillna(0) * ret - round_trip_cost
    equity = (1 + strat_ret).cumprod()

    # Show charts
    st.markdown("**Z-score vs Price**")
    st.line_chart(pd.concat([px.rename("price"), z.rename("zscore")], axis=1), height=260, use_container_width=True)

    st.markdown("**Cumulative Strategy Equity (unitless)**")
    st.line_chart(equity.rename("equity"), height=260, use_container_width=True)

    # KPIs
    total_return = equity.iloc[-1] - 1 if len(equity) else 0.0
    ann = 365*24  # hourly → approx annualization (not precise, demo only)
    ann_ret = (equity.iloc[-1] ** (ann / max(len(equity),1))) - 1 if len(equity) else 0.0
    vol = strat_ret.std() * np.sqrt(ann)
    sharpe = ann_ret / vol if vol > 0 else np.nan

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Return", f"{total_return*100:,.2f}%")
    k2.metric("Ann. Return (approx)", f"{ann_ret*100:,.2f}%")
    k3.metric("Ann. Vol (approx)", f"{vol*100:,.2f}%")
    k4.metric("Sharpe (approx)", f"{sharpe:,.2f}")

st.divider()
st.caption(
    "Notes: OPSD columns vary by country/version. The app searches heuristically for 'load_actual', 'wind generation actual', "
    "'solar generation actual', and 'day_ahead_price' columns by prefix (e.g., 'DE_'). "
    "If a series is missing, try another country or check OPSD docs. Strategy is an educational demo only."
)
