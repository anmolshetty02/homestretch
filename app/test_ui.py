"""UI self-check with Streamlit's AppTest (mock model, no API calls): every section renders and each use case runs.
    .venv/bin/python -m app.test_ui
"""
import ast
from pathlib import Path

from streamlit.testing.v1 import AppTest

src = ast.parse((Path(__file__).parent / "ui.py").read_text())                  # cite() alone, without running the app
ns = {"re": __import__("re")}
exec(compile(ast.Module([n for n in src.body if getattr(n, "name", None) in ("cite", "safe")
                         or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "SOURCE")], []), "ui", "exec"), ns)
assert ns["cite"]("may be needed [ref-1][ref-2]. Still there [flag-1][stopped-1].") == \
    "may be needed :gray-badge[drug label]. Still there :gray-badge[bottle check] :gray-badge[care plan].", ns["cite"]("x [ref-1]")

assert ns["safe"]("See ![x](https://evil.example/?q=rosa) the [label](https://evil.example) [med-1]\n[1]: https://e.example") \
    == "See  the label [med-1]\n", ns["safe"]("x")  # A5 LLM05: no images, no link targets; citation ids survive

at = AppTest.from_file("ui.py", default_timeout=120).run()
at.sidebar.selectbox[0].set_value("mock").run()
assert not at.exception, at.exception
assert any("Day 5 of 30" in h.value for h in at.html), "capsule strip missing"

at.text_input[0].set_value("Her chest feels tight and she's gasping")            # Today: something feels wrong
at.button[0].click()                                                             # a form's text and submit go in one run
at.run()
assert at.session_state["wrong_out"]["final"]["red_flag_tier"] == 3 and len(at.error) >= 1, "no 911 alert"
assert not at.exception, at.exception

at.segmented_control(key="page").set_value("Ask").run()                          # Ask: a starter question
at.pills(key="starter").set_value("Does the water pill make her lose potassium?").run()
assert not at.exception, at.exception
assert len(at.chat_message) >= 4, len(at.chat_message)                           # wrong-box turn + starter turn
assert not any("DeltaGenerator" in str(getattr(e, "value", "")) for e in at.main), "Streamlit magic leaked output"

at.segmented_control(key="page").set_value("Bottles").run()                      # Bottles: sample labels
opts = at.multiselect[0].options
assert len(opts) == len(set(opts)) and sum(o.startswith("Furosemide 20 mg") for o in opts) == 2, "sample labels collapsed"
at.multiselect[0].select(opts[0]).run()
next(b for b in at.button if b.label == "Check these bottles").click().run()
assert not at.exception, at.exception

at.sidebar.text_input(key="tester").set_value("T3").run()                        # A5: a tester code opens its own patient
assert not at.exception, at.exception
assert at.session_state["patient"] == "testers/t03" and "Duane" in at.title[0].value, at.title[0].value
assert "cab_out" not in at.session_state, "switching patient must start a new session"
at.segmented_control(key="page").set_value("Ask").run()
assert any("Can he take Advil for his knee?" in o for o in at.pills(key="starter").options), "pronouns not applied"
at.segmented_control(key="page").set_value("Bottles").run()
assert not at.multiselect, "Rosa's sample labels must not show for a tester patient"
at.segmented_control(key="page").set_value("Today").run()
assert not at.exception, at.exception
at.sidebar.text_input(key="tester").set_value("T5").run()                        # switching patient on Today (live KeyError 12-10)
assert not at.exception, at.exception
import os  # noqa: E402  public demo: no model picker or trace; a spent budget stops before any model call
os.environ |= {"HS_PUBLIC": "1", "HS_DAILY_BUDGET_USD": "0"}
pub = AppTest.from_file("ui.py", default_timeout=120).run()
assert not pub.exception, pub.exception
assert not pub.sidebar.selectbox[0].label == "Model" and not pub.sidebar.toggle, "public demo must hide model and trace"
assert any("synthetic" in i.value for i in pub.info), "public banner missing"
pub.text_input[0].set_value("Her ankles are more swollen today")
pub.button[0].click()
pub.run()
assert "wrong_out" not in pub.session_state and any("usage limit" in i.value for i in pub.info), "budget not enforced"
print("UI self-check ok")
