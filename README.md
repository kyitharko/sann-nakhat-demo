# ဆန်းနက္ခတ် — Sann Nakhat (demo pilot)

ဗေဒင်တွက်ချက်မှု အထောက်အကူပြုစနစ် — a calculation aid for practising Myanmar astrologers.
It produces charts and tables only. **It does not generate predictions or interpretations.**

> **v0.1.0-demo — research demo, not validated by practising astrologers.**
> Calculation profile available: **Vedic (Rao 2000, Chapter 1)**. Traditional Burmese: not implemented. Sann: awaiting reference material.
> Source code: <https://github.com/kyitharko/sann-nakhat-demo> · Licence: AGPL-3.0-only.

## Run locally

Tested with **Python 3.12.16** on Linux.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt     # pyswisseph builds from source: needs a C compiler
.venv/bin/streamlit run app.py --server.address localhost --server.port 8501
# open http://localhost:8501
.venv/bin/python -m pytest                        # 115 tests
```

Entry point: `app.py`. No database, secrets or network services are required at runtime.

## What it calculates

From birth date, local time, place (Myanmar city presets or manual coordinates) and IANA time zone
(default `Asia/Yangon`, historical offsets handled by `tzdata`):

* Sidereal (Lahiri) positions of Sun, Moon, Mars, Mercury, Jupiter, Venus, Saturn, Rahu, Ketu (= Rahu + 180°) and the Lagna — Swiss Ephemeris, Moshier mode.
* Rasi, offset in rasi, Nakshatra, Pada, Nakshatra lord, whole-sign Bhava, Tithi, Paksha, Yoga, Karana, weekday from sunrise, Hora and Hora lord — **all 16 rules from the JSON rule pack**.
* D-1 South Indian SVG chart, tables, calculation trace with source citations, resource fingerprints, and a printable HTML report.

## Resource-driven design

| Path | Contents |
|---|---|
| `resources/rules/` | Rule packs (formulas as expression trees + lookup tables). Baseline pack is byte-identical to the verified v0.2 draft. |
| `resources/schemas/` | Rule-pack schemas v0.2.0 (baseline) and v0.3.0 (tables optional); `registry.json` maps `schema_version` → schema. |
| `resources/profiles/` | Calculation profiles: which pack, terminology, layout, astronomy settings, rule bindings, limitations. |
| `resources/terminology/` | Terminology dictionary (baseline v0.2) and Myanmar UI wording. |
| `resources/locations/`, `chart_layouts/`, `examples/`, `sources/` | City presets, SVG layout geometry, fictional example, source registry. |
| `core/engine.py` | Deterministic integer evaluator (port of reference `engine_v0.2.py`; no `eval`). |
| `core/astronomy.py` | Replaceable provider interface; Swiss Ephemeris implementation. Refuses silent ephemeris substitution. |
| `core/calculator.py` | Wires provider output into the rules named by the profile. |
| `core/rendering.py` | Tables, SVG chart, printable report. |
| `reference/` | Read-only verified copies of the Drive research files + `SHA256SUMS`. |

To use a different compatible rule pack, add the JSON file to `resources/rules/` and point the profile's
`rule_pack` at it — no Python change. To use a whole alternative resource tree, set `SANN_RESOURCES_DIR`.
Fingerprints: new resources use SHA-256 of raw bytes; the legacy v0.2 canonical-JSON digest is also shown.

## Documentation

* [docs/IMPLEMENTATION_REPORT.md](docs/IMPLEMENTATION_REPORT.md) — what was built, decisions, test results, limitations.
* [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — Streamlit Community Cloud steps.
* [docs/LICENSING.md](docs/LICENSING.md) — licence decision and redistribution review.

## Licence

Copyright (C) 2026 Sann Nakhat Web App contributors. Licensed under the **GNU Affero General Public License v3.0 only**
(see [LICENSE](LICENSE)). If you run a modified version for users over a network, you must offer them its source code.

Planetary positions are computed with the **Swiss Ephemeris** (© Astrodienst AG, Zürich) via **pyswisseph**, used under the AGPL v3.
See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [docs/LICENSING.md](docs/LICENSING.md). The licence does not grant rights in the
third-party books cited by the calculation resources; those books are not included.
