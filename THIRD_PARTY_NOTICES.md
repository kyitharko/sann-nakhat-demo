# Third-party notices — Sann Nakhat v0.1.0-demo

Sann Nakhat is licensed under the GNU Affero General Public License v3.0 only (see `LICENSE`).
Copyright (C) 2026 Sann Nakhat Web App contributors.

## Complete corresponding source

* Application: this repository at tag `v0.1.0-demo` (all Python code, JSON resources, schemas, tests and docs).
* Runtime dependencies are installed **unmodified** from PyPI at the exact versions in `requirements.txt`
  (full set in `requirements-lock.txt`). Their source distributions are available from PyPI, e.g.
  <https://pypi.org/project/pyswisseph/2.10.3.2/#files> (contains the Swiss Ephemeris C source used at build time).
* No Swiss Ephemeris data files (`*.se1`) are distributed; the app uses the built-in Moshier ephemeris.

## Components

| Component | Version | Copyright | Licence |
|---|---|---|---|
| Swiss Ephemeris (C library, inside pyswisseph) | 2.10.03 | © Astrodienst AG, Zürich (Dieter Koch, Alois Treindl) | GNU AGPL v3, or Swiss Ephemeris Professional License — used here under AGPL v3 |
| pyswisseph | 2.10.3.2 | © Stanislas Marquis and contributors | GNU AGPL v3 |
| Streamlit | 1.68.0 | © Snowflake Inc. | Apache License 2.0 |
| jsonschema | 4.26.0 | © Julian Berman | MIT |
| tzdata | 2026.6 | Python Software Foundation; IANA tz data is public domain | Apache License 2.0 |
| Other transitive packages (pandas, numpy, pyarrow, altair, …) | see `requirements-lock.txt` | respective authors | BSD / MIT / Apache-2.0 (see each package) |

Streamlit and the other packages are not vendored in this repository; their licence and NOTICE files are
distributed with each installed package.

## Source material referenced by the calculation resources

* **SRC-002** — P.V.R. Narasimha Rao, *Vedic Astrology: An Integrated Approach* (2000). The rule pack encodes
  calculation methods (integer formulas), traditional sequences (Vimsottari lords, karana and hora order) and
  standard term names, each with a section/page citation. **No text, tables-as-printed, figures or PDF from the
  book are included.** The book itself is © P.V.R. Narasimha Rao and is not redistributed here.
* **SRC-001** — Gislén & Eade (2014), *Burmese Shadow Calculations*: cited only in a profile note; not used for calculation and not redistributed.
* Burmese labels in `resources/terminology/` are proposed project wording.
* City coordinates in `resources/locations/` are approximate public geographic facts.

The AGPL licence of this repository covers the project's own code and data only; it does not grant any rights in
the third-party books cited above.
