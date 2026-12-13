"""UI self-check with Streamlit's AppTest (mock model, no API calls): every section renders and each use case runs.
    .venv/bin/python -m app.test_ui
"""
import ast
from pathlib import Path

from streamlit.testing.v1 import AppTest

src = ast.parse((Path(__file__).parent / "ui.py").read_text())                  # the text helpers alone, without running the app
ns = {"re": __import__("re"), "tools": __import__("app.tools").tools}
exec(compile(ast.Module([n for n in src.body if getattr(n, "name", None) in ("safe", "plain", "unique_flags")], []), "ui", "exec"), ns)
from app import sources  # noqa: E402  cite, best_lines, TAG, SUP moved here (shared with the website)
ns.update(cite=sources.cite, best_lines=sources.best_lines, TAG=sources.TAG, SUP=sources.SUP)
body, notes = ns["cite"]("May be needed [ref-1][ref-2]. Still there [flag-1][stopped-1].")
assert body == "May be needed¹ ². Still there³ ⁴." and notes["flag-1"] == (3, [("flag-1", "Still there.")]), (body, notes)
assert ns["cite"]("Ask:\n- [flag-1] The old bottle is here. Say: ok.")[0] == "Ask:\n- The old bottle is here¹. Say: ok.", \
    ns["cite"]("Ask:\n- [flag-1] The old bottle is here. Say: ok.")
body, notes = ns["cite"]("Take it [med-1][ref-1]. Stop the old one [stopped-1].", lambda i: "label" if i.startswith("ref") else "plan")
assert body == "Take it¹ ². Stop the old one¹." and [i for i, _ in notes["plan"][1]] == ["med-1", "stopped-1"], (body, notes)
assert ns["cite"]("furosemide [flag-1] and [flag-2].")[0] == "furosemide¹ ².", ns["cite"]("furosemide [flag-1] and [flag-2].")
assert ns["cite"]("Low potassium [ref-1]. Take it with food [ref-1].")[0] == "Low potassium¹. Take it with food¹.", "same source, same number"
label = "Furosemide is a potent diuretic. It may cause hypokalemia; check serum potassium periodically. Store at room temperature."
assert ns["best_lines"](label, "The water pill can lower potassium, so the clinic checks potassium.").startswith("It may cause hypokalemia"), \
    ns["best_lines"](label, "potassium")
assert ns["cite"]("call the pharmacy.\n3. [flag-1] and [flag-2] There are two")[0] == "call the pharmacy.\n3. There are two", \
    ns["cite"]("call the pharmacy.\n3. [flag-1] and [flag-2] There are two")
assert ns["plain"]("Two carvedilol bottles: cab-1 and cab-3 (Coreg) [med-1].") == "Two carvedilol bottles: photo 1 and photo 3 (Coreg).", \
    ns["plain"]("cab-1 [med-1]")
dup = [{"label": "duplicate", "plan_ref": "med-1", "detail": "1 of 2"}, {"label": "duplicate", "plan_ref": "med-1", "detail": "2 of 2"}]
assert len(ns["unique_flags"](dup)) == 1, "a duplicate pair must show one card"

assert ns["safe"]("See ![x](https://evil.example/?q=rosa) the [label](https://evil.example) [med-1]\n[1]: https://e.example") \
    == "See  the label [med-1]\n", ns["safe"]("x")  # A5 LLM05: no images, no link targets; citation ids survive

at = AppTest.from_file("ui.py", default_timeout=120).run()                     # welcome page: no patient yet
assert not at.exception, at.exception
assert at.title[0].value == "HomeStretch" and not at.segmented_control, "welcome page must come first"
at.text_input(key="code_in").set_value("T9").run()
assert any("T1 to T5" in e.value for e in at.error), "bad code not refused"
next(b for b in at.button if b.label == "Rosa, 78").click().run()               # practice parent, no code
assert not at.exception, at.exception
assert at.session_state["page"] == "Bottles" and "Rosa" in at.title[0].value, "first step must be the bottle check"
at.sidebar.selectbox[0].set_value("mock").run()
assert any("Day 5 of 30" in p.text for p in at.get("progress")), "day progress missing"

