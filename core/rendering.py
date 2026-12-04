# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Sann Nakhat Web App contributors
"""Presentation helpers: label formatting, result tables, SVG chart, printable HTML.

Chart geometry and styling come from the chart-layout JSON resource.
"""
from __future__ import annotations

from html import escape

FONT_STACK = "'Noto Sans Myanmar','Myanmar Text','Pyidaungsu','Padauk',sans-serif"


def fmt(label: dict) -> str:
    """Proposed Myanmar label with the original term; original term only if no Myanmar label."""
    return f"{label['my']} ({label['src']})" if label.get("my") else label["src"]


def short(label: dict, field: str = "my", fallback: str = "src") -> str:
    key = {"my": "my", "source_label": "src"}.get(field, field)
    fb = {"my": "my", "source_label": "src"}.get(fallback, fallback)
    return label.get(key) or label[fb]


def dm(arcsec: int) -> str:
    d, r = divmod(arcsec, 3600)
    return f"{d}°{r // 60:02d}′"


# ---------------------------------------------------------------- tables
def planet_rows(res: dict, ui: dict) -> list[dict]:
    c = ui["col"]
    rows = []
    for b in res["bodies"]:
        spd = b["speed_deg_per_day"]
        rows.append({
            c["graha"]: fmt(b["name"]), c["longitude"]: b["sidereal_dms"], c["rasi"]: f"{b['rasi']} · {fmt(b['rasi_label'])}",
            c["in_rasi"]: b["rasi_offset_dms"], c["speed"]: "—" if spd is None else f"{spd:+.4f}",
            c["retro"]: "R" if b["retrograde"] else "",
        })
    return rows


def nakshatra_rows(res: dict, ui: dict) -> list[dict]:
    c = ui["col"]
    return [{c["graha"]: fmt(b["name"]), c["nakshatra"]: f"{b['nakshatra']} · {fmt(b['nakshatra_label'])}",
             c["pada"]: b["pada"], c["lord"]: fmt(b["nakshatra_lord_label"])} for b in res["bodies"]]


def bhava_rows(res: dict, ui: dict) -> list[dict]:
    c = ui["col"]
    names = {b["key"]: fmt(b["name"]) for b in res["bodies"]}
    return [{c["house"]: h["house"], c["rasi"]: f"{h['rasi']} · {fmt(h['rasi_label'])}",
             c["occupants"]: "၊ ".join(names[k] for k in h["occupants"]) or "—"} for h in res["houses"]]


def panchanga_rows(res: dict, ui: dict) -> list[dict]:
    p, t, c = res["panchanga"], ui["pan"], ui["col"]
    items = [
        (t["tithi"], f"{p['tithi']} · {fmt(p['tithi_label'])}"),
        (t["paksha"], f"{p['paksha']} · {fmt(p['paksha_label'])}"),
        (t["paksha_tithi"], str(p["paksha_tithi"])),
        (t["yoga"], f"{p['yoga']} · {fmt(p['yoga_label'])}"),
        (t["karana"], f"{p['karana']} · {fmt(p['karana_label'])} (slot {p['karana_slot']}/60)"),
        (t["weekday"], fmt(p["weekday_label"])),
        (t["hora"], f"{p['hora']} / 24"),
        (t["hora_lord"], fmt(p["hora_lord_label"])),
        (t["sunrise"], p["sunrise_local"]),
        (t["next_sunrise"], p["next_sunrise_local"]),
        (t["elapsed"], str(p["elapsed_seconds"])),
        (t["duration"], str(p["day_duration_seconds"])),
    ]
    return [{c["item"]: k, c["value"]: v} for k, v in items]


def trace_rows(res: dict) -> list[dict]:
    return [{"rule": e["rule_id"], "version": e["rule_version"], "inputs": ", ".join(f"{k}={v}" for k, v in e["inputs"].items()),
             "value": e["value"], "unit": e["unit"],
             "source": f"{e['source']['source_id']} §{e['source']['section']} p.{','.join(map(str, e['source']['printed_pages']))}"}
            for e in res["trace"]]


