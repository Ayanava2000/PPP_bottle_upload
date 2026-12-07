"""
Look and feel of the Bottle Upload dashboard (Premium Packaging Portal brand).

All colours live in TOKENS / the :root block below - change them in one place.
Everything the theme in .streamlit/config.toml cannot do is done here.
"""

from html import escape

import streamlit as st

TOKENS = {
    "bg-page": "#F7F5F1",
    "bg-panel": "#EFEAE2",
    "bg-panel-hover": "#E7E0D5",
    "bg-blush": "#F6DDE0",
    "text-primary": "#1C1B19",
    "text-secondary": "#6B665E",
    "rule": "rgba(28, 27, 25, 0.15)",
    "rule-strong": "#1C1B19",
    "accent": "#1C1B19",
    "status-ok": "#3F6B4E",
    "status-warn": "#A8721A",
    "status-critical": "#8E2A3A",
    "status-neutral": "#8A847A",
}

# status label -> colour token (used by the table and the preview checklist)
STATUS_COLOR = {
    "Yes": "status-ok", "Ready": "status-ok", "Good": "status-ok",
    "No": "status-critical", "Not Ready": "status-critical", "not loaded": "status-critical",
    "Low": "status-critical", "No Image": "status-critical",
    "not checked": "status-warn",
    "n/a (round)": "status-neutral",
}


def status_hex(value) -> str:
    return TOKENS[STATUS_COLOR.get(value, "text-primary")]


_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@500&family=Montserrat:wght@400;500;600&family=IBM+Plex+Mono:wght@400&display=swap');

:root {
%(vars)s
}

/* every number lines up */
.stApp, .stApp * { font-variant-numeric: tabular-nums; }

/* no rainbow bar, tighter top */
[data-testid="stDecoration"] { display: none; }
.block-container { padding-top: 24px; }

/* ---------- header band ---------- */
.st-key-hero {
  background: var(--bg-blush);
  padding: 28px 40px;
  min-height: 120px;
  margin-bottom: 40px;
}
.hero-title {
  font-family: 'Cormorant Garamond', serif; font-weight: 500;
  font-size: 40px; line-height: 1.1; margin: 0; color: var(--text-primary);
}
.hero-caption { font-size: 12px; color: var(--text-secondary); margin-top: 6px; }
.st-key-hero button {
  background: transparent; border: 1px solid var(--rule-strong); border-radius: 0;
  color: var(--text-primary); box-shadow: none;
}
.st-key-hero button p {
  text-transform: uppercase; letter-spacing: 0.12em; font-size: 12px; font-weight: 600;
}
.st-key-hero button:hover { background: var(--accent); border-color: var(--accent); }
.st-key-hero button:hover p { color: var(--bg-page); }

/* ---------- labels ---------- */
.sec-label {
  font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.12em;
  color: var(--text-secondary); padding-bottom: 8px; margin: 0 0 16px 0;
  border-bottom: 1px solid var(--rule-strong);
}
.caption { font-size: 12px; color: var(--text-secondary); }
.mono { font-family: 'IBM Plex Mono', monospace; font-size: 13px; }

/* ---------- KPI row ---------- */
.kpi-row { display: grid; grid-template-columns: 1.4fr 1fr 1fr 1fr; gap: 24px; align-items: end; }
.kpi { padding: 0 0 8px 0; }
.kpi-label { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.12em;
             color: var(--text-secondary); }
.kpi-value { font-size: 28px; font-weight: 500; line-height: 1.2; margin-top: 4px; }
.kpi-value .share { color: var(--text-secondary); }
.kpi.hero .kpi-value { font-size: 44px; font-weight: 600; }
@media (max-width: 760px) { .kpi-row { grid-template-columns: 1fr 1fr; } }

/* ---------- supplier rings ---------- */
.rings { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
         gap: 24px 16px; }
.ring { display: flex; flex-direction: column; align-items: center; text-align: center; }
.ring-box { position: relative; width: 136px; height: 136px; }
.ring-box svg { width: 136px; height: 136px; transform: rotate(-90deg); }
.ring-in { position: absolute; inset: 16px; display: flex; flex-direction: column;
           align-items: center; justify-content: center; }
.ring-name { font-size: 12px; font-weight: 500; line-height: 1.25; }
.ring-pct { font-size: 18px; font-weight: 500; margin-top: 4px; }
.ring-count { font-size: 13px; margin-top: 8px; }
.ring-no { font-size: 12px; color: var(--text-secondary); }
.unmapped { margin-top: 16px; font-size: 13px; }

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] [data-baseweb="tag"] {
  background: var(--bg-panel-hover) !important; border-radius: 0 !important;
}
[data-testid="stSidebar"] [data-baseweb="tag"] span { color: var(--text-primary) !important; }

