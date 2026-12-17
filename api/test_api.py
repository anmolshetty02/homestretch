"""Self-check for the website API, with the mock model (no API calls, no cost).

    python -m api.test_api

Runs Anmol's real LangGraph pipeline through every endpoint. Only the drug-label search model is stubbed, so the
check also runs where Hugging Face is unreachable.
"""
import os

os.environ["HS_MODEL"] = "mock"
os.environ["HS_SKIP_WARMUP"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import tools  # noqa: E402

tools._load_index = lambda: None
tools.search_drug_label = lambda question: {"results": []}
tools.FUNCTIONS["search_drug_label"] = tools.search_drug_label

from api.core import MAX_CHARS, MAX_PHOTOS  # noqa: E402
from api.server import app  # noqa: E402

c = TestClient(app)

assert c.get("/api/health").json()["ok"]
assert [p["name"] for p in c.get("/api/parents").json()] == ["Rosa", "Annette", "Moises", "Pat"]

s = c.post("/api/start", json={"code": "t5"}).json()
sid, plan = s["session"], s["plan"]
assert s["tester"] == "T5" and plan["name"] == "Pat" and plan["day"] >= 1
assert all(c_["tel"].startswith("tel:") for c_ in plan["contacts"]), "phone numbers come from the plan"
assert c.get(plan["samples"][0]["url"]).headers["content-type"] == "image/png"

r = c.post("/api/ask", json={"session": sid, "message": "Can she take Advil for her knee?"}).json()
assert r["kind"] == "reply" and r["id"]
r = c.post("/api/ask", json={"session": sid, "message": "her chest hurts and she can't breathe"}).json()
assert r["tier"] == 3, "an emergency message gets the 911 tier"
r = c.post("/api/bottles", data={"session": sid, "sample": "0,1"}).json()
assert r["kind"] == "reply"
# a tester's packet photos must reach the label reader (it only opens fixtures/labels/ and uploads)
for n in (1, 2):
    got = tools.read_label_photo(str((tools.SESSIONS / "uploads" / sid / f"sample-{n}.png").relative_to(tools.ROOT)))
    assert "error" not in got, got
assert isinstance(c.get(f"/api/open-items?session_id={sid}").json(), list)

assert c.post("/api/feedback", json={"session": sid, "reply": r["id"], "thumbs": "up"}).json()["ok"]
assert c.post("/api/survey", json={"session": sid, "scores": {"Easy to use": 5}, "comment": "ok"}).json()["ok"]

# What must be refused
assert c.post("/api/start", json={"code": "T9"}).status_code == 400
assert c.post("/api/start", json={"patient": "synthea/s01"}).status_code == 400, "only the practice parents"
assert c.post("/api/ask", json={"session": sid, "message": "x" * (MAX_CHARS + 1)}).status_code == 422
assert c.post("/api/ask", json={"session": "web-unknown", "message": "hi"}).status_code == 404
assert c.post("/api/bottles", data={"session": sid}, files={"photos": ("a.png", b"<svg onload=x>", "image/png")}).status_code == 400
assert c.post("/api/bottles", data={"session": sid, "sample": ",".join(map(str, range(MAX_PHOTOS + 1)))}).status_code == 400
assert c.get("/api/samples/..-app/0").status_code == 404
assert c.get("/api/samples/testers-t05/999").status_code == 404

# The Streamlit host's door (web/streamlit_app.py) uses the same logic through core.handle
import base64  # noqa: E402

from api import core  # noqa: E402

st_start = core.handle("start", {"patient": "p001"})
assert st_start["plan"]["samples"][0]["url"].startswith("data:image/jpeg;base64,"), "Streamlit gets inline thumbnails"
png = (core.ROOT / core.samples("p001")[0]["path"]).read_bytes()
r = core.handle("bottles", {"session": st_start["session"], "sample": [1],
                            "photos": ["data:image/png;base64," + base64.b64encode(png).decode()]})
assert r["kind"] == "reply" and isinstance(r["open_items"], list)
for bad in ({"session": st_start["session"], "photos": ["data:image/png;base64,PHN2Zz4="]},  # an SVG, not a photo
            {"session": st_start["session"], "photos": ["not base64!"]}):
    try:
        core.handle("bottles", bad)
        raise AssertionError("bad photo accepted")
    except core.HSError as e:
        assert e.status == 400
try:
    core.handle("delete_everything", {})
    raise AssertionError("unknown op accepted")
except core.HSError:
    pass

assert core.handle("health", {})["ai"] == "mock"
assert "cabinet" in r, "bottle replies carry one sticker per photo"
saved_model, saved_key = core.MODEL, os.environ.pop("DEEPSEEK_API_KEY", None)
core.MODEL = "deepseek-flash"
assert core.ai_status() == "no_key", "a missing key is reported, so the team can tell why answers fall back"
os.environ["DEEPSEEK_API_KEY"] = "paste-the-key-here"
assert core.ai_status() == "no_key", "a placeholder key is not a key"
core.MODEL = saved_model
os.environ.pop("DEEPSEEK_API_KEY")
if saved_key:
    os.environ["DEEPSEEK_API_KEY"] = saved_key

# discharge paper upload: refused safely when nothing real is read; a confirmed plan runs the whole app
import json as _json  # noqa: E402
from app import discharge  # noqa: E402
pdf = (core.ROOT / "docs/hardening/tester-packets/T5/discharge-sheet.pdf").read_bytes()
from io import BytesIO  # noqa: E402
from PIL import Image  # noqa: E402
_buf = BytesIO()
Image.new("RGB", (2, 1), "white").save(_buf, "JPEG")
try:  # the 2x1 px photo a broken resize once sent: refused, not read as nothing
    core.bottles(core.start(patient="testers/t05")["session"], [], [_buf.getvalue()])
    raise AssertionError("a 2x1 photo must be refused")
except core.HSError as e:
    assert e.status == 400 and "too small" in e.message, e.message
for bad, status in (([b"<svg>"], 400), ([], 400), ([pdf] * 6, 400), ([pdf], 422)):  # mock model reads no medicines: 422
    try:
        core.upload_plan(bad)
        raise AssertionError("must refuse")
    except core.HSError as e:
        assert e.status == status, (e.status, e.message)
try:
    core.start(upload="up-000000000000")
    raise AssertionError("an unknown upload must be refused")
except core.HSError as e:
    assert e.status == 404
text = discharge.sheet_text([core.ROOT / "docs/hardening/tester-packets/T5/discharge-sheet.pdf"])
truth = _json.loads((core.ROOT / "fixtures/testers/t05.json").read_text())["care_plan"]
raw = {"patient": {"name": "Pat Reynolds", "age": 87, "discharged_days_ago": 4},
       "medications": truth["medications"], "stopped": truth["stopped_medications"],
       "instructions": [{"kind": i["id"].split("-")[0], "text": i["text"]} for i in truth["instructions"]],
       "warning_signs": truth["warning_signs"], "contacts": truth["contacts"],
       "appointments": [{"with": "Dr. Patel", "when": "in 3 days at 10:30 in the morning", "where": "Back Bay Heart Clinic"}]}
fx, _ = discharge.build_plan(raw, text)
core.PENDING["up-0123456789ab"] = fx
up = core.start(upload="up-0123456789ab", pronoun="she", inline_samples=True)
assert up["plan"]["name"] == "Pat" and up["plan"]["pronouns"]["she"] == "she" and up["plan"]["day"] == 5, up["plan"]["day"]
assert up["plan"]["samples"] == [] and core.SESSIONS[up["session"]]["patient"].startswith("uploads/up-")
assert "up-0123456789ab" not in core.PENDING, "a confirmed upload is used once"
assert core.ask(up["session"], "Can she take Aleve?")["kind"] == "reply"
for bad in ("uploads/../p001", "uploads/up-xyz", "uploads/up-0123456789ab/../../x"):
    try:
        core.load_patient(bad)
        raise AssertionError(bad)
    except ValueError:
        pass
# a contact id used in place of the number gets the plan's number, never a hole ("her pharmacy is.")
_c = [{"id": "contact-2", "phone": "617-555-0123"}]
assert core.with_numbers("For dose questions, her pharmacy is [contact-2].", _c) == "For dose questions, her pharmacy is 617-555-0123 [contact-2]."
assert core.with_numbers("Call 617-555-0123 [contact-2].", _c) == "Call 617-555-0123 [contact-2]."
# numbered sources: one number per document, the exact plan line, and the whole plan with the cited line marked
_fx = core.load_patient("testers/t05")
_sid = core.start(patient="testers/t05")["session"]
_out = {"final": {"flags": []}, "references": []}
_body, _cites = core.cited(_sid, "Her plan says not to take Aleve [avoid-1]. Call the clinic [contact-1].", _out, _fx)
assert _body == "Her plan says not to take Aleve¹. Call the clinic¹." and len(_cites) == 1, (_body, _cites)
assert _cites[0]["kind"] == "plan" and "naproxen (Aleve)" in _cites[0]["lines"][0]["text"], _cites[0]["lines"]
assert sum(l["cited"] for sec in _cites[0]["plan"] for l in sec["lines"]) == 2, "both cited lines marked in the plan"
# kill switch: budget 0 in public mode stops every model call (ask, bottles, paper upload), the plan stays usable
_saved = core.PUBLIC, core.DAILY_BUDGET_USD
core.PUBLIC, core.DAILY_BUDGET_USD = True, 0.0
_ks = core.start(patient="testers/t05")
assert core.ask(_ks["session"], "Can she take Aleve?")["kind"] == "limit"
assert core.bottles(_ks["session"], [0], [])["kind"] == "limit"
try:
    core.upload_plan([pdf])
    raise AssertionError("upload must stop at the budget")
except core.HSError as e:
    assert e.status == 429, e.status
assert _ks["plan"]["contacts"], "phone numbers still come with the plan"
core.PUBLIC, core.DAILY_BUDGET_USD = _saved
# pronouns come from the file, "they" when it has none; dates follow the real calendar
from datetime import datetime as _dt  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402
assert core.plan_view("p001")["pronouns"]["shes"] == "they're", core.plan_view("p001")["pronouns"]
assert core.plan_view("testers/t04")["pronouns"]["she"] == "he" and core.plan_view("testers/t05")["pronouns"]["she"] == "she"
_now = _dt.now(ZoneInfo("America/New_York"))
assert core.plan_view("testers/t05")["today"] == f"{_now:%A, %B} {_now.day}", core.plan_view("testers/t05")["today"]
print("API self-check ok")
