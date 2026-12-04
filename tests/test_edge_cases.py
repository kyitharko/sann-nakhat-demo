# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""Final calculation edge cases: pre-sunrise births, Hora across midnight, 360° rounding,
ayanamsa consistency, and table/SVG consistency."""
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta

import pytest

from core import rendering as R
from core.astronomy import SwissEphemerisProvider
from core.calculator import CIRCLE, BirthInput, calculate, to_arcsec
from core.resources import ResourceSet, load_ui_text

UI = load_ui_text()
NS = "{http://www.w3.org/2000/svg}"
YGN = (16.8409, 96.1735, "Asia/Yangon")


@pytest.fixture(scope="module")
def rs():
    return ResourceSet("vedic_rao_2000")


def calc(rs, d, t, settings=None, provider=None, lat=YGN[0], lon=YGN[1], tz=YGN[2]):
    return calculate(BirthInput(d, t, lat, lon, tz, "test", settings=settings or {}), rs, provider=provider)


def by_key(res):
    return {b["key"]: b for b in res["bodies"]}


# ------------------------------------------------------------- birth before local sunrise
@pytest.mark.parametrize("d", [date(1990, 4, 15), date(2000, 1, 1), date(2024, 6, 21), date(1965, 12, 31)])
def test_birth_before_sunrise(rs, d):
    early = calc(rs, d, "03:00:00")
    later = calc(rs, d, "12:00:00")
    pe, pl = early["panchanga"], later["panchanga"]
    assert pe["sunrise_local"][:10] == (d - timedelta(days=1)).isoformat()
    assert pl["sunrise_local"][:10] == d.isoformat()
    assert pe["weekday"] == (pl["weekday"] - 2) % 7 + 1  # previous weekday
    assert pe["next_sunrise_local"] == pl["sunrise_local"]
    assert 18 <= pe["hora"] <= 24  # late in the previous Vedic day


# ------------------------------------------------------------- Hora across local midnight
@pytest.mark.parametrize("d", [date(1990, 4, 15), date(2023, 12, 31), date(2008, 2, 28)])
def test_hora_across_midnight(rs, d):
    before = calc(rs, d, "23:59:59")["panchanga"]
    after = calc(rs, d + timedelta(days=1), "00:00:00")["panchanga"]
    assert before["sunrise_local"] == after["sunrise_local"]  # same Vedic day
    assert before["weekday"] == after["weekday"]
    assert after["elapsed_seconds"] - before["elapsed_seconds"] == 1
    assert after["hora"] - before["hora"] in (0, 1)
    assert 17 <= before["hora"] <= 20


# ------------------------------------------------------------- 360° rounding
def test_to_arcsec_wraps_at_360():
    assert to_arcsec(359.9999999, "round_nearest") == 0
    assert to_arcsec(360.0, "round_nearest") == 0
    assert to_arcsec(359.9998, "round_nearest") == 1_295_999
    assert to_arcsec(-1e-9, "round_nearest") == 0
    assert to_arcsec(-0.001, "round_nearest") == CIRCLE - 4
    assert to_arcsec(359.99999, "floor") == 1_295_999


class BoundaryProvider(SwissEphemerisProvider):
    """Real snapshot with selected tropical longitudes / ayanamsa forced to boundary values."""

    def __init__(self, overrides, ayanamsa=None, asc=None):
        super().__init__()
        self.overrides, self.ayan, self.asc = overrides, ayanamsa, asc

    def compute(self, *a, **kw):
        s = super().compute(*a, **kw)
        for key, deg in self.overrides.items():
            s.bodies[key].tropical_deg = deg
            s.bodies[key].sidereal_check_deg = (deg - (self.ayan if self.ayan is not None else s.ayanamsa_deg)) % 360
        if self.ayan is not None:
            s.ayanamsa_deg = self.ayan
        if self.asc is not None:
            s.ascendant_tropical_deg = self.asc
            s.ascendant_sidereal_check_deg = (self.asc - s.ayanamsa_deg) % 360
        return s


def test_sidereal_wraps_at_360_end_to_end(rs):
    prov = BoundaryProvider({"sun": 359.99999999, "lunar_node": 359.9999999, "moon": 0.1, "mars": 23.0},
                            ayanamsa=23.0, asc=0.0)
    res = calc(rs, date(2000, 1, 1), "12:00", provider=prov)
    b = by_key(res)
    assert b[1]["sidereal_arcsec"] == 337 * 3600  # tropical 359.99999999° rounds to 0", minus 23° -> 337°
    assert b[1]["rasi"] == 12 and b[1]["nakshatra"] == 26  # Pisces / Uttaraabhaadra
    assert b[3]["sidereal_arcsec"] == 0 and b[3]["rasi"] == 1 and b[3]["nakshatra"] == 1 and b[3]["pada"] == 1  # Mars at exactly 0°
    assert b[2]["sidereal_arcsec"] == 1_213_560  # 0.1° - 23° wraps to 337.1°
    assert (b[9]["sidereal_arcsec"] - b[8]["sidereal_arcsec"]) % CIRCLE == CIRCLE // 2
    assert all(0 <= x["sidereal_arcsec"] < CIRCLE for x in res["bodies"])
    assert b["asc"]["rasi"] == 12 and res["ascendant_rasi"] == 12
    assert any("boundary" in w for w in res["warnings"])  # Mars at exactly 0° flagged


def test_rounding_up_to_360_gives_aries(rs):
    prov = BoundaryProvider({"mars": 22.99999}, ayanamsa=23.0)  # sidereal 359°59'59.964" before rounding
    b = by_key(calc(rs, date(2000, 1, 1), "12:00", provider=prov))
    assert b[3]["sidereal_arcsec"] == 0 and b[3]["rasi"] == 1  # rounds to 0°, never 360°


# ------------------------------------------------------------- ayanamsa consistency
AYANAMSAS = ["LAHIRI", "LAHIRI_1940", "LAHIRI_VP285", "LAHIRI_ICRC"]


@pytest.mark.parametrize("ayan", AYANAMSAS)
def test_selected_ayanamsa_used_everywhere(rs, ayan):
    res = calc(rs, date(1990, 4, 15), "09:30:00", settings={"ayanamsa": ayan})
    a = res["astro"]
    assert a["ayanamsa_setting"] == ayan
    assert a["ayanamsa_arcsec"] == round(a["ayanamsa_deg"] * 3600)
    for b in res["bodies"]:
        assert b["sidereal_arcsec"] == (round(b["tropical_deg"] * 3600) - a["ayanamsa_arcsec"]) % CIRCLE or b["derived"]
        assert abs(b["provider_sidereal_diff_arcsec"]) <= 1.5  # Swiss sidereal output with the same mode agrees
    svg = R.chart_svg(res, rs.layout.data, UI, rs.label("terms", 6))
    assert f"{a['ayanamsa']} {a['ayanamsa_dms']}" in svg  # chart shows the ayanamsa actually used
    html = R.report_html(res, svg, UI)
    assert a["ayanamsa_dms"] in html


def test_ayanamsa_switch_shifts_all_bodies_equally(rs):
    base = calc(rs, date(1990, 4, 15), "09:30:00", settings={"ayanamsa": "LAHIRI"})
    for ayan in AYANAMSAS[1:]:
        other = calc(rs, date(1990, 4, 15), "09:30:00", settings={"ayanamsa": ayan})
        delta = (base["astro"]["ayanamsa_arcsec"] - other["astro"]["ayanamsa_arcsec"]) % CIRCLE
        for b0, b1 in zip(base["bodies"], other["bodies"]):
            assert (b1["sidereal_arcsec"] - b0["sidereal_arcsec"]) % CIRCLE == delta


# ------------------------------------------------------------- planetary table vs SVG chart
DATES = [(date(1990, 4, 15), "09:30:00"), (date(1975, 1, 1), "00:00"), (date(2030, 8, 8), "18:45"),
         (date(1999, 12, 31), "23:59:59"), (date(2012, 6, 15), "05:00")]


@pytest.mark.parametrize("d,t", DATES)
def test_table_matches_svg(rs, d, t):
    res = calc(rs, d, t)
    asc_label = rs.label("terms", 6)
    svg = R.chart_svg(res, rs.layout.data, UI, asc_label)
    texts = {e.attrib["data-body"]: (int(e.attrib["data-rasi"]), e.text) for e in ET.fromstring(svg).iter(f"{NS}text") if "data-body" in e.attrib}
    rows = R.planet_rows(res, UI)
    c = UI["col"]
    assert len(texts) == len(rows) == 10
    for b, row in zip(res["bodies"], rows):
        rasi, text = texts[str(b["key"])]
        name = asc_label if b["key"] == "asc" else b["name"]
        assert rasi == b["rasi"] and row[c["rasi"]].startswith(f"{b['rasi']} ·")
        # chart shows degrees+minutes of the same in-rasi offset the table shows (table adds seconds)
        m = re.fullmatch(rf"{re.escape(name['my'] or name['src'])} (\d+)°(\d\d)′( R)?", text)
        assert m, text
        assert row[c["in_rasi"]].startswith(f"{m.group(1)}°{m.group(2)}′")
        assert bool(m.group(3)) == (row[c["retro"]] == "R")
