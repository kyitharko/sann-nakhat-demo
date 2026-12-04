# Licensing — v0.1.0-demo

Engineering summary, not legal advice.

## Decision (owner, 2026-12-04)

The demo is released under **AGPL-3.0-only** with public source code (`LICENSE`, SPDX headers in source files).
The running app links to the source repository in its footer and in the downloadable report, as required by
AGPL §13 for network use. Third-party notices: `THIRD_PARTY_NOTICES.md`.

A future commercial edition may be closed-source. The astronomical provider is isolated behind
`core/astronomy.py::AstronomyProvider`, so that edition can use a Swiss Ephemeris Professional License or a
different provider without touching the rule engine or resources. (No commercial work has been started.)
Because this release is AGPL, code contributed by third parties to this repository would need a licence
grant before reuse in a closed edition.

## Redistribution review of published files

| Item | Assessment |
|---|---|
| Rule pack, schemas, test fixtures | Methods/formulas, traditional sequences, numeric worked-example values, short term names and page citations. No copied prose, tables-as-printed or figures. Published. |
| Terminology | Standard Sanskrit term transliterations (as spelled in SRC-002) + proposed Burmese labels. Published. |
| Source books (PDF) and full extracted texts | **Excluded** (copyright of their authors/publishers). |
| Research documents (registry, architecture notes) | Excluded as unnecessary for the demo. |
| `resources.json` | Source IDs, titles, page counts and SHA-256 hashes of the source PDFs. The private Google Drive file IDs are **redacted** (`REDACTED-PRIVATE-DRIVE-ID`) in both public copies; the original is kept privately. |

No formal legal review has been performed; the SRC-002 author's permission for derived calculation data
has not been requested.
