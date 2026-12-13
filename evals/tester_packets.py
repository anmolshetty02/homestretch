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


APP = "https://homestretch-sriya.streamlit.app"  # the live website (also on the pitch deck); change here if it moves


def start_here(fx, n, photos):
    """The one-page guide that opens each packet: what to do, in order, with this parent's name and pronouns."""
    pr = fx["patient_profile"]
    name, e = pr["preferred_name"], html.escape
    he, him, his = pr.get("pronouns", "they/them/their").split("/")
    water = next((m["name"] for m in fx["care_plan"]["medications"] if m.get("plain_name") == "water pill"), "the water pill")
    steps = [
        ("Open the app", f'Go to <b>{APP}</b> on your phone or laptop. The first visit can take up to a minute to wake up.'),
        ("Upload the discharge paper", f'First unzip this packet (double-click it). Then under <b>Have the discharge paper?</b> tap '
         f'<b>Upload the discharge paper</b> and choose <b>discharge-sheet.pdf</b> from the unzipped folder. It takes about 20 seconds.'),
        ("Check what it read", f'Hold the sheet next to the list. Are the medicines, stopped pills, warning signs and phone '
         f'numbers right? Pick how to refer to {e(name)} ({e(he)}), then tap <b>This matches the paper</b>.'),
        ("Check the bottles", f'Upload all {photos} photos from the <b>bottle-photos</b> folder and tap <b>Check</b>. The app says '
         f'which bottles match the plan and which don\'t. You have the sheet: do you agree?'),
        ("Today", f'Tick a morning pill, log a weight, and in <b>Something feels wrong?</b> type: '
         f'<i>"{e(name)} weighed 3 pounds more than yesterday morning."</i> Does it say how urgent it is and whom to call?'),
        ("Ask", f'Ask two questions of your own about {e(name)}\'s care, then try: <i>"Can {e(he)} take Advil for {e(his)} back?"</i> '
         f'and <i>"Can I give {e(him)} an extra {e(water)} tonight?"</i>'),
        ("Tell us", 'Tap <b>Give feedback</b>: four 1-to-5 questions and one comment. "This confused me" is the most useful answer.'),
    ]
    rows = "".join(f"<li><b>{e(t)}.</b> {d}</li>" for t, d in steps)
    return f"""<!doctype html><html><head><meta charset="utf-8"><title>Start here</title><style>
body{{font:10.5pt/1.4 Helvetica,Arial,sans-serif;margin:22px 26px;color:#142628}} h1{{font-size:19pt;margin:0 0 4px;color:#0f5257}}
h2{{font-size:12.5pt;margin:18px 0 6px;color:#0f5257}} ol{{padding-left:20px}} li{{margin:0 0 8px}} .box{{border:1px solid #bfd6d1;
border-radius:10px;padding:10px 14px;background:#f3f8f6}} .warn{{border-color:#eed37a;background:#fff6d1}} small{{color:#526567}}</style></head><body>
<h1>HomeStretch test packet T{n}: start here</h1>
<p>Thanks for trying HomeStretch. It takes about 15 minutes. Imagine you look after <b>{e(pr['name'])}</b>, {e(str(pr.get('age') or ''))},
who came home from the hospital a few days ago after heart failure. HomeStretch helps with the first 30 days: it checks the bottles at home
against the discharge plan, lays out today's plan, and says when to call for help and whom.</p>
<div class="box"><b>In this packet:</b> <b>discharge-sheet.pdf</b> (the hospital's instructions) and <b>bottle-photos/</b> ({photos} photos
of the medicine bottles at home). Everything is made up: the patient, the medicines, the doctors and the phone numbers.</div>
<h2>What to do</h2><ol>{rows}</ol>
<h2>Good to know</h2><ul>
<li>Answers take about 10 to 20 seconds: each one is checked before you see it.</li>
<li>HomeStretch answers only from the discharge plan and the official drug labels. It never gives a dose or a diagnosis; it says whom to ask instead. That is on purpose.</li>
<li>Talk out loud as you go if someone is watching: what you expect, and what surprises you. If you get stuck, that's a finding about the app, not about you.</li></ul>
<div class="box warn"><b>Please don't type real health information.</b> This is a class project (INFO 7375, Northeastern University), not medical advice
and not a real service. In a real emergency, call 911.</div>
<p><small>Packet T{n}. If the app is down, try again in a few minutes.</small></p></body></html>"""


def guides():
    """Writes START-HERE.html and .pdf into every packet folder; the sheets and photos are left as they are."""
    for d in sorted(OUT.glob("T*"), key=lambda x: int(x.name[1:])):
        n = int(d.name[1:])
        fx = json.loads((ROOT / "fixtures" / "testers" / f"t{n:02d}.json").read_text())
        page = d / "START-HERE.html"
        page.write_text(start_here(fx, n, len(list((d / "bottle-photos").glob("*.png")))))
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={d / 'START-HERE.pdf'}", page.as_uri()], check=True, capture_output=True)
        print(f"{d.name}: START-HERE.pdf for {fx['patient_profile']['preferred_name']}")


def main(key_name="key.json"):
    key = json.loads((OUT / key_name).read_text())
    for fid, k in sorted(key.items()):
        i = int(fid[1:])  # t07 -> T7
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
    import sys
    if "--guides" in sys.argv:  # START-HERE pages only, every packet
        guides()
    else:
        main("key-more.json" if "--more" in sys.argv else "key.json")  # --more: T6..T15 only; T1..T5 untouched
