# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""ဆန်းနက္ခတ် — Sann Nakhat demo pilot (Streamlit entry point).

Calculation data only; no predictions or interpretations.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from zoneinfo import available_timezones

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import rendering as R  # noqa: E402
from core.astronomy import AstronomyError  # noqa: E402
from core.calculator import BirthInput, InputError, calculate  # noqa: E402
from core.engine import RuleError  # noqa: E402
from core.resources import (ResourceSet, default_profile_id, list_profiles, load_example,  # noqa: E402
                            load_locations, load_release, load_ui_text)

st.set_page_config(page_title="ဆန်းနက္ခတ် — Sann Nakhat", page_icon="✶", layout="wide")


@st.cache_data
def _static():
    return (load_ui_text(), load_example(), load_locations(), list_profiles(), default_profile_id(),
            sorted(available_timezones()), load_release())


def _df(rows, **kw):
    """Dataframe sized to show all rows (capped), so tables print and read without inner scrolling."""
    st.dataframe(rows, height=min(36 * (len(rows) + 1) + 4, 800), **kw)


@st.cache_resource
def _resources(profile_id: str) -> ResourceSet:
    return ResourceSet(profile_id)


ui, example, locs, profiles, default_pid, all_tz, release = _static()
loc_by_id = {l["id"]: l for l in locs["locations"]}
prof_by_id = {p["profile_id"]: p for p in profiles}
ss = st.session_state

st.markdown(f"""<style>
html, body, [class*="css"], .stMarkdown, .stDataFrame, button, input, label {{font-family: {R.FONT_STACK};}}
.block-container {{padding-top: 1.5rem; max-width: 1100px;}}
.sn-sub {{color:#5b4a2f; margin-top:-0.6rem;}}
@media print {{ header, [data-testid="stSidebar"], [data-testid="stToolbar"], .stButton, .stDownloadButton {{display:none !important;}} }}
</style>""", unsafe_allow_html=True)


# ---------------------------------------------------------------- state & callbacks
def _apply_location():
    l = loc_by_id.get(ss.place_id)
    if l:
        ss.lat, ss.lon, ss.tz, ss.place_name = l["lat"], l["lon"], l["tz"], f"{l['name_my']} ({l['name_en']})"


def _manual_coords():
    ss.place_id = "manual"


def _init():
    ex_loc = loc_by_id[example["location_id"]]
    ss.birth_date = date.fromisoformat(example["date"])
    ss.birth_time = example["time"]
    ss.place_id = ex_loc["id"]
    ss.tz = example["tz"]
    ss.profile_id = example["profile_id"]
    _apply_location()
    ss.initialised = True


if "initialised" not in ss:
    _init()


def _settings_for(pid: str) -> dict:
    return {k: ss.get(f"opt_{pid}_{k}") for k in ("ayanamsa", "node", "ephemeris_mode", "sunrise")}


def _run():
    b = BirthInput(date=ss.birth_date, time_text=ss.birth_time, lat=ss.lat, lon=ss.lon, tz=ss.tz,
                   place=ss.place_name, profile_id=ss.profile_id, settings=_settings_for(ss.profile_id))
    ss.error = None
    try:
        ss.result = calculate(b, _resources(ss.profile_id))
    except InputError as e:
        ss.result, ss.error = None, (ui["input_error"], e.errors)
    except (AstronomyError, RuleError) as e:
        ss.result, ss.error = None, (ui["calc_error"], [str(e)])


# ---------------------------------------------------------------- header
st.title(ui["title"])
st.markdown(f'<div class="sn-sub">{ui["subtitle"]}</div>', unsafe_allow_html=True)
st.caption(ui["disclaimer"])
st.info(f"v{release['version']} · {release['status_my']}  \n{release['status_en']}")

