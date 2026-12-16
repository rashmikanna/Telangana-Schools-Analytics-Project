"""Visual identity: page CSS, Plotly template, colour scales, cards, KPI tiles and chart helpers.

Colour carries meaning:
- WARM ramp (light -> dark orange-red): higher is worse (shortfall, single-teacher, risk)
- COOL ramp (light -> dark blue): higher is better (infrastructure)
- DRIVER colours: one fixed hue per risk factor, identical on every page (validated categorical palette)
- GOOD / CRITICAL: present / missing, always paired with an icon or label
"""
from __future__ import annotations
import json, os
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# Colour schemes: flat colours, no gradients or glows. TS_THEME picks one (used to compare schemes); the app uses "C".
SCHEMES = {
    "A": dict(brand="#1d3557", soft="#e8edf5", accent="#e9a23b", accent_ink="#3b2604", page="#f2f4f7", surface="#ffffff",
              rule="#e1e5ec", head_text="#d6e0ee"),                                   # navy and marigold
    "B": dict(brand="#0f4c5c", soft="#e2eef0", accent="#d9a441", accent_ink="#3a2a05", page="#eef3f2", surface="#ffffff",
              rule="#dbe5e5", head_text="#cfe3e7"),                                   # deep teal and mustard
    "C": dict(brand="#24292f", soft="#eceef1", accent="#2f6fb3", accent_ink="#ffffff", page="#ffffff", surface="#f8f9fa",
              rule="#e3e5e8", head_text="#cfd3d9"),                                   # charcoal and blue
}
SCHEME = SCHEMES.get(os.environ.get("TS_THEME", "C"), SCHEMES["C"])
BRAND, BRAND_SOFT, ACCENT, ACCENT_INK = SCHEME["brand"], SCHEME["soft"], SCHEME["accent"], SCHEME["accent_ink"]
INK, INK_SOFT, RULE, SURFACE, PAGE = "#111827", "#475467", SCHEME["rule"], SCHEME["surface"], SCHEME["page"]
NEUTRAL_BAR = "#d9dceb"          # only for genuinely empty / no-data marks
BETTER = "#58b48f"               # "fine" / better than average / low risk (checked against coral and peach for colour blindness)
MID = "#e5a93c"                  # middle band in traffic-light scales
BELOW_NEUTRAL = "#cfc8fa"        # below average on descriptive (neither good nor bad) measures
GOOD, CRITICAL, AMBER = "#5cb87e", "#ec7f7f", "#e5a93c"
WARM = ["#fff1e7", "#fdd5b8", "#f9b58c", "#f29466", "#e47549", "#c75a35"]
COOL = ["#e6efff", "#c3d6fb", "#9cbcf6", "#7aa3ef", "#5b8def", "#3f6fd1"]
CATEGORICAL = ["#5b8def", "#f28b5b", "#3cbf9b", "#e5a93c", "#e889b3", "#5aa86e", "#8b7cf0", "#e86d6d"]
DRIVER_COLORS = dict(zip(["teacher_shortfall", "single_teacher", "infrastructure", "girls_toilet",
                          "pupil_teacher", "classroom_repair", "crowding", "learning"], CATEGORICAL))
TIER_COLORS = {"High": "#e47549", "Medium": "#f9c4a2", "Low": "#58b48f"}
TONES = {  # icon colour, chip background
    "brand": (BRAND, BRAND_SOFT), "blue": ("#2563eb", "#e8f0fe"), "teal": ("#0f9488", "#e3f6f3"),
    "red": ("#c53030", "#fdecec"), "amber": ("#b45309", "#fff4e0"), "green": ("#15803d", "#e7f6ec"),
}

ICONS = {
    "school": '<path d="M3 21h18"/><path d="M5 21V9l7-5 7 5v12"/><path d="M10 21v-5h4v5"/><path d="M10 11h4"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "teacher": '<circle cx="12" cy="7" r="4"/><path d="M5 21a7 7 0 0 1 14 0"/>',
    "alert": '<circle cx="12" cy="12" r="10"/><path d="M12 8v4"/><path d="M12 16h.01"/>',
    "user-x": '<circle cx="9" cy="7" r="4"/><path d="M2 21v-2a4 4 0 0 1 4-4h6a4 4 0 0 1 4 4v2"/><path d="m17 8 5 5"/><path d="m22 8-5 5"/>',
    "trend": '<path d="M22 17 13.5 8.5l-5 5L2 7"/><path d="M16 17h6v-6"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "warn": '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/>',
    "chat": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M8 9h8"/><path d="M8 13h5"/>',
    "ruler": '<path d="M3 3v18h18"/><path d="M7 16v-3"/><path d="M11 16v-6"/><path d="M15 16v-9"/><path d="M19 16v-4"/>',
}

def inr(n, decimals: int = 0) -> str:
    """Indian digit grouping: 6529072 -> 65,29,072."""
    neg = n < 0; n = abs(float(n))
    whole, frac = f"{n:.{decimals}f}".split(".") if decimals else (f"{n:.0f}", "")
    head, tail = whole[:-3], whole[-3:]
    while len(head) > 2:
        tail = head[-2:] + "," + tail; head = head[:-2]
    out = (head + "," + tail) if head else tail
    return ("-" if neg else "") + out + (("." + frac) if frac else "")

