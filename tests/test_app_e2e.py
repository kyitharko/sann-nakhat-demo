# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""End-to-end: Streamlit app from birth information to rendered results (AppTest, headless)."""
import pytest
from streamlit.testing.v1 import AppTest

from conftest import ROOT


@pytest.fixture
def app():
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()


def _svg(at):
    return next((m.value for m in at.markdown if m.value.lstrip().startswith("<svg")), None)


def test_initial_example_renders(app):
    assert not app.exception and not app.error
    assert [t.label for t in app.tabs] == ["ဇာတာခွင်", "ဂြိုဟ်တည်နေရာ", "နက္ခတ်", "ဘာဝ", "ပြက္ခဒိန်ဆိုင်ရာတွက်ချက်မှု", "ဆန်းကျမ်း", "တွက်ချက်မှုအချက်အလက်"]
    assert _svg(app) and 'data-body="asc"' in _svg(app)
    assert len(app.dataframe) >= 6
    assert app.title[0].value == "ဆန်းနက္ခတ် — Sann Nakhat"


def test_new_input_recalculates(app):
    before = _svg(app)
    app.text_input(key="birth_time").set_value("21:15:00")
    app.selectbox(key="place_id").set_value("mandalay")
    app.button[0].click().run()
    assert not app.exception and not app.error
    assert app.session_state["lat"] == pytest.approx(21.9588)
    assert app.session_state["result"]["input"]["local"].startswith("1990-04-15T21:15:00")
    assert _svg(app) != before


def test_invalid_time_shows_error(app):
    app.text_input(key="birth_time").set_value("26:99").run()
    app.button[0].click().run()
    assert app.error and "26:99" not in app.error[0].value  # Myanmar heading + explanation, no crash
    assert not app.exception


def test_sann_profile_shows_unavailable_not_vedic(app):
    app.selectbox(key="profile_id").set_value("sann").run()
    app.button[0].click().run()
    assert not app.exception
    assert app.session_state["result"]["calculated"] is False
    assert _svg(app) is None and app.warning


def test_true_node_setting_changes_rahu(app):
    rahu = next(b for b in app.session_state["result"]["bodies"] if b["key"] == 8)["sidereal_arcsec"]
    app.selectbox(key="opt_vedic_rao_2000_node").set_value("true").run()
    app.button[0].click().run()
    r = app.session_state["result"]
    assert r["astro"]["node"] == "true"
    assert next(b for b in r["bodies"] if b["key"] == 8)["sidereal_arcsec"] != rahu


def test_source_link_version_and_research_label(app):
    import json

    import core
    rel = json.loads((ROOT / "resources" / "release.json").read_text("utf-8"))
    assert rel["version"] == core.__version__ == "0.1.0-demo" and rel["license"] == "AGPL-3.0-only"
    footer = " ".join(m.value for m in app.markdown)
    assert f"]({rel['source_url']})" in footer and "AGPL-3.0-only" in footer
    assert any("not validated by practising astrologers" in i.value for i in app.info)


def test_report_contains_source_link():
    import json

    from core import rendering as R
    from core.calculator import BirthInput, calculate
    from core.resources import ResourceSet, load_ui_text
    from datetime import date
    rel = json.loads((ROOT / "resources" / "release.json").read_text("utf-8"))
    rs = ResourceSet("vedic_rao_2000"); ui = load_ui_text()
    res = calculate(BirthInput(date(1990, 4, 15), "09:30", 16.8409, 96.1735, "Asia/Yangon", "Yangon"), rs)
    html = R.report_html(res, R.chart_svg(res, rs.layout.data, ui, rs.label("terms", 6)), ui, rel)
    assert f'href="{rel["source_url"]}"' in html and "0.1.0-demo" in html
