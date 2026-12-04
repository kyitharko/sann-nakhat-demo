# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""Birth data -> astronomical snapshot -> resource-driven rule evaluation.

This module only *wires* values into rules named by the profile's
``rule_bindings``; all astrological formulas and lookup tables live in the rule
pack JSON. The only arithmetic done here is unit conversion (degrees to integer
arcseconds, Julian days to seconds) and Ketu = Rahu + 180° (profile-declared).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from .astronomy import AstroSettings, AstronomyError, get_provider
from .resources import ResourceSet

CIRCLE = 1_296_000
TIME_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})(?::(\d{2}))?\s*$")


class InputError(ValueError):
    """User input is invalid; message list in ``.errors``."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass
class BirthInput:
    date: date
    time_text: str
    lat: float
    lon: float
    tz: str
    place: str = ""
    profile_id: str = "vedic_rao_2000"
    settings: dict = field(default_factory=dict)


def parse_time(text: str) -> time:
    m = TIME_RE.match(text or "")
    if not m:
        raise InputError(["time format must be HH:MM or HH:MM:SS"])
    h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    if not (0 <= h <= 23 and 0 <= mi <= 59 and 0 <= s <= 59):
        raise InputError(["time out of range (00:00:00–23:59:59)"])
    return time(h, mi, s)


def local_to_utc(d: date, t: time, tz_name: str) -> tuple[datetime, datetime]:
    """Convert civil local time to UTC. Rejects non-existent or ambiguous local times."""
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise InputError([f"unknown time zone {tz_name!r}"])
    local0 = datetime.combine(d, t, tzinfo=tz)
    local1 = local0.replace(fold=1)
    if local0.utcoffset() != local1.utcoffset():
        raise InputError(["ambiguous local time (clock change); please verify the time"])
    utc = local0.astimezone(timezone.utc)
    if utc.astimezone(tz).replace(tzinfo=None) != local0.replace(tzinfo=None):
        raise InputError(["non-existent local time (clock change gap)"])
    return local0, utc


def validate(b: BirthInput, profile: dict) -> tuple[datetime, datetime]:
    errors: list[str] = []
    rng = profile["supported_range"]
    if not (date.fromisoformat(rng["date_min"]) <= b.date <= date.fromisoformat(rng["date_max"])):
        errors.append(f"date outside supported range {rng['date_min']} – {rng['date_max']}")
    for name, v, lo, hi in (("latitude", b.lat, rng["latitude_min"], rng["latitude_max"]),
                            ("longitude", b.lon, rng["longitude_min"], rng["longitude_max"])):
        if v is None or not isinstance(v, (int, float)) or math.isnan(v) or not lo <= v <= hi:
            errors.append(f"{name} must be between {lo} and {hi}")
    if b.tz not in available_timezones():
        errors.append(f"unknown time zone {b.tz!r}")
    t = None
    try:
        t = parse_time(b.time_text)
    except InputError as e:
        errors += e.errors
    if errors:
        raise InputError(errors)
    return local_to_utc(b.date, t, b.tz)


def to_arcsec(deg: float, mode: str) -> int:
    v = deg * 3600.0
    n = math.floor(v) if mode == "floor" else int(round(v))
    return n % CIRCLE


def dms(arcsec: int) -> str:
    d, r = divmod(arcsec, 3600)
    m, s = divmod(r, 60)
    return f"{d}°{m:02d}′{s:02d}″"


def calculate(b: BirthInput, resources: ResourceSet | None = None, provider=None) -> dict:
    rs = resources or ResourceSet(b.profile_id)
    prof = rs.profile.data
    if not rs.enabled:
        return {"status": prof["status"], "profile": prof, "calculated": False}
    local, utc = validate(b, prof)
    astro_cfg = prof["astronomy"]
    opts = {**astro_cfg["defaults"], **{k: v for k, v in b.settings.items() if v is not None}}
    for k, v in opts.items():
        if k in astro_cfg["options"] and v not in astro_cfg["options"][k]:
            raise InputError([f"setting {k}={v!r} not offered by profile"])
    settings = AstroSettings(**{k: opts[k] for k in ("ayanamsa", "node", "ephemeris_mode", "sunrise")})
    prov = provider or get_provider(astro_cfg["provider"])
    snap = prov.compute(utc, b.lat, b.lon, settings)

    eng = rs.fresh_engine()
    rb = prof["rule_bindings"]
    conv = astro_cfg.get("degrees_to_arcseconds", "round_nearest")
    ayan = to_arcsec(snap.ayanamsa_deg, conv)
    warn_arcsec = prof.get("boundary_warning_arcseconds", 0)
    warnings: list[str] = []

    def sidereal(trop_deg: float) -> int:
        return eng.apply(rb["sidereal_longitude"], {"tropical_longitude": to_arcsec(trop_deg, conv), "ayanamsa": ayan})

    sid: dict[int | str, int] = {}
    meta: dict[int | str, dict] = {}
    for spec in astro_cfg["bodies"]:
        gid = spec["graha_id"]
        if "body" in spec:
            pos = snap.bodies[spec["body"]]
            sid[gid] = sidereal(pos.tropical_deg)
            meta[gid] = {"tropical_deg": pos.tropical_deg, "speed": pos.speed_deg_per_day, "check_deg": pos.sidereal_check_deg}
        else:
            src = spec["opposite_of"]
            sid[gid] = (sid[src] + CIRCLE // 2) % CIRCLE
            m = meta[src]
            meta[gid] = {"tropical_deg": (m["tropical_deg"] + 180) % 360, "speed": m["speed"], "check_deg": (m["check_deg"] + 180) % 360,
                         "derived": f"opposite of graha {src}"}
    if astro_cfg.get("ascendant"):
        sid["asc"] = sidereal(snap.ascendant_tropical_deg)
        meta["asc"] = {"tropical_deg": snap.ascendant_tropical_deg, "speed": None, "check_deg": snap.ascendant_sidereal_check_deg}

    asc_rasi = eng.apply(rb["rasi"], {"longitude": sid["asc"]})
    bodies = []
    for key, lon in sid.items():
        rasi = eng.apply(rb["rasi"], {"longitude": lon})
        offset = eng.apply(rb["rasi_offset"], {"longitude": lon})
        nak = eng.apply(rb["nakshatra"], {"longitude": lon})
        pada = eng.apply(rb["pada"], {"longitude": lon})
        lord = eng.apply(rb["nakshatra_lord"], {"nakshatra": nak})
        house = eng.apply(rb["house_of_rasi"], {"planet_rasi": rasi, "reference_rasi": asc_rasi})
        name = rs.label("terms", 6) if key == "asc" else rs.label("graha", key)
        check_diff = ((lon / 3600.0 - meta[key]["check_deg"] + 180) % 360) - 180
        r = lon % 12000
        near = warn_arcsec and min(r, 12000 - r) <= warn_arcsec
        if near:
            warnings.append(f"{name['src']}: within {warn_arcsec}″ of a pada/nakshatra/rasi boundary")
        bodies.append({
            "key": key, "graha_id": None if key == "asc" else key, "name": name,
            "sidereal_arcsec": lon, "sidereal_dms": dms(lon), "tropical_deg": meta[key]["tropical_deg"],
            "speed_deg_per_day": meta[key]["speed"], "retrograde": (meta[key]["speed"] or 0) < 0,
            "rasi": rasi, "rasi_label": rs.label("rasi", rasi), "rasi_offset_arcsec": offset, "rasi_offset_dms": dms(offset),
            "nakshatra": nak, "nakshatra_label": rs.label("nakshatra", nak), "pada": pada,
            "nakshatra_lord": lord, "nakshatra_lord_label": rs.label("graha", lord),
            "house": house, "provider_sidereal_diff_arcsec": round(check_diff * 3600, 2), "near_boundary": bool(near),
            "derived": meta[key].get("derived"),
        })

    houses = []
    for h in range(1, 13):
        hr = eng.apply(rb["rasi_of_house"], {"house": h, "reference_rasi": asc_rasi})
        houses.append({"house": h, "rasi": hr, "rasi_label": rs.label("rasi", hr),
                       "occupants": [x["key"] for x in bodies if x["key"] != "asc" and x["rasi"] == hr]})

    moon, sun = sid[2], sid[1]
    tithi = eng.apply(rb["tithi"], {"moon": moon, "sun": sun})
    paksha = eng.apply(rb["paksha"], {"tithi": tithi})
    ptithi = eng.apply(rb["paksha_tithi"], {"tithi": tithi})
    yoga = eng.apply(rb["yoga"], {"moon": moon, "sun": sun})
    kslot = eng.apply(rb["karana_slot"], {"moon": moon, "sun": sun})
    karana = eng.apply(rb["karana"], {"slot": kslot})

    tz = ZoneInfo(b.tz)
    sr_utc = prov.jd_to_utc(snap.sunrise_jd_ut)
    nsr_utc = prov.jd_to_utc(snap.next_sunrise_jd_ut)
    elapsed = int(math.floor((snap.jd_ut - snap.sunrise_jd_ut) * 86400))
    duration = int(round((snap.next_sunrise_jd_ut - snap.sunrise_jd_ut) * 86400))
    sr_local = sr_utc.astimezone(tz)
    weekday = sr_local.isoweekday() % 7 + 1  # Sunday=1 … Saturday=7
    hora = eng.apply(rb["hora"], {"elapsed": elapsed, "day_duration": duration})
    hora_lord = eng.apply(rb["hora_lord"], {"weekday": weekday, "hora": hora})

    panchanga = {
        "tithi": tithi, "tithi_label": rs.label("tithi", tithi), "paksha": paksha, "paksha_label": rs.label("paksha", paksha),
        "paksha_tithi": ptithi, "yoga": yoga, "yoga_label": rs.label("yoga", yoga),
        "karana_slot": kslot, "karana": karana, "karana_label": rs.label("karana", karana),
        "weekday": weekday, "weekday_label": rs.label("weekday", weekday),
        "hora": hora, "hora_lord": hora_lord, "hora_lord_label": rs.label("graha", hora_lord),
        "sunrise_local": sr_local.isoformat(timespec="seconds"), "next_sunrise_local": nsr_utc.astimezone(tz).isoformat(timespec="seconds"),
        "elapsed_seconds": elapsed, "day_duration_seconds": duration,
    }
    pack = eng.pack
    return {
        "status": prof["status"], "calculated": True, "profile": prof,
        "input": {"place": b.place, "local": local.isoformat(), "utc": utc.isoformat(), "tz": b.tz,
                  "utc_offset": str(local.utcoffset()), "lat": b.lat, "lon": b.lon},
        "astro": {"provider": snap.provider_version, "ephemeris_mode_requested": snap.ephemeris_mode_requested,
                  "ephemeris_mode_used": snap.ephemeris_mode_used, "jd_ut": snap.jd_ut, "jd_tt": snap.jd_tt,
                  "ayanamsa": snap.ayanamsa_name, "ayanamsa_setting": settings.ayanamsa, "ayanamsa_deg": snap.ayanamsa_deg,
                  "ayanamsa_arcsec": ayan, "ayanamsa_dms": dms(ayan), "node": snap.node, "sunrise_convention": snap.sunrise_convention,
                  "arcsecond_conversion": conv},
        "ascendant_rasi": asc_rasi, "bodies": bodies, "houses": houses, "panchanga": panchanga,
        "trace": [vars(e) for e in eng.trace], "warnings": warnings,
        "resources": {
            "profile": {"id": prof["profile_id"], "version": prof["version"], "path": rs.profile.path, "sha256": rs.profile.sha256},
            "rule_pack": {"id": pack["pack_id"], "version": pack["version"], "status": pack["status"], "schema_version": pack["schema_version"],
                          "path": prof["rule_pack"], "sha256_raw": eng.raw_digest, "sha256_legacy_canonical": eng.digest,
                          "rules": len(eng.rules)},
            "terminology": {"version": rs.terminology.data["version"], "path": rs.terminology.path, "sha256": rs.terminology.sha256},
            "chart_layout": {"id": rs.layout.data["layout_id"], "version": rs.layout.data["version"], "path": rs.layout.path, "sha256": rs.layout.sha256},
        },
    }