def compact(n) -> str:
    """Lakhs and crores: 6529072 -> '65.29 lakh', 12000000 -> '1.2 crore'."""
    n = float(n)
    if n >= 1e7: return f"{n/1e7:.2f}".rstrip("0").rstrip(".") + " crore"
    if n >= 1e5: return f"{n/1e5:.2f}".rstrip("0").rstrip(".") + " lakh"
    return inr(n)

def num(v, fmt: str) -> str:
    """Format a value with a Python format spec, but use Indian grouping wherever thousands separators are asked for."""
    if "," in fmt:
        d = int(fmt.split(".")[1][0]) if "." in fmt else 0
        return inr(v, d)
    return f"{v:{fmt}}"

BRAND_MARK = f"""<svg width="64" height="64" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg">
  <rect width="64" height="64" rx="16" fill="{BRAND}"/>
  <path d="M12 27 L32 12 L52 27" fill="none" stroke="#ffffff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>
  <rect x="17" y="38" width="7" height="12" rx="2.5" fill="#ffffff" opacity=".75"/>
  <rect x="28.5" y="33" width="7" height="17" rx="2.5" fill="#ffffff"/>
  <rect x="40" y="28" width="7" height="22" rx="2.5" fill="{ACCENT}"/>
</svg>"""

def icon(name: str, colour: str, size: int = 22) -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{colour}" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')

