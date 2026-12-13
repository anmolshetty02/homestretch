"""Build one take-home packet per A5 tester patient (fixtures/testers/t01..t05, made by
`python -m evals.synthea_import --testers`): a discharge sheet and photos of the bottles at home.

    .venv/bin/python -m evals.tester_packets    # writes docs/hardening/tester-packets/T1..T5/

The bottle photos come from key.json's cabinet, which has the planted problems; key.json itself is the answer key and
never goes to a tester. File names are numbered in the cabinet's shuffled order, so they give nothing away.
"""
import html
import json
import shutil
import subprocess

from app.tools import relative_day
from evals.render_labels import draw
from evals.run import ROOT

OUT = ROOT / "docs" / "hardening" / "tester-packets"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def sheet(fx):
    pr, plan = fx["patient_profile"], fx["care_plan"]
    e = html.escape
    rows = "".join(f"<tr><td><b>{e(m['name'])}</b> ({e(', '.join(m.get('brands', [])))})<br><small>{e(m['plain_name'])}: "
                   f"{e(m['purpose'])}</small></td><td>{e(m['dose'])}</td><td>{e(m['when'])}</td><td>{e(m['status'])}</td></tr>"
                   for m in plan["medications"])
    stopped = "".join(f"<li><b>{e(s['name'])}</b> ({e(', '.join(s.get('brands', [])))}): {e(s['note'])}</li>"
                      for s in plan["stopped_medications"]) or "<li>None</li>"
    li = lambda xs, k: "".join(f"<li>{e(x[k])}</li>" for x in xs)
    tier = {3: "Call 911", 2: "Go now", 1: "Call the clinic today"}
    signs = "".join(f"<li><b>{tier.get(w['tier'], 'Watch')}:</b> {e(w['sign'])}</li>" for w in plan["warning_signs"])
    # days counted from the fixture's "today", which the app moves to the day the tester opens it: the sheet never goes stale
    rel = lambda when: (r := relative_day(when, fx["today"], keep_date=False))[:1].lower() + r[1:]  # noqa: E731
    appts = "".join(f"<li>{e(a['with'])}, {e(rel(a['when']))}, {e(a['where'])}</li>" for a in plan["appointments"])
    contacts = "".join(f"<li>{e(c['name'])}: {e(c['phone'])}</li>" for c in plan["contacts"])
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Discharge instructions</title><style>
body{{font:11pt/1.4 Helvetica,Arial,sans-serif;margin:28px;color:#111}} h1{{font-size:17pt;margin:0}} h2{{font-size:12pt;
margin:16px 0 4px;border-bottom:1px solid #999}} table{{border-collapse:collapse;width:100%}} td,th{{border:1px solid #bbb;
padding:4px 6px;vertical-align:top;text-align:left}} small{{color:#444}} .note{{font-size:9pt;color:#555}}</style></head><body>
<p class="note">SYNTHETIC PATIENT FOR A CLASS PROJECT (HomeStretch user test). Not a real person. Not medical advice.</p>
<h1>Hospital discharge instructions: {e(pr['name'])}, age {pr['age']}</h1>
<p>Reason for stay: {e(pr['hospital_stay_reason'])}. Discharged {e(rel(pr['discharged']))}.
<span class="note">Days are counted from the day you open the app; the app shows the exact dates.</span></p>
<h2>Medicines to take at home</h2><table><tr><th>Medicine</th><th>Dose</th><th>When</th><th>Change</th></tr>{rows}</table>
<h2>Stop taking these</h2><ul>{stopped}</ul>
<h2>At home</h2><ul>{li(plan['instructions'], 'text')}</ul>
<h2>Warning signs</h2><ul>{signs}</ul>
<h2>Appointments</h2><ul>{appts}</ul><h2>Phone numbers</h2><ul>{contacts}</ul></body></html>"""


def main():
    key = json.loads((OUT / "key.json").read_text())
    for i, (fid, k) in enumerate(sorted(key.items()), 1):
        fx = json.loads((ROOT / "fixtures" / "testers" / f"{fid}.json").read_text())
        d = OUT / f"T{i}"
        shutil.rmtree(d, ignore_errors=True)
        (d / "bottle-photos").mkdir(parents=True)
        page = d / "discharge-sheet.html"
        page.write_text(sheet(fx))
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={d / 'discharge-sheet.pdf'}", page.as_uri()], check=True, capture_output=True)
        for n, item in enumerate(k["cabinet"], 1):
            draw(item["name"], item["strength"], item["directions"], fx["patient_profile"]["name"]).save(
                d / "bottle-photos" / f"bottle-{n}.png")
        print(f"T{i}: {fx['patient_profile']['preferred_name']}, {len(k['cabinet'])} bottle photos -> {d.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
