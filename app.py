"""
Bottle Upload Backend Dashboard (v3) - restyled to the Premium Packaging Portal brand.

Same data, queries, filters and calculations as app_v2.py. Visual changes only:
  * theme in .streamlit/config.toml, extra CSS + HTML helpers in style.py
  * blush header band, KPI row with "Not Ready" as the hero number
  * supplier overview as one progress list, worst upload % first
  * table: st.dataframe (themed) instead of AgGrid; status as coloured text
    labels instead of emoji dots
  * preview styled like a storefront product card + field checklist

Status values are now plain words ("Yes" / "No" / "Ready" / "Not Ready" /
"n/a (round)" / "not checked" / "not loaded"); the filters compare against
these words exactly as v2 compared against the emoji versions.

Credentials stay in .streamlit/secrets.toml (api_token, tenant_id).

Run:  streamlit run app_v3.py
"""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.request import urlopen

import cv2
import numpy as np
import pandas as pd
import requests
import streamlit as st

import style

BASE_URL = "https://ppp-configurator.packperform.com"
DETAIL_WORKERS = 8


# ============================================================
# SUPPLIERS
# ============================================================
# number   = backend supplier number (filter: /bottles?filters[suppliers][]=N)
# uuid     = supplierId returned by GET /bottles/{uuid}
# total    = products we have for this supplier (for "uploaded/total")
#            Rosa Heinz: 446 scraped products; Certina: 890 scraped neck variants.

SUPPLIERS = [
    {"number": 6,  "uuid": "a225d584-bf9c-4302-b794-0c85d10a7c2c", "name": "Wiegand-Glas",      "total": 887},
    {"number": 3,  "uuid": "a20968cd-906d-482c-b13e-695308025100", "name": "Etivera",           "total": 189},
    {"number": 4,  "uuid": "a20968e2-1239-4ed0-8ae4-67c6c9fa2673", "name": "Systempack",        "total": 225},
    {"number": 5,  "uuid": "a211577a-f193-4a53-80e0-cc6664e8f68c", "name": "Heinz-Glas",        "total": 264},
    {"number": 7,  "uuid": "a225d5ee-b480-4d29-9052-38bba3230740", "name": "Gläser & Flaschen", "total": 301},
    {"number": 8,  "uuid": "01a1ac05-63aa-7037-85bf-8fdd74545d5b", "name": "Rosa Heinz",        "total": 446},
    {"number": 9,  "uuid": "01a1ea8b-2d2e-7285-b3e7-cc14629572f3", "name": "Gramß",             "total": 17},
    {"number": 10, "uuid": "01a244f5-8751-706a-aa24-d4480bcac21b", "name": "Certina Packaging", "total": 890},
]

SUPPLIER_NAMES = {}
for s in SUPPLIERS:
    SUPPLIER_NAMES[s["uuid"]] = s["name"]
    SUPPLIER_NAMES[str(s["number"])] = s["name"]


def get_supplier_name(supplier_id):
    if supplier_id in (None, ""):
        return "Unknown (None)"
    return SUPPLIER_NAMES.get(str(supplier_id), f"Unknown ({supplier_id})")


# ============================================================
# HELPERS
# ============================================================

YES, NO = "Yes", "No"
READY, NOT_READY = "Ready", "Not Ready"


def yes_no_badge(value):
    return YES if value is not None and value != "" else NO


def api_get(headers, path, params=None, attempts=4, timeout=60):
    """GET with retries: the backend sometimes answers 500 once."""
    last = None
    for i in range(attempts):
        try:
            r = requests.get(f"{BASE_URL}{path}", headers=headers,
                             params=params, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
            if r.status_code < 500 and r.status_code != 429:
                break
        except requests.RequestException as e:
            last = str(e)
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"GET {path} failed: {last}")


# ============================================================
# API  (unchanged from v2)
# ============================================================

def _paged(headers, params):
    """All pages of /bottles for the given filter (500 per page, pages fetched in parallel)."""
    first = api_get(headers, "/api/v1/bottles", {**params, "page": 1, "perPage": 500}, timeout=120)
    last = (first.get("meta") or {}).get("last_page") or 1
    pages = [first]
    if last > 1:
        with ThreadPoolExecutor(max_workers=4) as ex:
            pages += list(ex.map(lambda p: api_get(headers, "/api/v1/bottles",
                                                   {**params, "page": p, "perPage": 500},
                                                   timeout=120), range(2, last + 1)))
    return [b for page in pages for b in page["data"]]