# ---------------------------------------------------------------- SVG chart
def chart_svg(res: dict, layout: dict, ui: dict, asc_label: dict) -> str:
    n, cs, pad = layout["grid"], layout["cell_size"], layout["padding"]
    st = layout["style"]
    size = n * cs + 2 * pad
    fs = st["font_size"]
    field, fallback = layout["body_label_field"], layout["fallback_label_field"]
    by_rasi: dict[int, list[dict]] = {r: [] for r in range(1, 13)}
    for b in res["bodies"]:
        by_rasi[b["rasi"]].append(b)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="100%" style="max-width:{size}px;font-family:{FONT_STACK}" '
           f'role="img" data-layout="{escape(layout["layout_id"])}">',
           f"<title>{escape(ui['chart_title'])}</title>",
           f'<rect x="0" y="0" width="{size}" height="{size}" fill="{st["background"]}"/>']
    for rasi_s, (row, col) in layout["cells"].items():
        rasi = int(rasi_s)
        x, y = pad + col * cs, pad + row * cs
        is_asc = rasi == res["ascendant_rasi"]
        out.append(f'<g data-rasi="{rasi}" data-row="{row}" data-col="{col}">')
        out.append(f'<rect x="{x}" y="{y}" width="{cs}" height="{cs}" fill="none" stroke="{st["stroke"]}" stroke-width="{2 if is_asc else 1}"/>')
        if is_asc:
            out.append(f'<line x1="{x}" y1="{y + 18}" x2="{x + 18}" y2="{y}" stroke="{st["ascendant"]}" stroke-width="2"/>')
        rl = res_rasi_label(res, rasi)
        out.append(f'<text x="{x + cs - 5}" y="{y + 14}" font-size="{fs - 2}" text-anchor="end" fill="{st["rasi_label"]}">{escape(rl)}</text>')
        items = sorted(by_rasi[rasi], key=lambda b: b["rasi_offset_arcsec"])
        two_col = len(items) > 6
        for i, b in enumerate(items):
            lab = short(asc_label if b["key"] == "asc" else b["name"], field, fallback)
            deg = f" {dm(b['rasi_offset_arcsec'])}" if layout.get("show_degrees") else ""
            txt = f"{lab}{deg}{' R' if b['retrograde'] else ''}"
            cx = x + 6 + (cs // 2 if two_col and i % 2 else 0)
            cy = y + 32 + (i // 2 if two_col else i) * (fs + 4)
            color = st["ascendant"] if b["key"] == "asc" else st["body"]
            out.append(f'<text x="{cx}" y="{cy}" font-size="{fs - (2 if two_col else 0)}" fill="{color}" data-body="{b["key"]}" '
                       f'data-rasi="{rasi}">{escape(txt)}</text>')
        out.append("</g>")
    c = layout["center"]
    cx, cy = pad + c["col"] * cs, pad + c["row"] * cs
    w, h = c["cols"] * cs, c["rows"] * cs
    i = res["input"]
    lines = [ui["chart_title"], i["local"][:19].replace("T", " "), f"UTC{i['local'][19:]}",
             i["place"] or f"{i['lat']:.4f}, {i['lon']:.4f}", res["profile"]["name_my"],
             f"{res['astro']['ayanamsa']} {res['astro']['ayanamsa_dms']}"]
    out.append(f'<g data-center="1"><rect x="{cx}" y="{cy}" width="{w}" height="{h}" fill="none" stroke="{st["stroke"]}"/>')
    for k, line in enumerate(lines):
        out.append(f'<text x="{cx + w / 2}" y="{cy + 40 + k * (fs + 10)}" font-size="{fs + (2 if k == 0 else 0)}" text-anchor="middle" '
                   f'fill="{st["body"]}">{escape(line)}</text>')
    out.append("</g></svg>")
    return "".join(out)


def res_rasi_label(res: dict, rasi: int) -> str:
    for h in res["houses"]:
        if h["rasi"] == rasi:
            lab = h["rasi_label"]
            return lab.get("my") or lab["src"]
    return str(rasi)


# ---------------------------------------------------------------- printable report
def _table(rows: list[dict]) -> str:
    if not rows:
        return ""
    head = "".join(f"<th>{escape(str(k))}</th>" for k in rows[0])
    body = "".join("<tr>" + "".join(f"<td>{escape(str(v))}</td>" for v in r.values()) + "</tr>" for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def report_html(res: dict, svg: str, ui: dict, release: dict | None = None) -> str:
    i, a, r = res["input"], res["astro"], res["resources"]
    tabs = ui["tabs"]
    info = [{"": ui["info"]["local"], " ": i["local"]}, {"": ui["info"]["utc"], " ": i["utc"]},
            {"": ui["info"]["place"], " ": i["place"]}, {"": ui["info"]["coords"], " ": f"{i['lat']}, {i['lon']} ({i['tz']})"},
            {"": ui["info"]["profile"], " ": f"{res['profile']['name_en']} — {res['profile']['status_en']}"},
            {"": ui["info"]["rule_pack"], " ": f"{r['rule_pack']['id']} v{r['rule_pack']['version']} ({r['rule_pack']['status']}), sha256 {r['rule_pack']['sha256_raw'][:16]}…"},
            {"": ui["info"]["ephemeris"], " ": f"{a['provider']} — {a['ephemeris_mode_used']}"},
            {"": ui["info"]["ayanamsa"], " ": f"{a['ayanamsa']} {a['ayanamsa_dms']}"},
            {"": ui["info"]["node"], " ": a["node"]}, {"": ui["info"]["sunrise_conv"], " ": a["sunrise_convention"]}]
    lim = "".join(f"<li>{escape(x)}</li>" for x in res["profile"]["limitations_my"])
    rel = ""
    if release:
        rel = (f'<p class="note">Sann Nakhat v{escape(release["version"])} — {escape(release["status_en"])}. '
               f'License {escape(release["license"])}. Source code: <a href="{escape(release["source_url"])}">{escape(release["source_url"])}</a></p>')
    return f"""<!doctype html><html lang="my"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(ui['title'])}</title><style>
body{{font-family:{FONT_STACK};color:#1f2a44;max-width:900px;margin:24px auto;padding:0 16px;line-height:1.7}}
h1{{font-size:22px;margin:0}} h2{{font-size:17px;border-bottom:1px solid #c9b88f;margin-top:28px}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{border:1px solid #d8ccb0;padding:4px 6px;text-align:left}}
th{{background:#f6efe0}} .note{{font-size:12px;color:#5b4a2f}} .chart{{max-width:540px}}
@media print{{h2{{break-after:avoid}} table,.chart{{break-inside:avoid}} body{{margin:0}}}}
</style></head><body>
<h1>{escape(ui['title'])}</h1><div>{escape(ui['subtitle'])}</div>
<p class="note">{escape(ui['disclaimer'])}</p>
{_table(info)}
<h2>{escape(tabs[0])}</h2><div class="chart">{svg}</div>
<h2>{escape(tabs[1])}</h2>{_table(planet_rows(res, ui))}
<h2>{escape(tabs[2])}</h2>{_table(nakshatra_rows(res, ui))}
<h2>{escape(tabs[3])}</h2>{_table(bhava_rows(res, ui))}
<h2>{escape(tabs[4])}</h2>{_table(panchanga_rows(res, ui))}
<h2>{escape(ui['limitations'])}</h2><ul>{lim}</ul>
<p class="note">{escape(ui['label_note'])}</p>
{rel}
</body></html>"""