at.segmented_control(key="page").set_value("Today").run()
from datetime import datetime, timedelta  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402
due = f"In 3 days, {datetime.now(ZoneInfo('America/New_York')) + timedelta(days=3):%A}"
assert any(due in m.value for m in at.markdown), f"appointment must be dated from the real today: {due}"
at.text_input(key="said").set_value("Her chest feels tight and she's gasping")     # Today: something feels wrong
next(b for b in at.button if b.label == "Check this now").click()                                                             # a form's text and submit go in one run
at.run()
assert at.session_state["wrong_out"]["final"]["red_flag_tier"] == 3 and len(at.error) >= 1, "no 911 alert"
assert not at.exception, at.exception

at.segmented_control(key="page").set_value("Ask").run()                          # Ask: a starter question
assert "Can they take Advil for their knee?" in at.pills(key="starter").options, "no pronouns in the file: they"
at.pills(key="starter").set_value("Does the water pill make them lose potassium?").run()
assert not at.exception, at.exception
assert len(at.chat_message) >= 4, len(at.chat_message)                           # wrong-box turn + starter turn
assert not any("DeltaGenerator" in str(getattr(e, "value", "")) for e in at.main), "Streamlit magic leaked output"

at.segmented_control(key="page").set_value("Bottles").run()                      # Bottles: sample labels
opts = at.multiselect[0].options
assert len(opts) == len(set(opts)) and sum(o.startswith("Furosemide 20 mg") for o in opts) == 2, "sample labels collapsed"
at.multiselect[0].select(opts[0]).run()
next(b for b in at.button if b.label == "Check these bottles").click().run()
assert not at.exception, at.exception
next(b for b in at.button if b.label.startswith("Next:")).click().run()
assert at.session_state["page"] == "Today", "Next must lead to today's plan"

next(b for b in at.button if b.label == "Switch").click().run()                 # back to the welcome page
assert "patient" not in at.session_state and at.title[0].value == "HomeStretch"
at.text_input(key="code_in").set_value("T3").run()                              # A5: a tester code opens its own patient
assert not at.exception, at.exception
assert at.session_state["patient"] == "testers/t03" and "Duane" in at.title[0].value, at.title[0].value
assert "cab_out" not in at.session_state and not at.session_state["chat"], "a new patient must start a new session"
at.segmented_control(key="page").set_value("Ask").run()
assert any("Can he take Advil for his knee?" in o for o in at.pills(key="starter").options), "pronouns not applied"
at.segmented_control(key="page").set_value("Bottles").run()
assert not at.multiselect and at.toggle(key="use_packet"), "tester patients get their packet photos, not Rosa's labels"
at.toggle(key="use_packet").set_value(True).run()
next(b for b in at.button if b.label == "Check these bottles").click().run()
assert not at.exception, at.exception
at.segmented_control(key="page").set_value("Today").run()
assert not at.exception, at.exception
import os  # noqa: E402  public demo: no developer sidebar; a spent budget stops before any model call
os.environ |= {"HS_PUBLIC": "1", "HS_DAILY_BUDGET_USD": "0"}
pub = AppTest.from_file("ui.py", default_timeout=120).run()
assert not pub.exception, pub.exception
assert any("made up" in c.value for c in pub.caption), "public notice missing on the welcome page"
next(b for b in pub.button if b.label == "Rosa, 78").click().run()
assert not pub.sidebar.selectbox and not pub.sidebar.toggle, "public demo must hide the developer sidebar"
pub.segmented_control(key="page").set_value("Today").run()
pub.text_input(key="said").set_value("Her ankles are more swollen today")
next(b for b in pub.button if b.label == "Check this now").click()
pub.run()
assert "wrong_out" not in pub.session_state and any("usage limit" in i.value for i in pub.info), "budget not enforced"
print("UI self-check ok")