@st.cache_data(ttl=3600, show_spinner=False)
def load_bottles(headers, suppliers):
    """Bottle list + supplier of every bottle (via the supplier filter) - no per-bottle calls.
    suppliers = ((number, name), ...) - part of the cache key, so adding a supplier
    to SUPPLIERS loads fresh data instead of reusing a cached result without it."""
    with ThreadPoolExecutor(max_workers=4) as ex:
        all_future = ex.submit(_paged, headers, {})
        sup_futures = {name: ex.submit(_paged, headers, {"filters[suppliers][]": number})
                       for number, name in suppliers}
        bottles = list({b["uuid"]: b for b in all_future.result()}.values())
        supplier_of = {}
        for name, fut in sup_futures.items():
            for b in fut.result():
                supplier_of[b["uuid"]] = name
    return bottles, supplier_of


@st.cache_data(ttl=3600, show_spinner=False)
def get_bottle_params(headers, uuid):
    return api_get(headers, f"/api/v1/bottles/{uuid}")["data"]


@st.cache_data(ttl=3600, show_spinner=False)
def load_width_depth(headers, uuids):
    """Width/depth are not in the list: fetch details only for bottles without a diameter."""
    def one(u):
        try:
            d = get_bottle_params(headers, u)
            return u, (d.get("width"), d.get("depth"))
        except Exception:
            return u, None
    with ThreadPoolExecutor(max_workers=DETAIL_WORKERS) as ex:
        return dict(ex.map(one, uuids))


def get_full_bottle(bottle, supplier_name, width_depth):
    details = bottle  # the list already holds everything except supplier / width / depth
    wd = width_depth.get(bottle["uuid"], "round")
    if wd == "round":          # has a diameter: width/depth not needed
        width_badge = depth_badge = "n/a (round)"
    elif wd == "skipped":
        width_badge = depth_badge = "not checked"
    elif wd is None:
        width_badge = depth_badge = "not loaded"
    else:
        width, depth = wd
        width_badge, depth_badge = yes_no_badge(width), yes_no_badge(depth)

    product_images = details.get("productImages") or []
    main = next((i for i in product_images if i.get("isMain")),
                product_images[0] if product_images else None)
    image_url = main.get("url") if main else None

    printing_areas = details.get("printingAreas") or []
    if printing_areas:
        pa = printing_areas[0] or {}
        has_pa = YES
        pa_name = yes_no_badge(pa.get("name"))
        pa_width = yes_no_badge(pa.get("width"))
        pa_height = yes_no_badge(pa.get("height"))
        pa_image = yes_no_badge(pa.get("configImageUrl"))
    else:
        has_pa = pa_name = pa_width = pa_height = pa_image = NO

    return {
        "UUID": details.get("uuid") or bottle.get("uuid"),
        "PPP Art No": details.get("artNo") or bottle.get("artNo") or "No",
        "Name": details.get("name") or bottle.get("name"),
        "Article No": details.get("supplierArticleNo") or bottle.get("supplierArticleNo"),
        "Image URL": image_url,

        "Height": yes_no_badge(details.get("height")),
        "Diameter": yes_no_badge(details.get("diameter")),
        "Width": width_badge,
        "Depth": depth_badge,
        "Volume": yes_no_badge(details.get("volume")),

        "Supplier": supplier_name or "Unknown (None)",

        "Has Image": YES if product_images else NO,
        "Has Categories": YES if details.get("productCategories") else NO,

        "Has Printing Area": has_pa,
        "PA Name": pa_name,
        "PA Width": pa_width,
        "PA Height": pa_height,
        "PA Image": pa_image,

        "Has Price": YES if bottle.get("priceBundleId") else NO,
        "Has Lids": YES if bottle.get("lids") else NO,
        "Ready for Configuration": READY if bottle.get("isReadyForConfiguration") else NOT_READY,
    }


