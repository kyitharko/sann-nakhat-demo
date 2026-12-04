# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""Astronomical provider checks against INDEPENDENT reference values/algorithms.

These are software checks with tolerances, not a professional validation.
Reference values:
* Meeus, *Astronomical Algorithms* (2nd ed.), Example 47.a (Moon, 1992-04-12 0h TD:
  geometric λ = 133.162655°, Δψ = +0.004610°, so apparent λ = 133.167265°) and Example 25.b (Sun, 1992-10-13 0h TD, apparent
  λ = 199°54′21.818″) — quoted from the book as recalled by the implementer;
  re-check against the printed book before relying on them.
* 2024 March equinox 2024-03-20 03:06 UTC; 2023 December solstice 2023-12-22 03:27 UTC
  (published almanac values, minute precision).
* Mean lunar node: Meeus Ω = 125.04452° − 1934.136261°·T (Ch. 47).
* Ascendant: spherical-astronomy formula with Meeus GMST (eq. 12.4) and mean obliquity.
* Sunrise: NOAA "General Solar Position" approximation (≈1–2 min accuracy).
"""
import math
from datetime import date, datetime, timedelta, timezone

import pytest

from core.astronomy import AstroSettings, AstronomyError, EphemerisUnavailable, SwissEphemerisProvider

P = SwissEphemerisProvider()
S = AstroSettings()
YGN = (16.8409, 96.1735)


def angdiff(a, b):
    return abs((a - b + 180) % 360 - 180)


def snap(dt, lat=YGN[0], lon=YGN[1], settings=S):
    return P.compute(dt, lat, lon, settings)


def tt_to_utc(y, m, d, delta_t_s):
    return datetime(y, m, d, tzinfo=timezone.utc) - timedelta(seconds=delta_t_s)


def test_moon_meeus_47a():
    s = snap(tt_to_utc(1992, 4, 12, 59.0))  # ΔT(1992) ≈ 59 s
    assert angdiff(s.bodies["moon"].tropical_deg, 133.162655 + 0.004610) < 0.003  # apparent = geometric + Δψ


def test_sun_meeus_25b():
    s = snap(tt_to_utc(1992, 10, 13, 59.0))
    assert angdiff(s.bodies["sun"].tropical_deg, 199 + 54 / 60 + 21.818 / 3600) < 0.003


@pytest.mark.parametrize("when,expected", [
    (datetime(2024, 3, 20, 3, 6, tzinfo=timezone.utc), 0.0),
    (datetime(2023, 12, 22, 3, 27, tzinfo=timezone.utc), 270.0)])
def test_sun_equinox_solstice(when, expected):
    assert angdiff(snap(when).bodies["sun"].tropical_deg, expected) < 0.01


def test_mean_node_meeus_formula():
    for y in (1950, 2000, 2030):
        dt = datetime(y, 1, 1, 12, tzinfo=timezone.utc)
        s = snap(dt)
        T = (s.jd_tt - 2451545.0) / 36525
        omega = (125.04452 - 1934.136261 * T + 0.0020708 * T * T) % 360
        assert angdiff(s.bodies["lunar_node"].tropical_deg, omega) < 0.01


def test_lahiri_ayanamsa_j2000_range():
    s = snap(datetime(2000, 1, 1, 12, tzinfo=timezone.utc))
    assert 23.84 < s.ayanamsa_deg < 23.87 and s.ayanamsa_name == "Lahiri"


def _asc_independent(jd_ut, lat, lon):
    T = (jd_ut - 2451545.0) / 36525
    gmst = (280.46061837 + 360.98564736629 * (jd_ut - 2451545.0) + 0.000387933 * T * T - T ** 3 / 38710000) % 360
    th = math.radians((gmst + lon) % 360)
    eps = math.radians(23.439291 - 0.0130042 * T)
    phi = math.radians(lat)
    return math.degrees(math.atan2(math.cos(th), -(math.sin(th) * math.cos(eps) + math.tan(phi) * math.sin(eps)))) % 360


@pytest.mark.parametrize("dt,lat,lon", [
    (datetime(1990, 4, 15, 3, 0, tzinfo=timezone.utc), *YGN),
    (datetime(2001, 9, 9, 18, 45, tzinfo=timezone.utc), 21.9588, 96.0891),
    (datetime(2025, 1, 31, 23, 10, tzinfo=timezone.utc), 25.3833, 97.3964),
    (datetime(1975, 7, 4, 9, 0, tzinfo=timezone.utc), -33.87, 151.21)])
def test_ascendant_independent_formula(dt, lat, lon):
    s = snap(dt, lat, lon)
    assert angdiff(s.ascendant_tropical_deg, _asc_independent(s.jd_ut, lat, lon)) < 0.05


def _noaa_sunrise_utc(d: date, lat, lon):
    doy = d.timetuple().tm_yday
    minutes = 360.0
    for _ in range(4):
        g = 2 * math.pi / 365 * (doy - 1 + (minutes / 60 - 12) / 24)
        eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
        dec = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
               - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
        ha = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(math.radians(lat)) * math.cos(dec)) - math.tan(math.radians(lat)) * math.tan(dec)))
        minutes = 720 - 4 * (lon + ha) - eqt
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc) + timedelta(minutes=minutes)


@pytest.mark.parametrize("d,lat,lon", [(date(1990, 4, 15), *YGN), (date(2024, 12, 21), 21.9588, 96.0891),
                                       (date(2024, 6, 21), 25.3833, 97.3964), (date(2010, 9, 23), 16.4905, 97.6283)])
def test_sunrise_vs_noaa(d, lat, lon):
    ref = _noaa_sunrise_utc(d, lat, lon)
    s = snap(ref + timedelta(hours=3), lat, lon)  # a moment after that sunrise
    got = P.jd_to_utc(s.sunrise_jd_ut)
    assert abs((got - ref).total_seconds()) < 120
    nxt = P.jd_to_utc(s.next_sunrise_jd_ut)
    assert timedelta(hours=23, minutes=50) < nxt - got < timedelta(hours=24, minutes=10)


def test_sunrise_brackets_birth_moment():
    for h in (0, 5, 6, 12, 23):
        dt = datetime(2020, 2, 2, h, 0, tzinfo=timezone(timedelta(hours=6, minutes=30)))
        s = snap(dt)
        assert s.sunrise_jd_ut <= s.jd_ut < s.next_sunrise_jd_ut


def test_ranges_and_speeds():
    for y in range(1900, 2101, 25):
        s = snap(datetime(y, 6, 15, 6, tzinfo=timezone.utc))
        for b in s.bodies.values():
            assert 0 <= b.tropical_deg < 360
        assert 0.94 < s.bodies["sun"].speed_deg_per_day < 1.03
        assert 11.7 < s.bodies["moon"].speed_deg_per_day < 15.5
        assert 0 <= s.ascendant_tropical_deg < 360


def test_reported_ephemeris_mode_is_actual():
    s = snap(datetime(2000, 1, 1, tzinfo=timezone.utc))
    assert s.ephemeris_mode_requested == s.ephemeris_mode_used == "moshier"


def test_swiss_files_without_data_is_rejected_not_substituted(tmp_path, monkeypatch):
    monkeypatch.delenv("SE_EPHE_PATH", raising=False)
    with pytest.raises(EphemerisUnavailable):
        snap(datetime(2000, 1, 1, tzinfo=timezone.utc), settings=AstroSettings(ephemeris_mode="swiss_files"))
    empty = tmp_path / "ephe"; empty.mkdir()  # directory exists but has no .se1 files -> library would fall back to Moshier
    with pytest.raises(EphemerisUnavailable):
        snap(datetime(2000, 1, 1, tzinfo=timezone.utc), settings=AstroSettings(ephemeris_mode="swiss_files", ephe_path=str(empty)))


def test_settings_change_results():
    dt = datetime(2000, 1, 1, tzinfo=timezone.utc)
    mean, true = snap(dt), snap(dt, settings=AstroSettings(node="true"))
    assert 0.001 < angdiff(mean.bodies["lunar_node"].tropical_deg, true.bodies["lunar_node"].tropical_deg) < 2.0
    a1940 = snap(dt, settings=AstroSettings(ayanamsa="LAHIRI_1940"))
    assert a1940.ayanamsa_name != mean.ayanamsa_name or a1940.ayanamsa_deg != mean.ayanamsa_deg


def test_invalid_settings_rejected():
    dt = datetime(2000, 1, 1, tzinfo=timezone.utc)
    for bad in (AstroSettings(ayanamsa="FAGAN"), AstroSettings(node="osculating"), AstroSettings(ephemeris_mode="jpl"), AstroSettings(sunrise="dawn")):
        with pytest.raises(AstronomyError):
            snap(dt, settings=bad)
    with pytest.raises(AstronomyError):
        P.compute(datetime(2000, 1, 1), 0, 0, S)  # naive datetime
