"""Airtel Network Usage dashboard (Streamlit + Plotly).

Every number shown comes from a SQL query run through q(). Pandas is only used to hand
SQL results to Plotly; no metric is calculated in Pandas.
Database: data/network.db (not committed, see README).
"""
import sqlite3
import sys
import textwrap
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from db_setup import ensure_database
from drag import inject_draggable_mascots

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "network.db"
RED, DARK_RED, GREY = "#E40000", "#7A0A12", "#9AA0A6"
INK, MUTED, GRID = "#111827", "#6B7280", "#EEF0F3"
FONT = "Inter, 'Segoe UI', system-ui, sans-serif"
MB_PER_TB = 1024 * 1024  # 1 TB = 1,024 GB; 1 GB = 1,024 MB
# Every row in usage_daily is one usage-day (one customer on one date with recorded usage).
U = "usage_daily u JOIN customers c ON c.customer_id = u.customer_id"
# Heights in px are set in code so each tab fits one laptop screen.
HDR_H, CARD_H = 58, 90
H_ROW1, H_ROW2 = 126, 158      # Overview charts
H_D1, H_D2 = 150, 100           # Detail charts

CHART_SPECS = {
    "c1": {"label": "Overview · Chart 1 (Heatmap)",       "h": H_ROW1, "w": 720,  "col": 2, "wrap": 90},
    "c2": {"label": "Overview · Chart 2 (Step area)",     "h": H_ROW1, "w": 360,  "col": 1, "wrap": 38},
    "c3": {"label": "Overview · Chart 3 (Lollipop)",      "h": H_ROW2, "w": 720,  "col": 2, "wrap": 95},
    "c4": {"label": "Overview · Chart 4 (Bar)",           "h": H_ROW2, "w": 360,  "col": 1, "wrap": 38},
    "d1": {"label": "Detail · Chart 1 (Bars + line)",     "h": H_D1,   "w": 720,  "col": 2, "wrap": 90},
    "d2": {"label": "Detail · Chart 2 (Bar)",             "h": H_D1,   "w": 360,  "col": 1, "wrap": 36},
    "d3": {"label": "Detail · Chart 3 (Horizontal bars)", "h": H_D2,   "w": 1100, "col": 3, "wrap": 170},
}

st.set_page_config(page_title="Airtel Network Usage", layout="wide")


def init_chart_sizes():
    for cid, spec in CHART_SPECS.items():
        st.session_state.setdefault(
            f"sz_{cid}", {"auto": True, "w": spec["w"], "h": spec["h"], "stack": False}
        )
    st.session_state.setdefault("plotly_editable", False)


def _sync_size_keys(cid: str):
    sz = st.session_state[f"sz_{cid}"]
    for pfx in ("pop", "sb"):
        for field, val in (
            ("auto", sz["auto"]), ("ws", sz["w"]), ("wn", sz["w"]),
            ("hs", sz["h"]), ("hn", sz["h"]), ("stk", sz["stack"]),
        ):
            k = f"{pfx}_{field}_{cid}"
            if k in st.session_state:
                st.session_state[k] = val


def _on_auto(cid: str, key: str):
    st.session_state[f"sz_{cid}"]["auto"] = bool(st.session_state[key])
    _sync_size_keys(cid)


def _on_w(cid: str, key: str):
    st.session_state[f"sz_{cid}"]["w"] = int(st.session_state[key])
    st.session_state[f"sz_{cid}"]["auto"] = False
    _sync_size_keys(cid)


def _on_h(cid: str, key: str):
    st.session_state[f"sz_{cid}"]["h"] = int(st.session_state[key])
    _sync_size_keys(cid)


def _on_stack(cid: str, key: str):
    st.session_state[f"sz_{cid}"]["stack"] = bool(st.session_state[key])
    _sync_size_keys(cid)


def _reset_chart(cid: str):
    spec = CHART_SPECS[cid]
    st.session_state[f"sz_{cid}"] = {"auto": True, "w": spec["w"], "h": spec["h"], "stack": False}
    _sync_size_keys(cid)


def _reset_all_charts():
    for cid in CHART_SPECS:
        _reset_chart(cid)


init_chart_sizes()