# ---------------------------------------------------------------- input
with st.expander(ui["input_header"], expanded=True):
    st.caption(ui["example_note"])
    rng = prof_by_id[default_pid]["supported_range"]
    c1, c2 = st.columns(2)
    c1.date_input(ui["birth_date"], key="birth_date", min_value=date.fromisoformat(rng["date_min"]),
                  max_value=date.fromisoformat(rng["date_max"]), format="YYYY-MM-DD")
    c2.text_input(ui["birth_time"], key="birth_time", placeholder="09:30:00")
    c3, c4 = st.columns(2)
    c3.selectbox(ui["birthplace"], [*loc_by_id, "manual"], key="place_id", on_change=_apply_location,
                 format_func=lambda i: ui["manual_place"] if i == "manual" else f"{loc_by_id[i]['name_my']} ({loc_by_id[i]['name_en']})")
    c4.text_input(ui["place_name"], key="place_name")
    c5, c6, c7 = st.columns(3)
    c5.number_input(ui["latitude"], key="lat", min_value=rng["latitude_min"], max_value=rng["latitude_max"],
                    step=0.0001, format="%.4f", on_change=_manual_coords)
    c6.number_input(ui["longitude"], key="lon", min_value=rng["longitude_min"], max_value=rng["longitude_max"],
                    step=0.0001, format="%.4f", on_change=_manual_coords)
    c7.selectbox(ui["timezone"], all_tz, key="tz")
    st.caption(locs["note_en"])
    st.selectbox(ui["profile"], list(prof_by_id), key="profile_id",
                 format_func=lambda p: f"{prof_by_id[p]['name_my']} — {prof_by_id[p]['status_my']}")
    prof = prof_by_id[ss.profile_id]
    if prof.get("calculation_enabled"):
        with st.expander(ui["advanced"]):
            opts, defs = prof["astronomy"]["options"], prof["astronomy"]["defaults"]
            a1, a2 = st.columns(2)
            for col, k in ((a1, "ayanamsa"), (a2, "node"), (a1, "ephemeris_mode"), (a2, "sunrise")):
                col.selectbox(ui[k], opts[k], index=opts[k].index(defs[k]), key=f"opt_{ss.profile_id}_{k}",
                              format_func=lambda v: ui["opt"].get(v, v))
    st.button(ui["calculate"], type="primary", on_click=_run, width="stretch")

if "result" not in ss and "error" not in ss:
    _run()

# ---------------------------------------------------------------- results
if ss.get("error"):
    title, errs = ss.error
    st.error(title + "\n\n" + "\n".join(f"- {e}" for e in errs))

res = ss.get("result")
tabs = st.tabs(ui["tabs"])
sann_tab, info_tab = tabs[5], tabs[6]

with sann_tab:
    st.subheader(ui["sann_header"])
    for p in profiles:
        if p.get("calculation_enabled"):
            continue
        st.markdown(f"**{p['name_my']}** — {p['status_my']}  \n*{p['name_en']} — {p['status_en']}*")
        for line in p["limitations_my"] + p["limitations_en"]:
            st.markdown(f"- {line}")

if res and not res.get("calculated"):
    p = res["profile"]
    for t in [*tabs[:5], info_tab]:
        with t:
            st.warning(f"{ui['profile_unavailable']}: **{p['name_my']}** — {p['status_my']}")
            for line in p["limitations_my"]:
                st.markdown(f"- {line}")

