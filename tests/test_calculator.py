# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""Calculator: time conversion, validation, and rule outputs re-derived independently."""
from datetime import date, datetime, timezone

import pytest

from core.calculator import BirthInput, InputError, calculate, local_to_utc, parse_time
from core.resources import ResourceSet

YGN = dict(lat=16.8409, lon=96.1735, tz="Asia/Yangon", place="Yangon")
VIMSOTTARI = ["Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury"]  # SRC-002 Table 2 order
CHALDEAN = ["Saturn", "Jupiter", "Mars", "Sun", "Venus", "Mercury", "Moon"]
WEEKDAY_LORD = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]  # Sunday..Saturday


@pytest.fixture(scope="module")
def rs():
    return ResourceSet("vedic_rao_2000")


def calc(rs, d, t, **kw):
    args = {**YGN, **kw}
    return calculate(BirthInput(d, t, args["lat"], args["lon"], args["tz"], args["place"], settings=kw.get("settings", {})), rs)


# ------------------------------------------------------------- local time -> UTC
@pytest.mark.parametrize("d,t,tz,utc", [
    (date(1990, 4, 15), "09:30:00", "Asia/Yangon", datetime(1990, 4, 15, 3, 0, tzinfo=timezone.utc)),   # +06:30
    (date(1943, 6, 1), "12:00", "Asia/Yangon", datetime(1943, 6, 1, 3, 0, tzinfo=timezone.utc)),        # +09:00 (1942–45)
    (date(1930, 1, 1), "06:30", "Asia/Yangon", datetime(1930, 1, 1, 0, 0, tzinfo=timezone.utc)),        # +06:30
    (date(2024, 1, 1), "00:15", "Asia/Yangon", datetime(2023, 12, 31, 17, 45, tzinfo=timezone.utc)),    # date rollover
    (date(2020, 5, 5), "10:00", "Asia/Kolkata", datetime(2020, 5, 5, 4, 30, tzinfo=timezone.utc)),
    (date(2021, 7, 1), "12:00", "America/New_York", datetime(2021, 7, 1, 16, 0, tzinfo=timezone.utc))])  # DST
def test_local_to_utc(d, t, tz, utc):
    assert local_to_utc(d, parse_time(t), tz)[1] == utc


def test_dst_gap_and_ambiguous_rejected():
    with pytest.raises(InputError):
        local_to_utc(date(2021, 3, 14), parse_time("02:30"), "America/New_York")
    with pytest.raises(InputError):
        local_to_utc(date(2021, 11, 7), parse_time("01:30"), "America/New_York")


# ------------------------------------------------------------- invalid inputs
@pytest.mark.parametrize("kw", [
    dict(t="25:00"), dict(t="12:60"), dict(t="abc"), dict(t=""), dict(t="12:00:60"),
    dict(lat=70.0), dict(lat=-91.0), dict(lon=181.0), dict(lat=float("nan")), dict(lat=None),
    dict(tz="Mars/Base"), dict(d=date(1899, 12, 31)), dict(d=date(2101, 1, 1)),
    dict(settings={"node": "osculating"}), dict(settings={"ephemeris_mode": "jpl"})])
def test_invalid_inputs(rs, kw):
    d = kw.pop("d", date(1990, 4, 15)); t = kw.pop("t", "09:30")
    with pytest.raises(InputError):
        calc(rs, d, t, **kw)


# ------------------------------------------------------------- independent re-derivation
CASES = [(date(1990, 4, 15), "09:30:00", {}), (date(1990, 4, 15), "04:00:00", {}), (date(1955, 11, 30), "23:59:59", {}),
         (date(2024, 4, 9), "01:00", {}), (date(2008, 2, 29), "13:13:13", dict(lat=21.9588, lon=96.0891)),
         (date(1999, 12, 31), "18:00", dict(lat=25.3833, lon=97.3964, settings={"node": "true", "sunrise": "hindu_rising"}))]


@pytest.mark.parametrize("d,t,kw", CASES)
def test_rasi_nakshatra_pada_bhava(rs, d, t, kw):
    r = calc(rs, d, t, **kw)
    asc = next(b for b in r["bodies"] if b["key"] == "asc")
    assert asc["rasi"] == r["ascendant_rasi"] and asc["house"] == 1
    for b in r["bodies"]:
        lon = b["sidereal_arcsec"]
        assert 0 <= lon < 1_296_000
        assert b["rasi"] == lon // 108000 + 1
        assert b["rasi_offset_arcsec"] == lon % 108000
        assert b["nakshatra"] == lon // 48000 + 1
        assert b["pada"] == (lon % 48000) // 12000 + 1
        assert b["nakshatra_lord_label"]["src"] == VIMSOTTARI[(b["nakshatra"] - 1) % 9]
        assert b["house"] == (b["rasi"] - r["ascendant_rasi"]) % 12 + 1
        assert abs(b["provider_sidereal_diff_arcsec"]) <= 1.5  # rule-pack AYAN-001 vs Swiss sidereal output
    for h in r["houses"]:
        assert h["rasi"] == (r["ascendant_rasi"] + h["house"] - 2) % 12 + 1
    assert sorted(k for h in r["houses"] for k in h["occupants"]) == list(range(1, 10))