@st.cache_data(show_spinner=False)
def q(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Run one SQL query against the local database."""
    with sqlite3.connect(DB_PATH) as con:
        return pd.read_sql_query(sql, con, params=params)


def one(sql: str, params: tuple = ()):
    df = q(sql, params)
    return None if df.empty else df.iloc[0].to_dict()


@st.cache_resource(show_spinner="Preparing analytics database...")
def _get_db_path(default_path: str) -> str:
    return str(ensure_database(Path(default_path)))


DB_PATH = Path(_get_db_path(str(DB_PATH)))

if not DB_PATH.exists():
    st.error("Database not found at data/network.db. Follow the setup steps in the README.")
    st.stop()

# ------------------------------------------------------------------ styling
CSS = """
<style>
header[data-testid="stHeader"], footer {visibility:hidden; height:0;}
.stApp {background:#F3F4F6; font-family:__FONT__;}
.block-container {padding:0.4rem 1.2rem 0 1.2rem; max-width:100%;}
section[data-testid="stSidebar"] {background:linear-gradient(180deg,__DARK__,#3b0509);}
section[data-testid="stSidebar"] label p, section[data-testid="stSidebar"] .logo, section[data-testid="stSidebar"] .brand,
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"], section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {color:#fff !important;}
section[data-testid="stSidebar"] .block-container {padding-top:1rem;}
.logo {font-size:2.6rem !important; font-weight:800; letter-spacing:-1px; margin:0; line-height:1;}
.brand {font-size:.72rem; letter-spacing:.14em; opacity:.85; margin:2px 0 14px 0;}
.tip {font-size:.72rem; color:#fff; opacity:.85; border:1px dashed rgba(255,255,255,.45); border-radius:10px; padding:8px 10px; margin-top:14px;}
div[data-testid="stVerticalBlock"] {gap:0.4rem;}
/* tabs as pills */
.stTabs [data-baseweb="tab-list"] {gap:8px; border-bottom:none; margin-bottom:0;}
.stTabs [role="tab"] {height:30px; padding:0 18px; border-radius:16px !important; background:#fff !important;
    box-shadow:0 1px 2px rgba(16,24,40,.12);}
.stTabs [role="tab"][aria-selected="true"] {background:__RED__ !important;}
.stTabs [role="tab"][aria-selected="true"] p {color:#fff !important; font-weight:700;}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display:none;}
/* header */
.ttl {font-size:1.45rem; font-weight:800; color:__INK__; line-height:1.15; margin:0; padding-left:10px; border-left:4px solid __RED__;}
.rdr {font-size:.8rem; color:__MUTED__; margin:3px 0 0 14px;}
/* KPI cards */
.card {display:flex; gap:12px; align-items:center; background:#fff; border-radius:12px; padding:8px 14px;
    border:1px solid #E5E7EB; border-left:4px solid __RED__; box-shadow:0 1px 3px rgba(16,24,40,.08); height:80px; overflow:hidden; margin:2px 2px;}
.ico {flex:0 0 36px; height:36px; border-radius:10px; background:__RED__; display:flex; align-items:center; justify-content:center;}
.ico svg {width:19px; height:19px;}
.lbl {font-size:.72rem; color:__MUTED__; font-weight:700; line-height:1.15; white-space:nowrap;}
.val {font-size:1.35rem; font-weight:800; color:__INK__; line-height:1.2;}
.cap {font-size:.62rem; color:__MUTED__; line-height:1.15;}
.up {color:#15803d !important; font-weight:700;} .dn {color:#b91c1c !important; font-weight:700;}
.tag {font-size:.52rem; background:__DARK__; color:#fff; border-radius:6px; padding:1px 5px; margin-left:5px; letter-spacing:.03em; text-transform:none;}
/* chart panels */
div[data-testid="stVerticalBlockBorderWrapper"] {background:#fff; border:1px solid #E5E7EB !important; border-radius:12px;
    box-shadow:0 1px 3px rgba(16,24,40,.08); padding:2px 6px;}
.phead {display:flex; align-items:center; gap:6px; height:30px;}
.pill {background:__RED__; color:#fff; font-size:.62rem; font-weight:800; letter-spacing:.06em; border-radius:6px; padding:3px 8px; white-space:nowrap;}
.kind {color:__MUTED__; font-size:.62rem; font-weight:700; letter-spacing:.05em; text-transform:uppercase; white-space:nowrap;}
/* compact selectboxes */
div[data-testid="stSelectbox"] label {font-size:.7rem;}
[data-testid="stMain"] div[data-baseweb="select"] > div {min-height:28px !important; padding-top:0 !important; padding-bottom:0 !important;}
[data-testid="stMain"] div[data-baseweb="select"] * {font-size:.72rem !important;}
[data-testid="stMain"] [data-testid="stSelectbox"] {margin:0 !important;}
[data-testid="stMain"] [data-testid="stSelectbox"] > div {gap:0.15rem;}
[data-testid="stMain"] [data-testid="stSelectbox"] [role="group"] {height:30px !important; min-height:0 !important;}
[data-testid="stMain"] [data-testid="stSelectbox"] input, [data-testid="stMain"] [data-testid="stSelectbox"] button
    {height:28px !important; min-height:0 !important; font-size:.72rem !important;}
[data-testid="stMain"] [data-testid="stSelectbox"] [role="combobox"], [data-testid="stMain"] [data-testid="stSelectbox"] [role="group"] * {font-size:.72rem !important;}
/* compact size popover button in chart headers */
[data-testid="stMain"] [data-testid="stPopover"] button {
    height:28px !important; min-height:28px !important; padding:0 6px !important;
    font-size:.70rem !important; font-weight:600 !important; white-space:nowrap !important; border-radius:8px !important;
}
[data-testid="stMain"] [data-testid="stPopover"] button p {font-size:.70rem !important; white-space:nowrap !important;}
[data-testid="stPopoverBody"] {min-width:330px !important;}
[data-testid="stPopoverBody"] button[data-testid="stNumberInputStepDown"],
[data-testid="stPopoverBody"] button[data-testid="stNumberInputStepUp"],
section[data-testid="stSidebar"] button[data-testid="stNumberInputStepDown"],
section[data-testid="stSidebar"] button[data-testid="stNumberInputStepUp"] {display:none !important;}
section[data-testid="stSidebar"] [data-testid="stExpander"] summary,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary p,
section[data-testid="stSidebar"] [data-testid="stExpander"] summary svg {color:#fff !important; fill:currentColor;}
section[data-testid="stSidebar"] [data-testid="stButton"] button p {color:__INK__ !important;}
/* hidden zero-height component host */
[data-testid="stElementContainer"]:has(iframe[height="0"]), [data-testid="stElementContainer"]:has(iframe[height="1"]) {position:absolute; height:0; overflow:hidden;}
</style>
""".replace("__RED__", RED).replace("__DARK__", DARK_RED).replace("__INK__", INK) \
   .replace("__MUTED__", MUTED).replace("__FONT__", FONT)
st.markdown(CSS, unsafe_allow_html=True)

SVG = {
    "cal": '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>',
    "users": '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2"><circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-4 3-6 7-6s7 2 7 6"/><circle cx="17" cy="9" r="2.5"/><path d="M17 14c3 0 5 1.6 5 5"/></svg>',
    "db": '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2"><ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/></svg>',
    "test": '<svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2"><path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3"/></svg>',
}

# ------------------------------------------------------------------ filters
months = q("SELECT DISTINCT strftime('%Y-%m', usage_date) AS m FROM usage_daily ORDER BY m")["m"].tolist()
conn_opts = ["All"] + q("SELECT DISTINCT connection_type c FROM customers ORDER BY c")["c"].tolist()
grp_opts = ["All"] + q("SELECT DISTINCT ab_group g FROM customers ORDER BY g")["g"].tolist()
devices = q("SELECT DISTINCT device_type d FROM customers ORDER BY d")["d"].tolist()
ages = q("SELECT DISTINCT age_band a FROM customers ORDER BY a")["a"].tolist()
regions = q("SELECT DISTINCT region r FROM circles ORDER BY r")["r"].tolist()

# Each chart has its own filter, on top of the sidebar filters.
LOCAL = {
    "device": ("Device", devices, "c.device_type = ?"),
    "age": ("Age", ages, "c.age_band = ?"),
    "region": ("Region", regions, "c.circle_id IN (SELECT circle_id FROM circles WHERE region = ?)"),
    "month": ("Month", months, None),  # month condition depends on the table (see where())
}

def size_editor(cid: str, prefix: str):
    """Render width and height controls for one chart (synced between popover and sidebar)."""
    sz = st.session_state[f"sz_{cid}"]
    spec = CHART_SPECS[cid]
    k_auto = f"{prefix}_auto_{cid}"
    k_ws, k_wn = f"{prefix}_ws_{cid}", f"{prefix}_wn_{cid}"
    k_hs, k_hn = f"{prefix}_hs_{cid}", f"{prefix}_hn_{cid}"
    k_stk = f"{prefix}_stk_{cid}"
    st.session_state.setdefault(k_auto, sz["auto"])
    st.session_state.setdefault(k_ws, sz["w"])
    st.session_state.setdefault(k_wn, sz["w"])
    st.session_state.setdefault(k_hs, sz["h"])
    st.session_state.setdefault(k_hn, sz["h"])
    st.session_state.setdefault(k_stk, sz["stack"])

    w_lbl = "Auto" if sz["auto"] else f"{sz['w']} px"
    st.caption(f"Size: **{w_lbl} × {sz['h']} px**")

    c_a, c_s = st.columns(2)
    c_a.checkbox("Auto width", key=k_auto, on_change=_on_auto, args=(cid, k_auto))
    if spec["col"] < 3:
        c_s.checkbox("Own row", key=k_stk, on_change=_on_stack, args=(cid, k_stk),
                     help="Place this chart on its own row")

    w1, w2 = st.columns([1.45, 1], gap="small")
    w1.slider("Width (px)", 260, 1600, step=10, key=k_ws, on_change=_on_w, args=(cid, k_ws))
    w2.number_input("W", 260, 1600, step=10, key=k_wn, on_change=_on_w, args=(cid, k_wn), label_visibility="collapsed")

    h1, h2 = st.columns([1.45, 1], gap="small")
    h1.slider("Height (px)", 80, 900, step=10, key=k_hs, on_change=_on_h, args=(cid, k_hs))
    h2.number_input("H", 80, 900, step=10, key=k_hn, on_change=_on_h, args=(cid, k_hn), label_visibility="collapsed")

    st.button("Reset chart size", key=f"{prefix}_rst_{cid}", on_click=_reset_chart, args=(cid,), width="stretch")


with st.sidebar:
    st.markdown('<p class="logo">airtel</p><p class="brand">AIRTEL ANALYTICS</p>', unsafe_allow_html=True)
    sel_conn = st.selectbox("Connection type", conn_opts)
    sel_grp = st.selectbox("Experiment group", grp_opts)
    with st.expander("Edit chart sizes", expanded=False):
        sel_cid = st.selectbox("Chart", list(CHART_SPECS.keys()),
                               format_func=lambda cid: CHART_SPECS[cid]["label"], key="sb_chart_sel")
        size_editor(sel_cid, "sb")
        st.checkbox("Editable labels & annotations", key="plotly_editable",
                    help="Let you edit chart titles, axis labels, and annotations directly on the charts")
        st.button("Reset all chart sizes", key="sb_rst_all", on_click=_reset_all_charts, width="stretch")
    st.caption("Sidebar filters apply to every card and chart except cards tagged FIXED (they ignore filters). "
               "Each chart also has its own filter and ⤢ Size editor.")
    st.markdown('<div class="tip">Tip: drag the mascots anywhere on the page. '
                'Double-click a mascot to send it back.</div>', unsafe_allow_html=True)

g_conds, g_params = [], []
if sel_conn != "All":
    g_conds.append("c.connection_type = ?"); g_params.append(sel_conn)
if sel_grp != "All":
    g_conds.append("c.ab_group = ?"); g_params.append(sel_grp)
scope = (f"{sel_conn} connections" if sel_conn != "All" else "All connections") + " · " + \
        (f"Group {sel_grp}" if sel_grp != "All" else "Groups A+B")


def where(extra=()):
    """WHERE clause + params from the sidebar filters plus any extra (cond, [params]) pairs."""
    cs, ps = list(g_conds), list(g_params)
    for cond, prm in extra:
        cs.append(cond); ps += list(prm)
    return (("WHERE " + " AND ".join(cs)) if cs else ""), tuple(ps)


def chart_containers(cid_l: str, cid_r: str):
    """Return (left_container, right_container) respecting per-chart custom widths and row stacking."""
    sl, sr = st.session_state[f"sz_{cid_l}"], st.session_state[f"sz_{cid_r}"]
    wl = None if sl["auto"] else sl["w"]
    wr = None if sr["auto"] else sr["w"]
    stack = sl["stack"] or sr["stack"] or (
        (wl is not None and wr is not None and wl + wr > 1220)
        or (wl is not None and wr is None and wl > 900)
        or (wr is not None and wl is None and wr > 900)
    )
    if stack:
        return (
            st.container(border=True, width=wl or "stretch", key=f"box_{cid_l}"),
            st.container(border=True, width=wr or "stretch", key=f"box_{cid_r}"),
        )
    if wl is None and wr is None:
        cl, cr = st.columns([CHART_SPECS[cid_l]["col"], CHART_SPECS[cid_r]["col"]])
    elif wl is not None and wr is None:
        cl, cr = st.columns([wl, max(340, 1150 - wl)])
    elif wl is None and wr is not None:
        cl, cr = st.columns([max(340, 1150 - wr), wr])
    else:
        cl, cr = st.columns([wl, wr])
    return (
        cl.container(border=True, width=wl or "stretch", key=f"box_{cid_l}"),
        cr.container(border=True, width=wr or "stretch", key=f"box_{cid_r}"),
    )


def chart_head(cid, n, kind, dim, key, month_sql="strftime('%Y-%m', u.usage_date) = ?"):
    """Chart label (highlighted pill), filter dropdown, and ⤢ Size editor popover."""
    label, opts, cond = LOCAL[dim]
    sz = st.session_state[f"sz_{cid}"]
    is_custom = (not sz["auto"]) or (sz["h"] != CHART_SPECS[cid]["h"]) or sz["stack"]
    left, mid, right = st.columns([1.15, 1.05, 0.58], gap="small")
    left.markdown(f'<div class="phead"><span class="pill">CHART {n}</span><span class="kind">{kind}</span></div>',
                  unsafe_allow_html=True)
    choice = mid.selectbox(f"{label} filter (chart {n})", [f"{label}: All"] + [f"{label}: {o}" for o in opts],
                           key=key, label_visibility="collapsed")
    with right.popover("⤢ Size*" if is_custom else "⤢ Size", help="Edit chart width & height", width="stretch"):
        size_editor(cid, "pop")
    val = choice.split(": ", 1)[1]
    if val == "All":
        return []
    return [(cond or month_sql, [val])]


def header(title: str):
    with st.container(height=HDR_H, border=False):
        st.markdown(f'<p class="ttl">{title}</p><p class="rdr">This dashboard helps Network Capacity Planner '
                    "understand data demand, subscriber usage patterns and capacity-planning needs.</p>",
                    unsafe_allow_html=True)


def card(col, icon, label, value, caption, fixed=False, delta=None):
    tag = '<span class="tag">FIXED</span>' if fixed else ""
    dl = ""
    if delta is not None and pd.notna(delta):
        dl = f'<div class="cap {"up" if delta >= 0 else "dn"}">{"▲" if delta >= 0 else "▼"} {delta:+.1f}% vs last month</div>'
    elif delta is not None:
        dl = '<div class="cap">no earlier month in data</div>'
    with col.container(height=CARD_H, border=False):
        st.markdown(
            f'<div class="card"><div class="ico">{SVG[icon]}</div><div><div class="lbl">{label}{tag}</div>'
            f'<div class="val">{value}</div><div class="cap">{caption}</div>{dl}</div></div>', unsafe_allow_html=True)


_TITLE = [""]


def chart_title(text: str):
    """Remember the insight title; show() draws it inside the chart so nothing can cover it."""
    _TITLE[0] = text


def show(fig, cid, bottom=34):
    sz = st.session_state[f"sz_{cid}"]
    spec = CHART_SPECS[cid]
    eff_w = (1100 if sz["stack"] else spec["w"]) if sz["auto"] else sz["w"]
    wrap = max(22, int(round(spec["wrap"] * (eff_w / spec["w"]))))
    lines = textwrap.wrap(_TITLE[0], wrap) or [""]
    fig.update_layout(
        height=sz["h"], margin=dict(l=48, r=12, t=14 + 17 * len(lines), b=bottom), showlegend=False,
        paper_bgcolor="white", plot_bgcolor="white", font=dict(size=10, family=FONT, color=MUTED))
    fig.update_xaxes(gridcolor=GRID, linecolor="#D1D5DB", zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    fig.add_annotation(text="<b>" + "<br>".join(lines) + "</b>", xref="paper", yref="paper", x=0, y=1,
                       xanchor="left", yanchor="bottom", xshift=-40, yshift=6, showarrow=False, align="left",
                       font=dict(size=12.5, color=INK, family=FONT))
    editable = bool(st.session_state.get("plotly_editable", False))
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": editable, "editable": editable})


def no_data():
    st.caption(_TITLE[0] + " — no data for this filter selection.")


def validated(metric: str):
    try:
        return one("SELECT value, p_value, direction, note FROM validated_results WHERE metric = ?", (metric,))
    except Exception:
        return None


tab_over, tab_det = st.tabs(["Overview", "Detail"])

# ================================================================== OVERVIEW
with tab_over:
    header("Network Usage Overview")
    c1, c2, c3 = st.columns(3)

    ud = one("SELECT COUNT(*) AS n, COUNT(DISTINCT customer_id) AS subs FROM usage_daily")
    card(c1, "db", "Total usage-days (all data)", f"{int(ud['n']):,}",
         f"One usage-day = one customer on one date with recorded usage ({int(ud['subs']):,} customers).", fixed=True)

    t3 = validated("T3")
    if t3:
        pval = t3["p_value"]
        p_txt = f"p = {pval:.2e}" if pval < 0.0001 else f"p = {pval:.4f}"
        stat_txt = f" (t = {t3['value']:.2f})" if t3.get("value") is not None else ""
        card(c2, "test", "T3 test result", f"{p_txt}{stat_txt}",
             f"Direction: {t3['direction']}. Association, not proof of cause. A p-value is not effect size.", fixed=True)
    else:
        card(c2, "test", "T3 test result", "Not loaded", "Add the validated 'T3' row to validated_results (see README).", fixed=True)

    W0, P0 = where()
    k = one(f"""SELECT SUM(c.total_data_mb) * 1.0 / NULLIF(SUM(c.usage_days), 0) AS per_ud,
                       SUM(c.total_data_mb) * 1.0 / NULLIF(SUM(c.observed_days), 0) AS per_cd,
                       SUM(c.usage_days) AS ud, SUM(c.observed_days) AS cd
                FROM customer_features c {W0}""", P0)
    if k and k["ud"]:
        card(c3, "users", "Data per usage-day | per calendar day", f"{k['per_ud']:,.0f} MB | {k['per_cd']:,.0f} MB",
             f"MB ÷ {int(k['ud']):,} usage-days | MB ÷ {int(k['cd']):,} observed customer-days. {scope}.")
    else:
        card(c3, "users", "Data per usage-day | per calendar day", "n/a", "No rows for this filter.")

    box_c1, box_c2 = chart_containers("c1", "c2")
    with box_c1:
        W, P = where(chart_head("c1", 1, "Heatmap", "device", "f_c1"))
        hero = q(f"""SELECT strftime('%Y-%m', u.usage_date) AS month, c.ab_group AS grp,
                            SUM(u.data_mb) * 1.0 / COUNT(*) AS mb, COUNT(*) AS days
                     FROM {U} {W} GROUP BY month, grp ORDER BY month, grp""", P)
        gap = one(f"""WITH m AS (SELECT strftime('%Y-%m', u.usage_date) AS month, c.ab_group g,
                             SUM(u.data_mb)*1.0/COUNT(*) v FROM {U} {W} GROUP BY 1,2)
                      SELECT a.month, 100.0*(b.v-a.v)/a.v AS pct FROM m a JOIN m b ON a.month=b.month
                      WHERE a.g='A' AND b.g='B' ORDER BY a.month DESC LIMIT 1""", P)
        chart_title(f"Group B carried {gap['pct']:+.1f}% data per usage-day vs Group A in {gap['month']}"
                    if gap else "Data per usage-day by month and group")
        if hero.empty:
            no_data()
        else:
            pv = hero.pivot(index="grp", columns="month", values="mb")
            ct = hero.pivot(index="grp", columns="month", values="days")
            text = [[f"{pv.loc[g, m]:,.0f} MB<br>{int(ct.loc[g, m]):,} days" for m in pv.columns] for g in pv.index]
            fig = go.Figure(go.Heatmap(z=pv.values, x=pv.columns, y=[f"Group {g}" for g in pv.index], text=text,
                                       texttemplate="%{text}", textfont=dict(size=9), colorscale=[[0, "#FBD5D5"], [1, DARK_RED]],
                                       showscale=False))
            fig.update_xaxes(title="Month (YYYY-MM)", type="category"); fig.update_yaxes(title="")
            show(fig, "c1")
    with box_c2:
        W, P = where(chart_head("c2", 2, "Step area", "age", "f_c2"))
        subs = q(f"""SELECT strftime('%Y-%m', u.usage_date) AS month, COUNT(DISTINCT u.customer_id) AS subs
                     FROM {U} {W} GROUP BY month ORDER BY month""", P)
        peak = one(f"""SELECT strftime('%Y-%m', u.usage_date) AS month, COUNT(DISTINCT u.customer_id) AS subs
                       FROM {U} {W} GROUP BY month ORDER BY subs DESC LIMIT 1""", P)
        chart_title(f"Peak: {int(peak['subs']):,} subscribers in {peak['month']}" if peak else "Active subscribers")
        if subs.empty:
            no_data()
        else:
            fig = go.Figure(go.Scatter(x=subs["month"], y=subs["subs"], mode="lines+markers",
                                       line=dict(color=RED, shape="hv", width=2), fill="tozeroy",
                                       fillcolor="rgba(228,0,0,.10)"))
            fig.update_xaxes(title="Month", type="category", tickangle=0, tickfont=dict(size=8))
            fig.update_yaxes(title="Active subscribers", rangemode="tozero")
            show(fig, "c2")

    box_c3, box_c4 = chart_containers("c3", "c4")
    with box_c3:
        W, P = where(chart_head("c3", 3, "Lollipop", "month", "f_c3", month_sql="m.month = ?"))
        util = q(f"""SELECT p.plan_name, 100.0 * SUM(m.total_mb) / NULLIF(SUM(p.monthly_gb * 1024.0), 0) AS util_pct,
                            COUNT(DISTINCT m.customer_id) AS subs
                     FROM v_usage_month m JOIN customers c ON c.customer_id = m.customer_id
                     JOIN v_plans_clean p ON p.plan_id = c.current_plan_id
                     {W} GROUP BY p.plan_name ORDER BY util_pct""", P)
        chart_title(f"Plans use {util.iloc[0]['util_pct']:.0f}–{util.iloc[-1]['util_pct']:.0f}% of allowance; "
                    f"highest is {util.iloc[-1]['plan_name']}" if not util.empty else "Allowance utilisation by plan")
        if util.empty:
            no_data()
        else:
            small = util["subs"] < 100  # rates withheld for plans under 100 subscribers
            fig = go.Figure()
            for _, r in util.iterrows():
                if r["subs"] >= 100:
                    fig.add_shape(type="line", y0=0, y1=r["util_pct"], x0=r["plan_name"], x1=r["plan_name"],
                                  line=dict(color=RED, width=1.5))
            fig.add_trace(go.Scatter(
                y=util["util_pct"].where(~small), x=util["plan_name"], mode="markers+text",
                marker=dict(color=RED, size=7), textfont=dict(size=8), textposition="top center",
                text=[f"{u:.1f}%<br>n={int(n):,}" if not s_ else f"n={int(n):,}<br><100: withheld"
                      for u, n, s_ in zip(util["util_pct"], util["subs"], small)]))
            fig.add_hline(y=100, line_dash="dash", line_color=GREY, annotation_text="100% = full allowance",
                          annotation_font_size=9, annotation_position="top left")
            fig.update_yaxes(title="Utilisation (%)", range=[0, 118])
            fig.update_xaxes(title="", type="category", tickangle=-30, tickfont=dict(size=8))
            show(fig, "c3", bottom=68)
    with box_c4:
        W, P = where(chart_head("c4", 4, "Bar", "region", "f_c4"))
        DOW = """CASE strftime('%w', u.usage_date) WHEN '0' THEN 'Sun' WHEN '1' THEN 'Mon' WHEN '2' THEN 'Tue'
                 WHEN '3' THEN 'Wed' WHEN '4' THEN 'Thu' WHEN '5' THEN 'Fri' ELSE 'Sat' END"""
        wk = q(f"""SELECT {DOW} AS dow, strftime('%w', u.usage_date) AS k, SUM(u.data_mb)*1.0/COUNT(*) AS mb
                   FROM {U} {W} GROUP BY k ORDER BY k""", P)
        top = one(f"""SELECT {DOW} AS dow, SUM(u.data_mb)*1.0/COUNT(*) AS mb FROM {U} {W}
                      GROUP BY strftime('%w', u.usage_date) ORDER BY mb DESC LIMIT 1""", P)
        chart_title(f"{top['dow']} busiest: {top['mb']:,.0f} MB per usage-day" if top
                    else "Data per usage-day by weekday")
        if wk.empty:
            no_data()
        else:
            fig = go.Figure(go.Bar(x=wk["dow"], y=wk["mb"], marker_color=RED,
                                   text=[f"{v:,.0f}" for v in wk["mb"]], textposition="inside",
                                   textfont=dict(color="white", size=9)))
            fig.update_xaxes(title="Weekday")
            fig.update_yaxes(title="MB per usage-day", range=[0, float(wk["mb"].max()) * 1.2])
            show(fig, "c4")

# ================================================================== DETAIL
with tab_det:
    hdr_slot = st.container()
    sel_col, d1, d2, d3 = st.columns(4)
    with sel_col, st.container(border=True):
        month = st.selectbox("📅 Select month", months, index=len(months) - 1, key="month_sel")
    with hdr_slot:
        header(f"Monthly Network Detail – {month}")
    month_cond = ("strftime('%Y-%m', u.usage_date) = ?", [month])

    Wk, Pk = where()
    and_g = (" AND " + " AND ".join(g_conds)) if g_conds else ""
    kd = one(f"""WITH s AS (SELECT strftime('%Y-%m', u.usage_date) AS m, COUNT(DISTINCT u.customer_id) AS subs,
                        SUM(u.data_mb) / {MB_PER_TB}.0 AS tb, SUM(u.data_mb) * 1.0 / COUNT(*) AS mbud, COUNT(*) AS days
                 FROM {U} WHERE strftime('%Y-%m', u.usage_date) IN (?, strftime('%Y-%m', date(? || '-01', '-1 month'))){and_g}
                 GROUP BY m)
               SELECT a.subs, a.tb, a.mbud, a.days,
                      100.0 * (a.subs - b.subs) / b.subs AS d_subs, 100.0 * (a.tb - b.tb) / b.tb AS d_tb,
                      100.0 * (a.mbud - b.mbud) / b.mbud AS d_mbud
               FROM s a LEFT JOIN s b ON b.m = strftime('%Y-%m', date(a.m || '-01', '-1 month'))
               WHERE a.m = ?""", (month, month) + tuple(g_params) + (month,))
    ok = bool(kd and kd["days"])
    card(d1, "users", f"Active subscribers · {month}", f"{int(kd['subs']):,}" if ok else "n/a",
         f"Active = 1+ usage-day in the month. {scope}.", delta=kd["d_subs"] if ok else None)
    card(d2, "db", f"Total data carried · {month}", f"{kd['tb']:,.2f} TB" if ok else "n/a",
         "TB = MB ÷ 1,024 ÷ 1,024 (1 TB = 1,024 GB).", delta=kd["d_tb"] if ok else None)
    card(d3, "db", "Data per usage-day", f"{kd['mbud'] / 1024:,.2f} GB" if ok else "n/a",
         f"{kd['mbud']:,.0f} MB ÷ {int(kd['days']):,} usage-days (not per calendar day)." if ok else "No rows.",
         delta=kd["d_mbud"] if ok else None)

    box_d1, box_d2 = chart_containers("d1", "d2")
    with box_d1:
        W, P = where([month_cond] + chart_head("d1", 1, "Bars + line", "device", "f_d1"))
        daily = q(f"""SELECT u.usage_date AS day, SUM(u.data_mb) / {MB_PER_TB}.0 AS tb
                      FROM {U} {W} GROUP BY day ORDER BY day""", P)
        avg = one(f"""SELECT AVG(tb) AS avg_tb,
                             (SELECT day FROM (SELECT u.usage_date AS day, SUM(u.data_mb) AS s FROM {U} {W}
                                               GROUP BY day ORDER BY s DESC LIMIT 1)) AS peak_day
                      FROM (SELECT SUM(u.data_mb) / {MB_PER_TB}.0 AS tb FROM {U} {W} GROUP BY u.usage_date)""", P + P)
        chart_title(f"Daily network load in {month} averaged {avg['avg_tb']:.2f} TB/day, peaking on {avg['peak_day']}"
                    if avg and avg["peak_day"] else f"Daily network load in {month}")
        if daily.empty:
            no_data()
        else:
            fig = go.Figure()
            fig.add_bar(x=daily["day"], y=daily["tb"], marker_color=RED)
            fig.add_scatter(x=daily["day"], y=daily["tb"], mode="lines", line=dict(color=DARK_RED, width=1.5))
            fig.add_hline(y=avg["avg_tb"], line_dash="dash", line_color=DARK_RED)
            fig.add_annotation(xref="paper", x=1, y=avg["avg_tb"], yanchor="bottom", xanchor="right", showarrow=False,
                               text=f"{avg['avg_tb']:.2f} TB average (mean of daily totals)", bgcolor=DARK_RED,
                               font=dict(color="white", size=9))
            fig.update_xaxes(title="Date", tickformat="%d %b")
            fig.update_yaxes(title="Data carried (TB per day)", rangemode="tozero")
            show(fig, "d1")
    with box_d2:
        W, P = where([month_cond] + chart_head("d2", 2, "Bar", "age", "f_d2"))
        ab = q(f"""SELECT c.ab_group AS grp, COUNT(DISTINCT u.customer_id) AS subs, COUNT(*) AS days,
                          CASE WHEN COUNT(DISTINCT u.customer_id) < 100 THEN NULL
                               ELSE SUM(u.data_mb)*1.0/COUNT(*) END AS mb
                   FROM {U} {W} GROUP BY grp ORDER BY grp""", P)
        gp = one(f"""WITH m AS (SELECT c.ab_group g, SUM(u.data_mb)*1.0/COUNT(*) v FROM {U} {W} GROUP BY 1)
                     SELECT 100.0*(b.v-a.v)/a.v AS pct FROM m a, m b WHERE a.g='A' AND b.g='B'""", P)
        chart_title(f"Group B carried {gp['pct']:+.1f}% data per usage-day vs Group A in {month}" if gp
                    else f"Data per usage-day by group in {month}")
        if ab.empty:
            no_data()
        else:
            fig = go.Figure(go.Bar(
                x=[f"Group {g}" for g in ab["grp"]], y=ab["mb"].fillna(0), marker_color=[RED, DARK_RED][:len(ab)],
                text=[f"{m:,.0f} MB<br>({int(d):,} usage-days · {int(n):,} subs)" if pd.notna(m)
                      else f"{int(n):,} subs (<100: rate withheld)" for m, d, n in zip(ab["mb"], ab["days"], ab["subs"])],
                textposition="outside", textfont=dict(size=9)))
            fig.update_xaxes(title="")
            fig.update_yaxes(title="MB per usage-day",
                             range=[0, float(ab["mb"].max() if ab["mb"].notna().any() else 1) * 1.4])
            show(fig, "d2")

    sz_d3 = st.session_state["sz_d3"]
    with st.container(border=True, width=(None if sz_d3["auto"] else sz_d3["w"]) or "stretch", key="box_d3"):
        W, P = where([month_cond] + chart_head("d3", 3, "Horizontal bars", "region", "f_d3"))
        dev = q(f"""SELECT c.device_type, SUM(u.data_mb) / 1024.0 / COUNT(*) AS gb_ud,
                           COUNT(DISTINCT u.customer_id) AS subs,
                           100.0 * SUM(u.data_mb) / (SELECT SUM(u.data_mb) FROM {U} {W}) AS share
                    FROM {U} {W} GROUP BY c.device_type ORDER BY share DESC""", P + P)
        if dev.empty:
            chart_title("Device comparison")
            no_data()
        else:
            t0 = dev.iloc[0]
            tail = f" ({t0['gb_ud']:.2f} GB vs {dev.iloc[1]['gb_ud']:.2f} GB/usage-day on {dev.iloc[1]['device_type']}s)" \
                if len(dev) > 1 else f" ({t0['gb_ud']:.2f} GB/usage-day)"
            chart_title(f"{t0['device_type']}s drive {t0['share']:.1f}% of {month} data volume{tail}")
            fig = go.Figure(go.Bar(
                x=dev["gb_ud"], y=[f"{d}s ({int(n):,} Active)" for d, n in zip(dev["device_type"], dev["subs"])],
                orientation="h", marker_color=[RED, DARK_RED, "#F26B6B"][:len(dev)] if len(dev) <= 3 else RED,
                text=[f"{g:.2f} GB/usage-day" if n >= 100 else f"n={int(n):,} (<100: rate withheld)"
                      for g, n in zip(dev["gb_ud"], dev["subs"])], textposition="outside", textfont=dict(size=9)))
            fig.update_xaxes(title="", range=[0, float(dev["gb_ud"].max()) * 1.3])
            fig.update_yaxes(title="", autorange="reversed")
            fig.update_layout(bargap=0.3)
            show(fig, "d3", bottom=22)

inject_draggable_mascots()