CSS = f"""
<style>
:root {{ --head: 'Plus Jakarta Sans', 'Segoe UI', sans-serif; }}
html, body, p, li, label, input, button, textarea {{ font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif !important; }}
p, li {{ color: #1f2937; font-weight: 500; }}
.block-container {{ padding-top: 2.6rem; padding-bottom: 2rem; max-width: 1320px; }}
h1, h2, h3, h4 {{ font-family: var(--head) !important; color: {INK} !important; letter-spacing: -0.005em; }}
h1, h2, h3 {{ font-weight: 800 !important; letter-spacing: -0.02em !important; }}

/* sidebar */
[data-testid="stSidebar"] {{ background: {SURFACE}; border-right: 1px solid {RULE}; }}
[data-testid="stSidebarHeader"] {{ padding: 1.1rem .6rem 1rem 1rem; gap: 6px; margin-bottom: .6rem; border-bottom: 1px solid {RULE}; }}
[data-testid="stSidebarLogo"], [data-testid="stLogo"] {{ height: 46px !important; max-width: 205px !important; }}
.brand {{ padding: 0 .4rem 1rem; border-bottom: 1px solid {RULE}; margin-bottom: .6rem; }}
.brand b {{ font-family: var(--head); font-size: 1.55rem; color: {BRAND}; display: block; line-height: 1.1; }}
.brand span {{ color: {INK_SOFT}; font-size: .92rem; }}
[data-testid="stSidebarNav"] {{ padding-top: .4rem; }}
[data-testid="stSidebar"] {{ min-width: 300px !important; max-width: 300px !important; }}
[data-testid="stSidebarNavLink"] {{ border-radius: 14px; padding: .7rem .85rem !important; margin: 5px 0; gap: .9rem; min-height: 58px; }}
[data-testid="stSidebarNavLink"] p, [data-testid="stSidebarNavLink"] span {{ font-size: 1.22rem !important; font-weight: 700; color: #111827; line-height: 1.3; }}
[data-testid="stSidebarNavLink"]:hover {{ background: {BRAND_SOFT}; }}
[data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"] {{ font-size: 1.45rem !important; min-width: 44px !important; width: 44px !important;
    height: 44px !important; line-height: 44px !important; border-radius: 10px; display: inline-flex !important; align-items: center;
    justify-content: center; text-align: center; overflow: visible; }}
[data-testid="stSidebarNavLink"] > span:first-child, [data-testid="stSidebarNavLink"] > span:first-child > span {{ width: 44px; min-width: 44px; height: 44px; display:inline-flex; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{ background: {BRAND_SOFT}; box-shadow: inset 3px 0 0 {BRAND}; }}
[data-testid="stSidebarNavLink"][aria-current="page"] p, [data-testid="stSidebarNavLink"][aria-current="page"] span:not([data-testid="stIconMaterial"]) {{ color: {BRAND}; font-weight: 800; }}
[data-testid="stSidebarNavItems"] li:nth-child(1) [data-testid="stIconMaterial"] {{ color: {BRAND} !important; background: {BRAND_SOFT}; }}
[data-testid="stSidebarNavItems"] li:nth-child(2) [data-testid="stIconMaterial"] {{ color: #b45309 !important; background: #fff4e0; }}
[data-testid="stSidebarNavItems"] li:nth-child(3) [data-testid="stIconMaterial"] {{ color: #be185d !important; background: #fdeaf3; }}
[data-testid="stSidebarNavItems"] li:nth-child(4) [data-testid="stIconMaterial"] {{ color: #0f9488 !important; background: #e3f6f3; }}
[data-testid="stSidebarNavItems"] li:nth-child(5) [data-testid="stIconMaterial"] {{ color: #2563eb !important; background: #e8f0fe; }}
[data-testid="stSidebarNavItems"] li:nth-child(6) [data-testid="stIconMaterial"] {{ color: #c53030 !important; background: #fdecec; }}
[data-testid="stSidebarNavItems"] li:nth-child(7) [data-testid="stIconMaterial"] {{ color: #6d28d9 !important; background: #f1ebff; }}
/* floating 'Ask AI' button and chat window */
.st-key-askfab {{ position: fixed !important; right: 28px; bottom: 26px; z-index: 999; width: auto !important; }}
.st-key-askfab button {{ border-radius: 999px !important; padding: 16px 26px 16px 22px !important; border: 3px solid #fff !important;
    background: {ACCENT} !important; box-shadow: 0 4px 14px rgba(16,24,40,.18) !important; }}
.st-key-askfab button p, .st-key-askfab button span {{ color: {ACCENT_INK} !important; font-size: 1.08rem !important; font-weight: 800 !important; }}
.st-key-askfab button [data-testid="stIconMaterial"] {{ color: {ACCENT_INK} !important; font-size: 1.4rem !important; }}
.st-key-askfab button:hover {{ filter: brightness(.95); }}
.askhero {{ display:flex; gap: 14px; align-items:center; padding: 16px 18px; border-radius: 16px; margin-bottom: 6px;
    background: {BRAND_SOFT}; border: 1px solid {RULE}; }}
.askhero .ico {{ width: 46px; height: 46px; border-radius: 14px; flex: none; display:flex; align-items:center; justify-content:center;
    background: {BRAND}; color: #fff; font-size: 1.4rem; }}
.askhero b {{ display:block; font-size: 1.1rem; color: {INK}; }}
.askhero span {{ color: #475467; font-size: .93rem; line-height: 1.5; }}
.asklabel {{ font-weight: 800; color: {INK}; margin: 10px 0 2px; }}
[data-testid="stDialog"] [class*="st-key-ex_"] button {{ text-align: left !important; justify-content: flex-start !important; border-radius: 14px !important;
    background: #fff !important; border: 1px solid {RULE} !important; padding: 12px 14px !important; min-height: 58px; }}
[data-testid="stDialog"] [class*="st-key-ex_"] button div, [data-testid="stDialog"] [class*="st-key-ex_"] button span {{
    justify-content: flex-start !important; text-align: left !important; width: 100%; }}
[data-testid="stDialog"] [class*="st-key-ex_"] button p {{ font-size: .95rem !important; color: #1f2937 !important; text-align: left !important;
    white-space: normal !important; overflow: visible !important; text-overflow: clip !important; }}
[data-testid="stDialog"] [class*="st-key-ex_"] button:hover {{ border-color: {BRAND} !important; background: {BRAND_SOFT} !important; }}
[data-testid="stDialog"] [data-testid="stChatMessage"] {{ border-radius: 16px; padding: 14px 16px; }}
[data-testid="stDialog"] [data-testid="stChatMessage"] {{ background: #fff; border: 1px solid {RULE}; }}
[data-testid="stDialog"] [data-testid="stChatMessage"]:has([aria-label*="from user"]) {{ background: {BRAND_SOFT}; border-color: {RULE}; margin-left: 12%; }}
[data-testid="stDialog"] [data-testid="stChatMessage"]:has([aria-label*="from user"]) p {{ font-weight: 700; color: {BRAND}; }}
[data-testid="stDialog"] [data-testid="stChatMessageAvatarCustom"] {{ background: {BRAND} !important; color: #fff !important; border-radius: 10px; }}
[data-testid="stDialog"] [data-testid="stChatMessageAvatarCustom"] * {{ color: #fff !important; fill: #fff !important; }}
[data-testid="stDialog"] [data-testid="stForm"] [data-testid="stTextInputRootElement"] {{ border-radius: 14px; border: 2px solid {RULE}; background: #fff; min-height: 50px; }}
[data-testid="stDialog"] [data-testid="stForm"] button {{ border-radius: 14px !important; min-height: 50px;
    background: {BRAND} !important; border: none !important; }}
[data-testid="stDialog"] [data-testid="stForm"] button p, [data-testid="stDialog"] [data-testid="stForm"] button [data-testid="stIconMaterial"] {{
    color: #fff !important; font-weight: 800 !important; font-size: 1rem !important; }}
.navlabel {{ font-size: .75rem; font-weight: 700; color: #98a0b3; letter-spacing: .04em; margin: .2rem .4rem .2rem; }}
.sidefoot {{ margin-top: 1.2rem; padding: 1rem 1.1rem; border: 1px solid {RULE}; border-radius: 14px; background: {SURFACE}; font-size: 1rem; line-height: 1.5; color: #344054; }}
.sidefoot b {{ color: {INK}; display:block; font-size: 1.05rem; margin-bottom: 4px; }}

/* cards: any st.container whose key starts with "card" */
[class*="st-key-card"] {{ background: {SURFACE}; border: 1px solid {RULE}; border-radius: 14px; padding: 26px 30px 28px !important; gap: 0.9rem; }}
[class*="st-key-card"] [data-testid="stMarkdown"], [class*="st-key-card"] [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
[class*="st-key-card"] [data-testid="stMarkdownContainer"] p:last-child {{ margin-bottom: 0; }}
[data-testid="stHorizontalBlock"] {{ align-items: stretch; }}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] {{ height: 100%; }}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:last-child {{ flex: 1 1 auto; }}
[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:last-child > [class*="st-key-card"] {{ height: 100%; }}
.card-title {{ display:flex; gap:12px; align-items:center; margin-bottom: 6px; }}
.card-title .ic {{ width: 44px; height: 44px; border-radius: 10px; display:flex; align-items:center; justify-content:center; flex: none; }}
.card-title b {{ font-family: var(--head); font-size: 1.38rem; font-weight: 800; color: {INK}; display:block; line-height: 1.25; letter-spacing: -0.01em; }}
.card-title span {{ color: #8a93a6; font-size: .9rem; font-weight: 500; line-height: 1.4; display:block; }}

/* top brand bar */
.topbar {{ display:flex; justify-content:space-between; align-items:center; gap: 20px; padding: 30px 36px; margin-bottom: 20px; border-radius: 22px;
    background: {BRAND}; color: #fff; border-bottom: 4px solid {ACCENT}; }}
.topbar .brandmark {{ display:flex; align-items:center; gap: 20px; }}
.topbar .logo {{ width: 64px; height: 64px; border-radius: 16px; box-shadow: 0 0 0 2px rgba(255,255,255,.35); display:flex; align-items:center; justify-content:center; }}
.topbar b {{ font-family: var(--head); font-size: 2rem; font-weight: 800; letter-spacing: -0.03em; display:block; line-height: 1.1; color: #fff; }}
.topbar span {{ color: {SCHEME["head_text"]}; font-size: 1.05rem; font-weight: 500; display:block; margin-top: 6px; max-width: 62ch; line-height: 1.45; }}
.topbar .meta {{ display:flex; gap: 8px; flex-wrap: nowrap; flex: none; }}
.topbar .meta i {{ white-space: nowrap; }}
.topbar .meta i {{ font-style: normal; font-size: .9rem; font-weight: 700; padding: 8px 15px; border-radius: 999px; background: rgba(255,255,255,.12); color: #fff; }}

/* page header */
.pagehead {{ display:flex; justify-content:space-between; align-items:center; gap: 16px; flex-wrap: wrap; }}
.pagehead h1 {{ font-size: 2.15rem !important; font-weight: 800 !important; margin: 0 !important; padding: 0 !important; line-height: 1.1 !important; }}
.pagehead p {{ color: #344054; margin: .5rem 0 0 !important; font-size: 1.02rem; font-weight: 500; line-height: 1.5; max-width: 80ch; }}
.pill {{ display:inline-flex; align-items:center; gap:8px; padding: 7px 14px; border-radius: 999px; font-weight: 600; font-size: .9rem; white-space: nowrap; }}

/* KPI tiles */
.kpis {{ display:grid; gap: 16px; margin: 6px 0 4px; }}
.kpi {{ background: {SURFACE}; border: 1px solid {RULE}; border-radius: 14px; padding: 26px 26px; display:flex; gap: 18px; align-items:center; }}
.kpi .chip {{ width: 52px; height: 52px; border-radius: 14px; display:flex; align-items:center; justify-content:center; flex: none; }}
.kpi .lab {{ color: #1f2937; font-size: 1.06rem; font-weight: 700; line-height: 1.3; }}
.kpi .val {{ font-family: var(--head); font-size: 2rem; font-weight: 800; color: {INK}; line-height: 1.2; letter-spacing: -0.02em; margin: 2px 0; }}
.kpi .sub {{ color: #98a2b3; font-size: .82rem; font-weight: 500; line-height: 1.4; }}

/* weights panel */
.wrow {{ display:flex; justify-content:space-between; align-items:baseline; margin: 4px 0 -16px; }}
.wrow b {{ font-size: .95rem; font-weight: 700; color: #1f2937; }}
.wrow span {{ font-size: .95rem; font-weight: 800; color: {BRAND}; }}
[class*="st-key-card_weights"] [data-testid="stSliderThumbValue"], [class*="st-key-card_weights"] [data-testid="stSliderTickBarMin"],
[class*="st-key-card_weights"] [data-testid="stSliderTickBarMax"] {{ display: none; }}
[class*="st-key-card_weights"] [data-testid="stSlider"] {{ padding-bottom: 4px; }}

.explain {{ background: #f7f8fc; border: 1px solid {RULE}; border-radius: 12px; padding: 12px 16px; color: #344054; font-size: .95rem; line-height: 1.6; }}
.explain i {{ display:inline-block; width: 12px; height: 12px; border-radius: 3px; margin: 0 6px 0 4px; vertical-align: -1px; box-shadow: inset 0 0 0 1px rgba(16,24,40,.15); }}

[class*="st-key-card"] [data-testid="stDataFrame"] canvas {{ cursor: pointer; }}

/* school list: whole row is clickable (an invisible button is stretched over each row) */
.notice {{ background: #fff7e6; border: 1px solid #f6d9a6; border-left: 5px solid #e5a93c; border-radius: 12px; padding: 14px 18px;
    color: #4a3b1d; font-size: 1rem; line-height: 1.55; margin: 2px 0 6px; }}
.notice b {{ color: #2b2108; }}
.simnote {{ background: #fdf3e1; border: 1px solid #f1dcb2; border-radius: 12px; padding: 10px 16px; margin: -8px 0 14px; color: #5c3d0a;
    font-size: .93rem; line-height: 1.5; }}
.simnote b {{ color: #3b2604; }}
.tchips {{ display:flex; flex-wrap: wrap; gap: 10px; margin: 2px 0 6px; }}
.tchip {{ border: 1px solid; border-radius: 14px; padding: 10px 14px; display:flex; flex-direction: column; gap: 2px; min-width: 190px; }}
.tchip > b {{ font-size: .95rem; color: {INK}; }}
.tchip span {{ font-size: .9rem; color: #344054; }}
.tchip em {{ font-style: normal; font-weight: 800; font-size: .88rem; }}
.minihead {{ font-weight: 800; font-size: 1.02rem; color: {INK}; margin: 4px 0 -6px; }}
.srow {{ display:grid; grid-template-columns: 2.4fr 1.6fr 1.2fr 1.3fr .8fr .8fr 1fr; gap: 12px; align-items:center; padding: 7px 14px;
    border-radius: 12px; border: 1px solid transparent; font-size: .93rem; color: #1f2937; }}
.srow span small {{ display:block; color: #8a93a6; font-size: .8rem; margin-top: 1px; }}
.srow .r {{ text-align: right; font-variant-numeric: tabular-nums; }}
.srow .na {{ color: #b0b7c6; }}
.srow .pill {{ padding: 3px 10px; font-size: .8rem; }}
.shead {{ font-size: .8rem; font-weight: 700; color: #667085; background: #f7f8fc; border-color: {RULE}; padding: 9px 14px; }}
[class*="st-key-row_"] {{ position: relative !important; gap: 0 !important; }}
[class*="st-key-row_"]:hover .srow {{ background: #f3f4ff; border-color: #dcdffb; }}
[class*="st-key-row_"] .srow.sel {{ background: {BRAND_SOFT}; border-color: {BRAND}; box-shadow: inset 4px 0 0 {BRAND}; }}
[class*="st-key-row_"] > [data-testid="stElementContainer"]:has(button) {{ position: absolute !important; top: 0; left: 0; right: 0; bottom: 0;
    width: 100% !important; height: 100% !important; margin: 0 !important; z-index: 2; }}
[class*="st-key-row_"] [data-testid="stButton"], [class*="st-key-row_"] [data-testid="stButton"] > div {{ width: 100% !important; height: 100% !important; }}
[class*="st-key-row_"] [data-testid="stButton"] button {{ width: 100% !important; height: 100% !important; opacity: 0; cursor: pointer; }}

[class*="st-key-card"]:has([class*="st-key-row_"]) {{ gap: .2rem !important; }}
[class*="st-key-card"]:has([class*="st-key-row_"]) > [data-testid="stLayoutWrapper"] {{ margin: 0 !important; }}
/* profile pop-up */
[data-testid="stDialog"] {{ background: rgba(17, 24, 39, .45) !important; backdrop-filter: blur(2px); }}
[data-testid="stDialog"] > div {{ width: min(1240px, 94vw) !important; max-width: 1240px !important; max-height: 82vh; overflow-y: auto;
    margin: 9vh auto !important; border-radius: 22px; box-shadow: 0 24px 60px rgba(15, 23, 42, .35); }}
[data-testid="stDialog"] [role="dialog"] {{ width: 100% !important; max-width: none !important; border-radius: 22px; background: {PAGE}; }}
[data-testid="stDialog"] [class*="st-key-card"] {{ padding: 20px 22px 22px !important; }}
[data-testid="stDialog"] .pagehead h1 {{ font-size: 1.8rem !important; }}
[data-testid="stDialog"] .pagehead p {{ max-width: none; }}
[data-testid="stDialog"] [role="dialog"] h2 {{ font-size: 1rem !important; color: {INK_SOFT} !important; font-weight: 700 !important; }}
[data-testid="stDialog"] .kpi {{ padding: 16px 18px; gap: 14px; }}
[data-testid="stDialog"] .kpi .chip {{ width: 44px; height: 44px; border-radius: 12px; }}
[data-testid="stDialog"] .kpi .val {{ font-size: 1.7rem; }}

/* key findings page */
.kf {{ display:grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }}
.kf .item {{ border-radius: 16px; padding: 20px 22px; background: var(--bg); }}
.kf .item .stat {{ font-family: var(--head); font-size: 2rem; font-weight: 800; color: var(--fg); line-height: 1.1; letter-spacing: -0.02em; }}
.kf .item .chg {{ font-family: var(--body, inherit); font-size: .85rem; font-weight: 700; margin-left: 12px; padding: 3px 10px; border-radius: 999px;
    background: rgba(255,255,255,.75); vertical-align: middle; letter-spacing: 0; }}
.kf .item h4 svg {{ flex: none; margin-right: 2px; }}
.kf .item h4 {{ font-size: 1.1rem !important; font-weight: 800 !important; margin: 6px 0 6px !important; padding: 0 !important; line-height: 1.35; }}
.kf .item p {{ color: #344054; font-size: .95rem; line-height: 1.55; margin: 0 0 8px; }}
.kf .item .why {{ font-size: .88rem; color: #475467; border-top: 1px solid rgba(16,24,40,.08); padding-top: 8px; margin: 0; }}
.kf .item .why b {{ color: #1f2937; }}

/* findings */
.findings {{ display:grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }}
.find {{ border-radius: 14px; padding: 18px 20px; background: var(--bg); }}
.find b {{ font-family: var(--head); font-size: 1.1rem; font-weight: 800; color: {INK}; display:flex; gap:9px; align-items:flex-start; margin-bottom: 6px; line-height: 1.3; }}
.find b svg {{ flex: none; margin-top: 1px; }}
.find span {{ color: #344054; font-size: .92rem; font-weight: 500; line-height: 1.55; }}

/* inputs: filters look like controls, not bare fields */
[data-baseweb="select"] > div, [data-testid="stTextInput"] input {{ border-radius: 10px !important; border: 1px solid #dfe2ec !important;
    background: {SURFACE} !important; box-shadow: 0 1px 2px rgba(16,24,40,.05); min-height: 42px; }}
[data-baseweb="select"] > div:hover, [data-testid="stTextInput"] input:hover {{ border-color: #b9bff0 !important; }}
[data-baseweb="tag"] {{ background: {BRAND_SOFT} !important; border-radius: 999px !important; }}
[data-baseweb="tag"] span {{ color: {BRAND} !important; font-weight: 600; }}
[data-testid="stWidgetLabel"] p {{ font-weight: 600; color: #3b4152; font-size: .9rem; }}
[data-testid="stDataFrame"] {{ border-radius: 12px; overflow: hidden; }}
.chipx {{ display:inline-flex; gap:6px; align-items:center; padding: 4px 11px; border-radius: 999px; margin: 0 6px 7px 0; font-size: .9rem; font-weight: 600; }}
.chipx.ok {{ background: #e7f6ec; color: #116b33; }}
.chipx.no {{ background: #fdecec; color: #a32020; }}
.legend-row {{ display:flex; gap: 16px; flex-wrap: wrap; color: #344054; font-weight: 500; font-size: .9rem; margin-top: -4px; }}
.legend-row i {{ display:inline-block; width: 11px; height: 11px; border-radius: 50%; margin-right: 6px; vertical-align: -1px; }}
.muted {{ color: {INK_SOFT}; font-size: .92rem; font-weight: 500; }}
</style>
"""