elif res:
    rs = _resources(res["profile"]["profile_id"])
    svg = R.chart_svg(res, rs.layout.data, ui, rs.label("terms", rs.layout.data["ascendant_term_id"]))
    with tabs[0]:
        left, right = st.columns([3, 2])
        with left:
            st.markdown(svg, unsafe_allow_html=True)
        with right:
            i = res["input"]
            st.markdown(f"**{ui['info']['local']}:** {i['local']}  \n**{ui['info']['utc']}:** {i['utc']}  \n"
                        f"**{ui['info']['place']}:** {i['place']}  \n**{ui['info']['coords']}:** {i['lat']:.4f}, {i['lon']:.4f} ({i['tz']})  \n"
                        f"**{ui['info']['profile']}:** {res['profile']['name_my']} — {res['profile']['status_my']}  \n"
                        f"**{ui['info']['ephemeris']}:** {res['astro']['ephemeris_mode_used']}  \n"
                        f"**{ui['info']['ayanamsa']}:** {res['astro']['ayanamsa']} {res['astro']['ayanamsa_dms']}")
            if res["warnings"]:
                st.warning(ui["warnings"] + ":\n\n" + "\n".join(f"- {w}" for w in res["warnings"]))
            st.download_button(ui["print"], R.report_html(res, svg, ui, release).encode("utf-8"),
                               file_name="sann_nakhat_report.html", mime="text/html", width="stretch")
            st.caption(ui["print_help"])
        st.caption(ui["label_note"])
    with tabs[1]:
        _df(R.planet_rows(res, ui), hide_index=True, width="stretch")
        st.caption(ui["label_note"])
    with tabs[2]:
        _df(R.nakshatra_rows(res, ui), hide_index=True, width="stretch")
    with tabs[3]:
        _df(R.bhava_rows(res, ui), hide_index=True, width="stretch")
        st.caption("Whole-sign houses from the Lagna rasi (SRC-002 §1.3.3, BHAVA-001/002).")
    with tabs[4]:
        _df(R.panchanga_rows(res, ui), hide_index=True, width="stretch")
        st.caption("Tithi/Yoga/Karana at the birth moment; weekday and Hora from the most recent local sunrise.")
    with info_tab:
        a, r = res["astro"], res["resources"]
        st.markdown(f"**{ui['info']['profile']}:** {res['profile']['name_en']} (v{r['profile']['version']}) — {res['profile']['status_en']}")
        st.markdown(f"**{ui['info']['rule_pack']}:** `{r['rule_pack']['id']}` v{r['rule_pack']['version']} · status `{r['rule_pack']['status']}` · "
                    f"schema {r['rule_pack']['schema_version']} · {r['rule_pack']['rules']} rules")
        st.markdown(f"**{ui['info']['ephemeris']}:** {a['provider']} · requested `{a['ephemeris_mode_requested']}` · used `{a['ephemeris_mode_used']}`  \n"
                    f"**{ui['info']['ayanamsa']}:** {a['ayanamsa']} ({a['ayanamsa_setting']}) = {a['ayanamsa_deg']:.6f}° → {a['ayanamsa_dms']}  \n"
                    f"**{ui['info']['node']}:** {a['node']}  ·  **{ui['info']['sunrise_conv']}:** {a['sunrise_convention']}  \n"
                    f"JD(UT) {a['jd_ut']:.6f} · JD(TT) {a['jd_tt']:.6f} · degrees→arcseconds: {a['arcsecond_conversion']}")
        st.markdown(f"**{ui['info']['conventions']}**")
        for c in res["profile"]["conventions_en"]:
            st.markdown(f"- {c}")
        st.markdown(f"**{ui['info']['fingerprints']}**")
        _df([
            {"resource": "profile", "path": r["profile"]["path"], "version": r["profile"]["version"], "sha256 (raw bytes)": r["profile"]["sha256"]},
            {"resource": "rule pack", "path": r["rule_pack"]["path"], "version": r["rule_pack"]["version"], "sha256 (raw bytes)": r["rule_pack"]["sha256_raw"]},
            {"resource": "rule pack (legacy v0.2 canonical)", "path": r["rule_pack"]["path"], "version": r["rule_pack"]["version"], "sha256 (raw bytes)": r["rule_pack"]["sha256_legacy_canonical"]},
            {"resource": "terminology", "path": r["terminology"]["path"], "version": r["terminology"]["version"], "sha256 (raw bytes)": r["terminology"]["sha256"]},
            {"resource": "chart layout", "path": r["chart_layout"]["path"], "version": r["chart_layout"]["version"], "sha256 (raw bytes)": r["chart_layout"]["sha256"]},
        ], hide_index=True, width="stretch")
        st.markdown(f"**{ui['info']['trace']}** ({len(res['trace'])})")
        _df(R.trace_rows(res), hide_index=True, width="stretch")
        st.markdown(f"**{ui['info']['sources']}:** SRC-002 — P.V.R. Narasimha Rao, *Vedic Astrology: An Integrated Approach* (2000), Chapter 1. "
                    "Positions: Swiss Ephemeris © Astrodienst AG (see licence notice in README).")
        st.markdown(f"**{ui['limitations']}**")
        for line in res["profile"]["limitations_my"] + res["profile"]["limitations_en"]:
            st.markdown(f"- {line}")

# ---------------------------------------------------------------- footer (AGPL source offer)
st.divider()
st.markdown(f"ဆန်းနက္ခတ် Sann Nakhat **v{release['version']}** · {release['status_en']}  \n"
            f"License: [{release['license']}]({release['license_url']}) · "
            f"**Source code / ရင်းမြစ်ကုဒ်: [{release['source_url']}]({release['source_url']})**  \n"
            "Planetary positions: Swiss Ephemeris © Astrodienst AG, via pyswisseph (AGPL-3.0). No predictions or interpretations.")