@st.cache_data(show_spinner=False)
def check_image_quality(image_url, blur_threshold=0.4):
    if not image_url:
        return "No Image"
    try:
        image = np.asarray(bytearray(urlopen(image_url, timeout=20).read()), dtype=np.uint8)
        img = cv2.imdecode(image, cv2.IMREAD_COLOR)
        if img is None:
            return "Low"
        height, width = img.shape[:2]
        sharpness = cv2.Laplacian(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
        return {"quality": "Low" if sharpness < blur_threshold else "Good",
                "width": width, "height": height, "sharpness": float(sharpness)}
    except Exception:
        return "Low"


# ============================================================
# PAGE + HEADER BAND
# ============================================================

st.set_page_config(page_title="Bottle Upload", layout="wide")
style.inject_css()

with st.container(key="hero"):
    title_col, refresh_col = st.columns([6, 1], vertical_alignment="center")
    with title_col:
        st.markdown(
            '<div class="hero-title">Bottle Upload</div>'
            f'<div class="hero-caption">Backend monitor · Last refreshed '
            f'{datetime.now().strftime("%d-%m-%Y %H:%M:%S")}</div>',
            unsafe_allow_html=True)
    with refresh_col:
        if st.button("Refresh", width="stretch"):
            load_bottles.clear()
            get_bottle_params.clear()
            load_width_depth.clear()
            check_image_quality.clear()
            st.rerun()

headers = {
    "Authorization": f"Bearer {st.secrets['api_token']}",
    "X-Tenant-ID": st.secrets["tenant_id"],
    "Accept": "application/json",
}


# ============================================================
# LOAD DATA
# ============================================================

try:
    with st.spinner("Loading bottle list and suppliers..."):
        bottles, supplier_of = load_bottles(headers, tuple((s["number"], s["name"]) for s in SUPPLIERS))
    no_diameter = tuple(sorted(b["uuid"] for b in bottles if not b.get("diameter")))
    with st.sidebar:
        style.section_label("Data")
        load_wd = st.checkbox(
            f"Check width/depth of the {len(no_diameter)} bottles without diameter",
            help="Width/depth are not in the bottle list; this opens each of these bottles "
                 "(~6 s each on the backend, takes several minutes the first time).")
    if load_wd:
        with st.spinner(f"Loading width/depth for {len(no_diameter)} bottles without a diameter..."):
            width_depth = load_width_depth(headers, no_diameter)
    else:
        width_depth = {u: "skipped" for u in no_diameter}
except Exception as e:
    st.error(f"Could not load the bottles: {e}")
    st.stop()

df = pd.DataFrame([get_full_bottle(b, supplier_of.get(b["uuid"]), width_depth) for b in bottles])

failed = sum(1 for v in width_depth.values() if v is None)
if failed:
    st.warning(f"Width/depth could not be loaded for {failed} bottles (backend errors). "
               "Press Refresh to try again.")


# ============================================================
# KPI ROW
# ============================================================

total = len(bottles)
ready = sum(bool(b.get("isReadyForConfiguration")) for b in bottles)
not_ready = total - ready
without_image = int((df["Has Image"] == NO).sum())
ready_share = ready / total * 100 if total else 0

style.section_label("Overview")
style.kpi_row([
    {"label": "Not Ready", "value": f"{not_ready}", "hero": True,
     "color": "status-warn" if not_ready > 0 else None},
    {"label": "Ready", "value": f'{ready} <span class="share">· {ready_share:.0f}%</span>'},
    {"label": "Total Bottles", "value": f"{total}"},
    {"label": "Without Image", "value": f"{without_image}",
     "color": "status-critical" if without_image > 0 else None},
])
st.space("large")


# ============================================================
# SUPPLIER OVERVIEW  (sorted: worst upload % first)
# ============================================================

supplier_counts = df["Supplier"].value_counts()
sup_rows = []
for s in SUPPLIERS:
    uploaded = int(supplier_counts.get(s["name"], 0))
    pct = uploaded / s["total"] * 100 if s["total"] else 0
    sup_rows.append({"name": s["name"], "uploaded": uploaded, "total": s["total"],
                     "pct": pct, "number": s["number"]})
sup_rows.sort(key=lambda r: r["pct"])

unknown = {k: int(v) for k, v in supplier_counts.items()
           if k not in {s["name"] for s in SUPPLIERS}}

style.section_label("Suppliers · upload progress")
style.supplier_list(sup_rows, unknown)
st.space("large")


# ============================================================
# FILTERS  (same logic as v2)
# ============================================================

with st.sidebar:
    st.space("small")
    style.section_label("Filter")
    supplier_options = sorted(df["Supplier"].dropna().unique())
    chosen_suppliers = st.multiselect("Supplier", supplier_options)
    readiness = st.radio("Configuration", ["All", "Ready", "Not Ready"], horizontal=True)
    missing = st.multiselect("Missing", ["Has Image", "Has Categories", "Has Printing Area",
                                         "Has Price", "Has Lids"])
    search = st.text_input("Search name / article no.")

view = df
if chosen_suppliers:
    view = view[view["Supplier"].isin(chosen_suppliers)]
if readiness == "Ready":
    view = view[view["Ready for Configuration"] == READY]
elif readiness == "Not Ready":
    view = view[view["Ready for Configuration"] == NOT_READY]
for col in missing:
    view = view[view[col] == NO]
if search:
    s = search.strip().lower()
    view = view[view["Name"].fillna("").str.lower().str.contains(s, regex=False)
                | view["Article No"].fillna("").astype(str).str.lower().str.contains(s, regex=False)]


# ============================================================
# TABLE + PREVIEW
# ============================================================

STATUS_COLUMNS = [
    "Height", "Diameter", "Width", "Depth", "Volume",
    "Has Image", "Has Categories",
    "Has Printing Area", "PA Name", "PA Width", "PA Height", "PA Image",
    "Has Price", "Has Lids", "Ready for Configuration",
]
DISPLAY_COLUMNS = ["PPP Art No", "Name", "Article No", "Supplier"] + STATUS_COLUMNS

left, right = st.columns([3, 1], gap="large")

with left:
    style.section_label(f"Bottles · {len(view)} of {len(df)}")
    table_df = view[["UUID"] + DISPLAY_COLUMNS].reset_index(drop=True)

    styler = (table_df.style
              .map(lambda v: f"color: {style.status_hex(v)}", subset=STATUS_COLUMNS)
              .format(lambda v: f"■ {v}", subset=STATUS_COLUMNS))

    col_cfg = {c: st.column_config.TextColumn(c.upper(), width="small") for c in STATUS_COLUMNS}
    col_cfg.update({
        "PPP Art No": st.column_config.TextColumn("PPP ART NO", pinned=True, width="small"),
        "Name": st.column_config.TextColumn("NAME", width="medium"),
        "Article No": st.column_config.TextColumn("ARTICLE NO", width="small"),
        "Supplier": st.column_config.TextColumn("SUPPLIER", width="small"),
        "Ready for Configuration": st.column_config.TextColumn("READY", width="small"),
    })

    event = st.dataframe(
        styler,
        column_order=DISPLAY_COLUMNS,      # UUID stays hidden
        column_config=col_cfg,
        hide_index=True,
        height=700,
        on_select="rerun",
        selection_mode="single-row",
        key="bottle_table",
    )

with right:
    style.section_label("Bottle preview")

    rows_selected = event.selection.rows if event is not None else []
    if not rows_selected:
        style.empty_card("Select a bottle from the table.")
    else:
        row = table_df.iloc[rows_selected[0]]
        row = df[df["UUID"] == row["UUID"]].iloc[0]

        style.product_card(row["Name"], row["PPP Art No"], row["Article No"], row["Image URL"])

        # one detail call for the selected bottle only (cached)
        try:
            d = get_bottle_params(headers, row["UUID"])
        except Exception:
            d = {}

        def measured(k, unit=""):
            v = d.get(k)
            if isinstance(v, (int, float)) and v:
                return f"{v:g} {unit}".rstrip(), YES
            return "missing", NO

        fields = [(label, *measured(k, unit)) for label, k, unit in (
            ("Height", "height", "mm"), ("Diameter", "diameter", "mm"),
            ("Width", "width", "mm"), ("Depth", "depth", "mm"),
            ("Volume", "volume", "ml"), ("Weight", "weight", "g"))]
        fields.append(("Mouth", d.get("mouthName") or "missing", YES if d.get("mouthName") else NO))
        fields.append(("Image", row["Has Image"], row["Has Image"]))
        fields.append(("Categories", row["Has Categories"], row["Has Categories"]))
        style.checklist(fields, heading="Fields")

        style.checklist([("Supplier", row["Supplier"], None),
                         ("Article no.", row["Article No"] or "-", None)],
                        heading="Supplier")

        style.checklist([(label, row[key], row[key]) for label, key in (
            ("Printing area", "Has Printing Area"), ("PA name", "PA Name"),
            ("PA width", "PA Width"), ("PA height", "PA Height"), ("PA image", "PA Image"))],
            heading="Printing area")

        if row["Image URL"]:
            q = check_image_quality(row["Image URL"])
            if isinstance(q, dict):
                img_rows = [("Quality", q["quality"], q["quality"]),
                            ("Resolution", f"{q['width']} × {q['height']}", None),
                            ("Sharpness", f"{q['sharpness']:.1f}", None)]
            else:
                img_rows = [("Quality", q, q)]
        else:
            img_rows = [("Quality", "No Image", "No Image")]
        style.checklist(img_rows, heading="Image")

        style.checklist([(label, row[key], row[key]) for label, key in (
            ("Price", "Has Price"), ("Lids", "Has Lids"),
            ("Configuration", "Ready for Configuration"))],
            heading="Status")