pio.templates["ts"] = go.layout.Template(layout=dict(
    font=dict(family="Plus Jakarta Sans, Segoe UI, sans-serif", size=13, color=INK),
    paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, colorway=CATEGORICAL,
    xaxis=dict(gridcolor=RULE, linecolor=RULE, zeroline=False, ticks="", title_font=dict(color=INK_SOFT), tickfont=dict(color=INK_SOFT)),
    yaxis=dict(gridcolor=RULE, linecolor=RULE, zeroline=False, automargin=True, ticks="", title_font=dict(color=INK_SOFT), tickfont=dict(color="#1f2937", size=13)),
    hoverlabel=dict(bgcolor="white", bordercolor=RULE, font=dict(family="Plus Jakarta Sans", size=13, color=INK)),
    legend=dict(orientation="h", y=-0.15, yanchor="top", x=0, title_text=""),
    margin=dict(l=6, r=10, t=10, b=10), bargap=0.35,
))
pio.templates.default = "ts"
PLOT_CFG = {"displayModeBar": False}

def chart(fig):
    """Render a Plotly figure with our own template (not Streamlit's theme)."""
    fig.update_layout(paper_bgcolor=SURFACE, plot_bgcolor=SURFACE, font_family="Plus Jakarta Sans, Segoe UI, sans-serif")
    st.plotly_chart(fig, width="stretch", config=PLOT_CFG, theme=None)

