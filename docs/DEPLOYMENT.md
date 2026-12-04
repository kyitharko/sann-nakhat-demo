# Deployment — Streamlit Community Cloud

Release `v0.1.0-demo`, licence AGPL-3.0-only (approved 2026-12-04). Repository: `https://github.com/kyitharko/sann-nakhat-demo` (public).

## Facts

| Item | Value |
|---|---|
| Entry point | `app.py` |
| Python | 3.12 (tested 3.12.16) |
| Runtime dependencies | `requirements.txt` (pinned: streamlit 1.68.0, pyswisseph 2.10.3.2, jsonschema 4.26.0, tzdata 2026.6) |
| System packages | `packages.txt` → `build-essential` (pyswisseph 2.10.3.2 is published as source only and compiles at install) |
| Secrets / env vars | none required. Optional: `SANN_RESOURCES_DIR` (alternative resource tree), `SE_EPHE_PATH` (only for the `swiss_files` ephemeris mode) |
| Config | `.streamlit/config.toml` (theme, usage stats off) |
| Must not be committed | `.venv/`, Swiss Ephemeris `*.se1` files, source PDFs, full extracted texts (see `.gitignore`) |

## Steps (after approval)

1. The public repository `sann-nakhat-demo` holds the release (branch `main`, tag `v0.1.0-demo`).
2. Sign in at <https://share.streamlit.io> with the GitHub account, authorise Streamlit, then **Create app → Deploy a public app from GitHub**: repository `kyitharko/sann-nakhat-demo`, branch `main`, main file `app.py`, App URL e.g. `sann-nakhat-demo`.
3. Under **Advanced settings** select Python **3.12**. Deploy.
4. First build compiles pyswisseph (a few minutes). If the build fails on the compiler, check that `packages.txt` was picked up.
5. If the build fails on pyswisseph, open **Manage app → logs**. Fallback: redeploy with Python 3.11 only after running the test suite on 3.11.
6. The app footer already links to the source repository (AGPL §13); if the repository URL changes, edit `resources/release.json`.

## Post-deploy smoke check

* App opens with the fictional example already calculated (Yangon, 1990-04-15 09:30).
* Info tab shows `ephemeris used: moshier`, rule pack `vedic_rao_2000 v0.2.0`, raw SHA-256 `f8550405…` and legacy digest `6dff0a1f…`.
* Expected example values: Lagna Taurus 28°36′32″, Sun Aries 1°09′54″, Moon Scorpio 25°40′52″, Tithi 20, Hora 4 (Moon).

## Local verification performed

* Fresh Python 3.12.16 virtual environment, `pip install -r requirements-dev.txt` without cache (pyswisseph compiled from source), `pytest`: 115 passed (re-run at release).
* `streamlit run app.py` from that environment: `/_stcore/health` returned `ok`; page rendered in headless Chromium (mobile width 390 px).