/* ---------- preview card ---------- */
.card { background: var(--bg-panel); padding: 24px; }
.card-img { display: flex; align-items: center; justify-content: center; min-height: 240px; }
.card-img img { max-width: 100%%; max-height: 320px; object-fit: contain; }
.card-name { font-size: 15px; font-weight: 500; margin-top: 16px; }
.card-sub { margin-top: 4px; color: var(--text-secondary); }
.card-empty { color: var(--text-secondary); font-size: 12px; min-height: 120px;
              display: flex; align-items: center; justify-content: center; }
.check { margin-top: 16px; }
.check-row { display: flex; justify-content: space-between; gap: 8px; padding: 6px 0;
             border-bottom: 1px solid var(--rule); font-size: 13px; }
.check-row .k { color: var(--text-secondary); }
.mk { display: inline-block; width: 7px; height: 7px; margin-right: 6px; vertical-align: 1px; }
.sub-head { margin-top: 24px; }
</style>
"""


def inject_css():
    css_vars = "\n".join(f"  --{k}: {v};" for k, v in TOKENS.items())
    st.markdown(_CSS % {"vars": css_vars}, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# small HTML builders (all text is escaped)
# ---------------------------------------------------------------------------

def section_label(text: str):
    st.markdown(f'<div class="sec-label">{escape(text)}</div>', unsafe_allow_html=True)


def kpi_row(items):
    """items: list of dicts {label, value (html-safe str), hero: bool, color: token|None}."""
    cells = []
    for it in items:
        color = f' style="color: var(--{it["color"]})"' if it.get("color") else ""
        cells.append(f'<div class="kpi{" hero" if it.get("hero") else ""}">'
                     f'<div class="kpi-label">{escape(it["label"])}</div>'
                     f'<div class="kpi-value"{color}>{it["value"]}</div></div>')
    st.markdown(f'<div class="kpi-row">{"".join(cells)}</div>', unsafe_allow_html=True)


def progress_color(pct: float) -> str:
    if pct >= 100:
        return "status-ok"
    return "status-warn" if pct >= 50 else "status-critical"


def supplier_list(rows, unmapped):
    """rows: [{name, uploaded, total, pct, number}] already sorted; unmapped: {label: count}."""
    radius, stroke = 60, 6
    circ = 2 * 3.141592653589793 * radius
    rings = []
    for r in rows:
        filled = circ * max(0.0, min(r["pct"], 100.0)) / 100
        rings.append(
            f'<div class="ring"><div class="ring-box">'
            f'<svg viewBox="0 0 136 136">'
            f'<circle cx="68" cy="68" r="{radius}" style="fill:none;stroke:var(--bg-panel);'
            f'stroke-width:{stroke}px"/>'
            f'<circle cx="68" cy="68" r="{radius}" style="fill:none;'
            f'stroke:var(--{progress_color(r["pct"])});stroke-width:{stroke}px;'
            f'stroke-dasharray:{filled:.2f} {circ:.2f}"/></svg>'
            f'<div class="ring-in"><div class="ring-name">{escape(r["name"])}</div>'
            f'<div class="ring-pct">{r["pct"]:.1f}%</div></div></div>'
            f'<div class="ring-count">{r["uploaded"]} / {r["total"]}</div>'
            f'<div class="ring-no">supplier no. {r["number"]}</div></div>')
    html = f'<div class="rings">{"".join(rings)}</div>'
    if unmapped:
        total = sum(unmapped.values())
        text = ", ".join(f"{escape(k)}: {v}" for k, v in unmapped.items())
        color = "var(--status-critical)" if total > 0 else "var(--text-secondary)"
        html += f'<div class="unmapped" style="color:{color}">Not mapped to a supplier: {text}</div>'
    st.markdown(html, unsafe_allow_html=True)


def marker(value) -> str:
    return f'<span class="mk" style="background:{status_hex(value)}"></span>'


def checklist(rows, heading=None):
    """rows: [(label, display text, status value for colour)]."""
    html = []
    if heading:
        html.append(f'<div class="sec-label sub-head">{escape(heading)}</div>')
    html.append('<div class="check">' if not heading else '<div>')
    for label, text, status in rows:
        html.append(f'<div class="check-row"><span class="k">{escape(label)}</span>'
                    f'<span>{marker(status) if status else ""}{escape(str(text))}</span></div>')
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def product_card(name, ppp_no, article_no, image_url):
    img = (f'<img src="{escape(image_url, quote=True)}" alt="">' if image_url
           else f'<span class="caption">{marker("No")}No image available</span>')
    st.markdown(
        f'<div class="card"><div class="card-img">{img}</div>'
        f'<div class="card-name">{escape(str(name or ""))}</div>'
        f'<div class="card-sub mono">{escape(str(ppp_no))} · {escape(str(article_no or "-"))}</div>'
        f'</div>', unsafe_allow_html=True)


def empty_card(text):
    st.markdown(f'<div class="card"><div class="card-empty">{escape(text)}</div></div>',
                unsafe_allow_html=True)