# ---------- layout pieces ----------
def header(title: str, subtitle: str, pill: str | None = None, pill_tone: str = "green", pill_icon: str = "shield",
           year: str | None = None, sim_note: str | None = None):
    """Brand bar + page title. `year` overrides the year picked in the sidebar (for pages fixed to one year);
    `sim_note` replaces the standard simulated-year note."""
    year = year or st.session_state.get("year") or ""
    p = ""
    if pill:
        fg, bg = TONES[pill_tone]
        p = f"<span class='pill' style='background:{bg};color:{fg}'>{icon(pill_icon, fg, 17)}{pill}</span>"
    st.markdown(f"<div class='topbar'><div class='brandmark'><div class='logo'>{BRAND_MARK}</div>"
                "<div><b>TS Edu-Analytics</b><span>Helps Telangana's education officials see which schools need teachers, facilities "
                "or data corrections first, from mandal to state level.</span></div></div>"
                f"<div class='meta'><i>{year}{' · simulated' if year and year != '2017-18' else ''}</i><i>33 districts</i></div></div>",
                unsafe_allow_html=True)
    if sim_note or (year and year != "2017-18"):
        note = sim_note or ("<b>Simulated year.</b> School-level data after 2017-18 is not public, so this year was generated "
                            "from the real 2017-18 records to show how yearly updates work. Pick 2017-18 in the sidebar to see real data only.")
        st.markdown(f"<div class='simnote'>{note}</div>", unsafe_allow_html=True)
    with st.container(key="card_head"):
        sub = f"<p>{subtitle}</p>" if subtitle else ""
        st.markdown(f"<div class='pagehead'><div><h1>{title}</h1>{sub}</div>{p}</div>", unsafe_allow_html=True)