@pytest.mark.parametrize("d,t,kw", CASES)
def test_rahu_ketu_opposition(rs, d, t, kw):
    r = calc(rs, d, t, **kw)
    by = {b["key"]: b for b in r["bodies"]}
    assert (by[9]["sidereal_arcsec"] - by[8]["sidereal_arcsec"]) % 1_296_000 == 648_000
    assert by[9]["house"] == (by[8]["house"] + 5) % 12 + 1


@pytest.mark.parametrize("d,t,kw", CASES)
def test_panchanga_and_hora(rs, d, t, kw):
    r = calc(rs, d, t, **kw)
    by = {b["key"]: b["sidereal_arcsec"] for b in r["bodies"]}
    p = r["panchanga"]
    elong = (by[2] - by[1]) % 1_296_000
    assert p["tithi"] == elong // 43200 + 1
    assert p["paksha"] == (1 if p["tithi"] <= 15 else 2) and p["paksha_tithi"] == (p["tithi"] - 1) % 15 + 1
    assert p["yoga"] == ((by[2] + by[1]) % 1_296_000) // 48000 + 1
    assert p["karana_slot"] == elong // 21600 + 1
    assert 0 <= p["elapsed_seconds"] < p["day_duration_seconds"]
    assert p["hora"] == 24 * p["elapsed_seconds"] // p["day_duration_seconds"] + 1
    sunrise_lord = WEEKDAY_LORD[p["weekday"] - 1]
    expected = CHALDEAN[(CHALDEAN.index(sunrise_lord) + p["hora"] - 1) % 7]
    assert p["hora_lord_label"]["src"] == expected
    fi = datetime.fromisoformat
    assert fi(p["sunrise_local"]) <= fi(r["input"]["local"]) < fi(p["next_sunrise_local"])


def test_fictional_example_known_calendar_facts(rs):
    r = calc(rs, date(1990, 4, 15), "09:30:00")
    p = r["panchanga"]
    assert p["weekday_label"]["src"] == "Sunday"  # 1990-04-15 was a Sunday; birth is after sunrise
    assert p["paksha"] == 2  # full moon was 1990-04-10, so waning fortnight


def test_birth_before_sunrise_uses_previous_vedic_day(rs):
    r = calc(rs, date(1990, 4, 15), "04:00:00")  # before ~05:50 sunrise
    assert r["panchanga"]["weekday_label"]["src"] == "Saturday"
    assert r["panchanga"]["sunrise_local"].startswith("1990-04-14")


def test_tithi_around_known_new_moon(rs):
    # New moon 2024-04-08 18:21 UTC (total solar eclipse day).
    before = calc(rs, date(2024, 4, 8), "17:30", tz="UTC")
    after = calc(rs, date(2024, 4, 8), "19:15", tz="UTC")
    assert before["panchanga"]["tithi"] == 30 and after["panchanga"]["tithi"] == 1


def test_all_16_rules_used_and_traced(rs):
    r = calc(rs, date(1990, 4, 15), "09:30:00")
    assert {e["rule_id"] for e in r["trace"]} == set(r["profile"]["rule_bindings"].values())
    assert len(set(r["profile"]["rule_bindings"].values())) == 16
    assert r["astro"]["ephemeris_mode_used"] == "moshier"
    assert r["resources"]["rule_pack"]["sha256_legacy_canonical"] == "6dff0a1fce54d126410b2ffbf5620594875f698cfe671719ca99412f79c8fde5"


@pytest.mark.parametrize("pid", ["sann", "traditional_burmese"])
def test_unavailable_profiles_never_substitute_vedic(pid):
    rs2 = ResourceSet(pid)
    assert rs2.engine is None and "rule_pack" not in rs2.profile.data
    r = calculate(BirthInput(date(1990, 4, 15), "09:30", 16.84, 96.17, "Asia/Yangon", profile_id=pid), rs2)
    assert r["calculated"] is False and r["status"] in ("awaiting_sources", "not_implemented")
