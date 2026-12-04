# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""Replaceable astronomical provider interface + Swiss Ephemeris implementation.

Providers return *tropical* ecliptic longitudes (true equinox of date, apparent
geocentric positions), the ayanamsa for the selected sidereal mode, the
ascendant and the bracketing sunrises. Conversion to sidereal longitude is done
afterwards by the rule pack (AYAN-001), not here.

The provider never substitutes an ephemeris silently: if the requested mode is
not what the library actually used, it raises ``EphemerisUnavailable``.
"""
from __future__ import annotations

import os
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


class AstronomyError(ValueError):
    """Calculation not possible for the given input."""


class EphemerisUnavailable(AstronomyError):
    """Requested ephemeris mode is not available; no substitution performed."""


@dataclass(frozen=True)
class AstroSettings:
    ayanamsa: str = "LAHIRI"
    node: str = "mean"  # "mean" | "true"
    ephemeris_mode: str = "moshier"  # "moshier" | "swiss_files"
    sunrise: str = "upper_limb_refraction"
    ephe_path: str | None = None


@dataclass
class BodyPosition:
    key: str
    tropical_deg: float
    speed_deg_per_day: float
    sidereal_check_deg: float  # provider's own sidereal value, for cross-checking only


@dataclass
class AstroSnapshot:
    provider: str
    provider_version: str
    ephemeris_mode_requested: str
    ephemeris_mode_used: str
    jd_ut: float
    jd_tt: float
    ayanamsa_name: str
    ayanamsa_deg: float
    node: str
    sunrise_convention: str
    bodies: dict[str, BodyPosition]
    ascendant_tropical_deg: float
    ascendant_sidereal_check_deg: float
    sunrise_jd_ut: float
    next_sunrise_jd_ut: float
    notes: list[str] = field(default_factory=list)


class AstronomyProvider(ABC):
    provider_id: str

    @abstractmethod
    def compute(self, utc: datetime, lat: float, lon: float, settings: AstroSettings, alt_m: float = 0.0) -> AstroSnapshot:
        ...

    @staticmethod
    @abstractmethod
    def jd_to_utc(jd_ut: float) -> datetime:
        ...


class SwissEphemerisProvider(AstronomyProvider):
    provider_id = "swisseph"
    BODY_KEYS = ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "lunar_node")
    AYANAMSA_MODES = ("LAHIRI", "LAHIRI_1940", "LAHIRI_VP285", "LAHIRI_ICRC")
    SUNRISE_MODES = ("upper_limb_refraction", "disc_center_no_refraction", "hindu_rising")
    _lock = threading.Lock()  # swisseph keeps global state (sidereal mode, ephe path)

    def __init__(self) -> None:
        import swisseph as swe

        self.swe = swe

    def _flags(self, settings: AstroSettings) -> int:
        swe = self.swe
        if settings.ephemeris_mode == "moshier":
            return swe.FLG_MOSEPH
        if settings.ephemeris_mode == "swiss_files":
            return swe.FLG_SWIEPH
        raise AstronomyError(f"unknown ephemeris mode {settings.ephemeris_mode!r}")

    def _used_mode(self, retflag: int) -> str:
        swe = self.swe
        if retflag & swe.FLG_SWIEPH:
            return "swiss_files"
        if retflag & swe.FLG_MOSEPH:
            return "moshier"
        if retflag & swe.FLG_JPLEPH:
            return "jpl"
        return "unknown"

    def _rsmi(self, mode: str) -> int:
        swe = self.swe
        if mode == "upper_limb_refraction":
            return swe.CALC_RISE
        if mode == "disc_center_no_refraction":
            return swe.CALC_RISE | swe.BIT_DISC_CENTER | swe.BIT_NO_REFRACTION
        if mode == "hindu_rising":
            return swe.CALC_RISE | swe.BIT_HINDU_RISING
        raise AstronomyError(f"unknown sunrise convention {mode!r}")

    def compute(self, utc: datetime, lat: float, lon: float, settings: AstroSettings, alt_m: float = 0.0) -> AstroSnapshot:
        swe = self.swe
        if settings.ayanamsa not in self.AYANAMSA_MODES:
            raise AstronomyError(f"unsupported ayanamsa {settings.ayanamsa!r}")
        if settings.node not in ("mean", "true"):
            raise AstronomyError(f"unsupported node convention {settings.node!r}")
        if utc.tzinfo is None:
            raise AstronomyError("UTC datetime must be timezone-aware")
        utc = utc.astimezone(timezone.utc)
        flags = self._flags(settings)
        body_ids = {
            "sun": swe.SUN, "moon": swe.MOON, "mars": swe.MARS, "mercury": swe.MERCURY,
            "jupiter": swe.JUPITER, "venus": swe.VENUS, "saturn": swe.SATURN,
            "lunar_node": swe.MEAN_NODE if settings.node == "mean" else swe.TRUE_NODE,
        }
        with self._lock:
            ephe_path = settings.ephe_path or os.environ.get("SE_EPHE_PATH")
            if settings.ephemeris_mode == "swiss_files" and not (ephe_path and Path(ephe_path).is_dir()):
                raise EphemerisUnavailable("Swiss Ephemeris data files not configured (SE_EPHE_PATH); Moshier was NOT substituted")
            swe.set_ephe_path(ephe_path if ephe_path else None)
            swe.set_sid_mode(getattr(swe, f"SIDM_{settings.ayanamsa}"))
            jd_tt, jd_ut = swe.utc_to_jd(utc.year, utc.month, utc.day, utc.hour, utc.minute,
                                         utc.second + utc.microsecond / 1e6, swe.GREG_CAL)
            used = set()
            bodies: dict[str, BodyPosition] = {}
            for key, ipl in body_ids.items():
                xx, ret = swe.calc_ut(jd_ut, ipl, flags | swe.FLG_SPEED)
                xs, ret_s = swe.calc_ut(jd_ut, ipl, flags | swe.FLG_SPEED | swe.FLG_SIDEREAL)
                used.update({self._used_mode(ret), self._used_mode(ret_s)})
                bodies[key] = BodyPosition(key, xx[0] % 360.0, xx[3], xs[0] % 360.0)
            ret_a, ayan = swe.get_ayanamsa_ex_ut(jd_ut, flags)
            used.add(self._used_mode(ret_a))
            if used != {settings.ephemeris_mode}:
                raise EphemerisUnavailable(
                    f"requested {settings.ephemeris_mode} but library used {sorted(used)}; result rejected (no silent substitution)")
            _, ascmc = swe.houses_ex(jd_ut, lat, lon, b"W", 0)
            _, ascmc_s = swe.houses_ex(jd_ut, lat, lon, b"W", swe.FLG_SIDEREAL)
            sr, nsr = self._bracketing_sunrises(jd_ut, lat, lon, alt_m, settings, flags)
            ayan_name = swe.get_ayanamsa_name(getattr(swe, f"SIDM_{settings.ayanamsa}"))
        return AstroSnapshot(
            provider=self.provider_id, provider_version=f"pyswisseph {swe.version}",
            ephemeris_mode_requested=settings.ephemeris_mode, ephemeris_mode_used=used.pop(),
            jd_ut=jd_ut, jd_tt=jd_tt, ayanamsa_name=ayan_name, ayanamsa_deg=ayan, node=settings.node,
            sunrise_convention=settings.sunrise, bodies=bodies,
            ascendant_tropical_deg=ascmc[0] % 360.0, ascendant_sidereal_check_deg=ascmc_s[0] % 360.0,
            sunrise_jd_ut=sr, next_sunrise_jd_ut=nsr,
        )

    def _next_sunrise(self, jd: float, lat: float, lon: float, alt_m: float, settings: AstroSettings, flags: int) -> float:
        res, tret = self.swe.rise_trans(jd, self.swe.SUN, self._rsmi(settings.sunrise), (lon, lat, alt_m), 1013.25, 15.0, flags)
        if res != 0:
            raise AstronomyError("no sunrise found (circumpolar Sun at this latitude/date)")
        return tret[0]

    def _bracketing_sunrises(self, jd: float, lat: float, lon: float, alt_m: float, settings: AstroSettings, flags: int) -> tuple[float, float]:
        """Return (last sunrise <= jd, first sunrise > jd)."""
        s1 = self._next_sunrise(jd - 1.5, lat, lon, alt_m, settings, flags)
        if s1 > jd:
            raise AstronomyError("could not bracket sunrise")
        s2 = self._next_sunrise(s1 + 0.01, lat, lon, alt_m, settings, flags)
        while s2 <= jd:
            s1, s2 = s2, self._next_sunrise(s2 + 0.01, lat, lon, alt_m, settings, flags)
        return s1, s2

    @staticmethod
    def jd_to_utc(jd_ut: float) -> datetime:
        import swisseph as swe

        y, m, d, h, mi, s = swe.jdut1_to_utc(jd_ut, swe.GREG_CAL)
        sec = int(s)
        micro = int(round((s - sec) * 1e6))
        if micro >= 1_000_000:
            sec, micro = sec + 1, micro - 1_000_000
        if sec >= 60:  # leap-second edge: clamp
            sec, micro = 59, 999_999
        return datetime(y, m, d, h, mi, sec, micro, tzinfo=timezone.utc)


PROVIDERS: dict[str, type[AstronomyProvider]] = {"swisseph": SwissEphemerisProvider}


def get_provider(provider_id: str) -> AstronomyProvider:
    if provider_id not in PROVIDERS:
        raise AstronomyError(f"unknown astronomical provider {provider_id!r}")
    return PROVIDERS[provider_id]()
