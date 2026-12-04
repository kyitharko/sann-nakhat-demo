# Implementation report — one-day demo pilot (2026-12-04), release v0.1.0-demo

## Implemented
* Myanmar-language Streamlit UI: title/subtitle as specified, 7 tabs (ဇာတာခွင်, ဂြိုဟ်တည်နေရာ, နက္ခတ်, ဘာဝ, ပြက္ခဒိန်ဆိုင်ရာတွက်ချက်မှု, ဆန်းကျမ်း, တွက်ချက်မှုအချက်အလက်); mobile layout verified at 390 px.
* Inputs: date, time (HH:MM[:SS]), 11 Myanmar city presets, manual coordinates, any IANA time zone (default Asia/Yangon), profile, advanced settings (ayanamsa, node, ephemeris mode, sunrise convention). Fictional example pre-calculated on load.
* Replaceable astronomical provider (`AstronomyProvider`) with Swiss Ephemeris implementation: 7 planets, mean/true Rahu, Ketu = Rahu + 180°, ascendant, bracketing sunrises. The provider reports the ephemeris actually used and rejects any silent fallback.
* All 16 rules of `vedic_rao_2000` v0.2.0 executed by the declarative engine. AYAN-001 performs tropical→sidereal; results carry a trace with rule version and source page.
* Profiles: Vedic (available, research draft), Traditional Burmese (not implemented), Sann (awaiting reference material). Unavailable profiles return no calculation; Vedic is never substituted.
* SVG D-1 chart driven by `chart_layouts/south_indian.json`; tables; printable HTML report download.
* Rule-pack schema v0.3.0 (tables optional); baseline v0.2.0 still validated by its original schema.

## Deferred
* Vimsottari Dasa and D-9 Navamsa — not in the verified rule pack; would require extraction and checking of SRC-002 Chapters 6/16. Dasa tab omitted.
* North Indian / traditional Myanmar chart layouts; Traditional Burmese and Sann calculations; Swiss Ephemeris data-file mode (supported but not shipped).

## Implementation decisions (not from sources — flagged for astrologer review)
| Decision | Choice | Where configurable |
|---|---|---|
| Lunar node | mean | profile `astronomy.defaults.node`, UI |
| Sunrise | upper limb + standard refraction (Swiss default) | profile, UI |
| Ayanamsa | Swiss `SIDM_LAHIRI`, true value (with nutation) | profile, UI (4 Lahiri variants) |
| Degrees → arcseconds | round to nearest arcsecond, applied to tropical longitude and ayanamsa separately; result within ±1″ of Swiss sidereal output (tested ≤1.5″) | profile `degrees_to_arcseconds` |
| Vedic day | weekday/Hora from the last local sunrise before birth | — |
| Panchanga moment | Tithi/Yoga/Karana at birth moment | — |
| Houses | whole-sign from Lagna rasi (SRC-002 §1.3.3) | rule pack |
| Supported range | 1900–2100, latitude ±66° (sunrise must exist) | profile `supported_range` |
| Boundary warning | shown when a longitude is within 2″ of a pada/nakshatra/rasi boundary | profile |
| Labels | proposed Myanmar label + original term; original term only where Myanmar is null | — |

No rule in the baseline pack was changed.

## Tests (115 passed at release; Python 3.12.16)
| File | Tests | Covers |
|---|---|---|
| test_baseline_reference.py | 7 | reference SHA-256s; **original engine_v0.2.py run unchanged: 946/946**, output identical to recorded report; original prototype 36/36; runtime copies byte-identical; legacy fingerprints |
| test_engine_port.py | 6 | ported engine re-runs the 946 checks; 7 duplicate fixtures kept; v0.3 schema; fail-closed cases |
| test_astronomy.py | 20 | Meeus Ex. 47.a Moon / 25.b Sun, 2024 equinox, 2023 solstice, mean node formula, Lahiri range, ascendant vs independent formula (4 places), sunrise vs NOAA algorithm (±2 min), ranges/speeds, no silent ephemeris substitution |
| test_calculator.py | 46 | local→UTC incl. Yangon +09:00 (1942–45) and DST gap/ambiguity; 15 invalid inputs; Rasi/Nakshatra/Pada/Lord/Bhava/Tithi/Yoga/Karana/Hora re-derived independently; Rahu–Ketu exact opposition; new-moon tithi flip 2024-04-08; unavailable profiles |
| test_rendering_and_resources.py | 9 | SVG placement vs calculated rasi; layout resource controls cells; report; resource edits change results with Python unchanged; v0.3 pack via profile; incompatible/out-of-range packs fail closed; CWD independence |
| test_edge_cases.py | 20 | birth before sunrise; Hora across local midnight; 360° rounding (forced boundary longitudes); selected ayanamsa used consistently in table, chart and report; all ayanamsas shift every body equally; planetary table vs SVG chart text |
| test_app_e2e.py | 7 | Streamlit AppTest: example renders, recalculation, invalid input message, Sann profile shows "unavailable", node setting changes Rahu, source link/version/research label, report source link |

**Software tests vs validation:** astronomical checks compare against published reference values and independent formulas with stated tolerances; they are not an independent astronomical audit. Meeus values were entered from the implementer's knowledge of the book and should be re-checked against the printed text. **No astrological validation has been performed** — all outputs need review by a practising astrologer.

## Known limitations
* Rule pack is a Vedic research draft from one source chapter; not a Myanmar method.
* 101 terminology entries lack Myanmar labels; existing Myanmar labels and UI wording need native/expert review.
* City coordinates approximate (±0.01°). Moshier ephemeris (sub-arcsecond to arcsecond level) — not the Swiss data files.
* pyswisseph has no prebuilt wheels: deployment needs a C compiler (`packages.txt`).
* Released under AGPL-3.0-only; see LICENSING.md and THIRD_PARTY_NOTICES.md.