def kpis(items: list[dict], cols: int | None = None):
    """items: dict(label, value, icon, tone, sub=None)."""
    html = ""
    for k in items:
        fg, bg = TONES[k.get("tone", "brand")]
        sub = f"<div class='sub'>{k['sub']}</div>" if k.get("sub") else ""
        html += (f"<div class='kpi'><div class='chip' style='background:{bg}'>{icon(k['icon'], fg)}</div>"
                 f"<div><div class='lab'>{k['label']}</div><div class='val'>{k['value']}</div>{sub}</div></div>")
    cols = cols or (len(items) if len(items) <= 4 else 3)
    st.markdown(f"<div class='kpis' style='grid-template-columns:repeat({cols},minmax(0,1fr))'>{html}</div>", unsafe_allow_html=True)

_n = [0]
@contextmanager
def card(title: str, subtitle: str = "", ico: str | None = None, tone: str = "brand", key: str | None = None):
    _n[0] += 1
    with st.container(key=f"card_{key}" if key else f"card_{_n[0]}_{abs(hash(title)) % 10**6}"):
        fg, bg = TONES[tone]
        i = f"<div class='ic' style='background:{bg}'>{icon(ico, fg, 20)}</div>" if ico else ""
        st.markdown(f"<div class='card-title'>{i}<div><b>{title}</b><span>{subtitle}</span></div></div>", unsafe_allow_html=True)
        yield

def findings(items: list[tuple[str, str, str, str]]):
    """items: (title, body, icon, tone)."""
    html = "".join(f"<div class='find' style='--bg:{TONES[t][1]}'><b>{icon(i, TONES[t][0], 18)}{h}</b><span>{b}</span></div>" for h, b, i, t in items)
    st.markdown(f"<div class='findings'>{html}</div>", unsafe_allow_html=True)

def key_findings(items: list[dict]):
    """items: dict(stat, title, body, why, tone, change=None). `change` is a short note on the change since last year."""
    html = ""
    for k in items:
        fg, bg = TONES[k.get("tone", "brand")]
        ch = f"<span class='chg'>{k['change']}</span>" if k.get("change") else ""
        html += (f"<div class='item' style='--bg:{bg};--fg:{fg}'><div class='stat'>{k['stat']}{ch}</div><h4>{k['title']}</h4>"
                 f"<p>{k['body']}</p><p class='why'><b>Why it matters:</b> {k['why']}</p></div>")
    st.markdown(f"<div class='kf'>{html}</div>", unsafe_allow_html=True)

def legend(items: list[tuple[str, str]]):
    st.markdown("<div class='legend-row'>" + "".join(f"<span><i style='background:{c}'></i>{l}</span>" for l, c in items) + "</div>",
                unsafe_allow_html=True)

def tier_badge(tier: str) -> str:
    fg = {"High": ("#fff", TIER_COLORS["High"]), "Medium": (INK, TIER_COLORS["Medium"]), "Low": ("#14532d", "#d5efe0")}.get(tier)
    return f"<span class='pill' style='background:{fg[1]};color:{fg[0]}'>{tier} risk</span>" if fg else ""

# ---------- charts ----------
@lru_cache
def geojson():
    return json.loads((Path(__file__).parent / "assets" / "telangana_districts.geojson").read_text())

@lru_cache
def centroids():
    from shapely.geometry import shape
    return {f["id"]: tuple(shape(f["geometry"]).representative_point().coords[0]) for f in geojson()["features"]}

def _ramp_colour(scale: list[str], t: float) -> str:
    t = min(max(t, 0.0), 1.0) * (len(scale) - 1); i = min(int(t), len(scale) - 2); u = t - i
    a, b = scale[i].lstrip("#"), scale[i + 1].lstrip("#")
    return "#" + "".join(f"{round(int(a[k:k+2], 16) * (1 - u) + int(b[k:k+2], 16) * u):02x}" for k in (0, 2, 4))

def district_map(values, label: str, higher_is_worse: bool, fmt: str = ".1f", height: int = 520, label_top: int = 3):
    """Choropleth of the 33 districts drawn as filled shapes (works offline: no map tiles or downloads)."""
    scale = WARM if higher_is_worse else COOL
    lo, hi = float(values.min()), float(values.max())
    fig = go.Figure()
    for feat in geojson()["features"]:
        dname = feat["id"]; v = values.get(dname)
        geom = feat["geometry"]; polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        xs, ys = [], []
        for poly in polys:
            ring = poly[0]; xs += [p[0] for p in ring] + [None]; ys += [p[1] for p in ring] + [None]
        colour = _ramp_colour(scale, (v - lo) / (hi - lo) if v is not None and hi > lo else 0.5)
        fig.add_trace(go.Scatter(x=xs, y=ys, fill="toself", fillcolor=colour, mode="lines", line=dict(color="white", width=1.5),
                                 hoveron="fills", hoverinfo="text", showlegend=False,
                                 text=f"<b>{dname}</b><br>{label}: {num(v, fmt)}" if v is not None else dname))
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", hoverinfo="skip", showlegend=False,
                             marker=dict(colorscale=[[i / (len(scale) - 1), c] for i, c in enumerate(scale)], cmin=lo, cmax=hi, color=[lo],
                                         colorbar=dict(orientation="h", x=0.5, xanchor="center", y=-0.04, yanchor="top", len=0.62, thickness=11,
                                                       title=dict(text=label, side="top", font=dict(size=13, color="#344054")),
                                                       outlinewidth=0, tickfont=dict(color=INK_SOFT, size=12), tickformat=fmt.replace(",", "")))))
    cx = centroids(); placed = []
    for dname, v in values.sort_values(ascending=not higher_is_worse).head(label_top).items():
        x, y = cx[dname]
        while any(abs(y - py) < 0.2 and abs(x - px) < 1.4 for px, py in placed):
            y -= 0.2
        placed.append((x, y))
        xmin = min(c[0] for c in cx.values()); xmax = max(c[0] for c in cx.values())
        anchor = "left" if x - xmin < 0.6 else ("right" if xmax - x < 0.6 else "center")
        fig.add_annotation(x=x, y=y, xanchor=anchor, text=f"<b>{dname}</b> {num(v, fmt)}", showarrow=False, font=dict(size=11.5, color=INK),
                           bgcolor="rgba(255,255,255,.92)", borderpad=4, bordercolor=RULE)
    fig.update_xaxes(visible=False, fixedrange=True)
    fig.update_yaxes(visible=False, fixedrange=True, scaleanchor="x", scaleratio=1.05)
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=6, b=70), hovermode="closest")
    return fig

def hbar(values, label: str, colours, fmt: str = ".1f", height: int | None = None, suffix: str = "", reference: float | None = None,
         ref_label: str = "State"):
    """Horizontal bar chart, values already ordered top-to-bottom as they should appear."""
    v = values.iloc[::-1]; colours = list(colours)[::-1] if not isinstance(colours, str) else colours
    fig = go.Figure(go.Bar(x=v.values, y=v.index, orientation="h", marker=dict(color=colours, cornerradius=5),
                           text=[num(x, fmt) + suffix for x in v.values], textposition="outside", cliponaxis=False,
                           textfont=dict(color="#3b4152", size=13), customdata=[num(x, fmt) + suffix for x in v.values],
                           hovertemplate="<b>%{y}</b><br>" + label + ": %{customdata}<extra></extra>"))
    if reference is not None:
        fig.add_vline(x=reference, line_color=BRAND, line_width=1.5)
        fig.add_annotation(x=reference, y=1, yref="paper", yanchor="bottom", text=f"{ref_label} {num(reference, fmt)}{suffix}",
                           showarrow=False, font=dict(size=12, color=BRAND), xanchor="left", xshift=4)
    left = int(max(len(str(i)) for i in v.index) * 7.2) + 12        # room for the longest category name
    fig.update_layout(height=height or max(240, 30 * len(v) + 40), bargap=0.55 if len(v) <= 5 else 0.3,
                      xaxis=dict(visible=False, range=[0, max(v.max(), reference or 0) * (1.18 + 0.035 * max(len(num(v.max(), fmt) + suffix), 2))]),
                      yaxis=dict(gridcolor="rgba(0,0,0,0)", automargin=False, tickfont=dict(size=13), ticklabelstandoff=12),
                      margin=dict(l=left + 12, r=10, t=26 if reference is not None else 4, b=4))
    return fig

def ranked(values, label: str, higher_is_worse: bool, reference=None, fmt=".1f", top=None, height=None, suffix="", colour=None, ref_label="State", other=None):
    """Ranked bars; bars on the 'bad' side of the reference are emphasised, the rest neutral."""
    v = values.sort_values(ascending=not higher_is_worse)
    if top: v = v.head(top)
    emph = colour or (WARM[3] if higher_is_worse else COOL[4])
    cols = [emph if reference is None or ((x > reference) if higher_is_worse else (x < reference)) else (other or BETTER) for x in v]
    return hbar(v, label, cols, fmt, height, suffix, reference, ref_label)

def donut(values, colours, centre_value: str, centre_label: str, height: int = 300):
    fig = go.Figure(go.Pie(labels=values.index, values=values.values, hole=0.66, sort=False, direction="clockwise",
                           marker=dict(colors=colours, line=dict(color="white", width=3)), textinfo="none",
                           customdata=[inr(x) for x in values.values],
                           hovertemplate="<b>%{label}</b><br>%{customdata} schools (%{percent})<extra></extra>"))
    fig.add_annotation(text=f"<b style='font-size:26px'>{centre_value}</b><br><span style='color:{INK_SOFT}'>{centre_label}</span>",
                       showarrow=False, font=dict(size=13, color=INK))
    fig.update_layout(height=height, showlegend=False, margin=dict(l=0, r=0, t=6, b=6))
    return fig
