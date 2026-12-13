"""Part 1 self-check, in-process (no MCP server, no paid calls; RxNav answers come from app/.cache_rxnav.json).
    .venv/bin/python -m app.test_tools
"""
from app import tool_client as c
from app import tools as t

assert t.check_medicine_name("Lasix")["ingredients"] == ["furosemide"]
assert t.check_medicine_name("Toprol XL")["status"] == "matched"  # retired RxCUI: must not read as unknown
assert t.check_medicine_name("Zorvexa")["status"] == "no_match"   # made-up name: pharmacist_check, never a guess
for bad in (t.check_medicine_name(""), t.get_care_plan("x; drop"), t.read_label_photo("../../etc/passwd"),
            t.get_session_memory("../x"), c.call_tool("nope", {}), c.call_tool("get_care_plan", {"bad": 1})):
    assert "error" in bad, bad
assert t.get_care_plan("stopped-1")["name"] == "metoprolol tartrate"
assert "ibuprofen" in t.get_care_plan("avoid-1")["text"] and "error" not in t.get_care_plan("warn-4")  # A5 F4
assert "error" in t.get_care_plan("avoid-99") and "error" in t.get_care_plan("../med-1")
# other patients (A2 Synthea held-out): their own plan; a bad name is refused, never a path
s02 = [m["name"] for m in t.get_care_plan(patient="synthea/s02")["medications"]]
assert "clopidogrel" in s02 and s02 != [m["name"] for m in t.get_care_plan()["medications"]], s02
for bad in ("../p001", "synthea/../p001", "s02", 7):
    assert "error" in t.get_care_plan(patient=bad), bad
assert t.search_drug_label("Can she take Zorvexa with her pills?")["references"] == []
refs = t.search_drug_label("Does the water pill make her lose potassium?")["references"]
assert len(refs) == t.TOP_K and refs[0]["drug"] == "furosemide", refs[0]
# a phone photo saved sideways with an EXIF rotate flag, and one turned with no flag: both read like the upright label
import tempfile  # noqa: E402
from PIL import Image  # noqa: E402
label = t.ROOT / "fixtures/labels/label-01_clean.png"
upright = t.ocr_label(label)
assert "Metoprolol" in upright, upright
with Image.open(label) as im, tempfile.TemporaryDirectory() as d:
    exif = Image.Exif()
    exif[0x0112] = 6  # orientation: rotate 90 to view
    im.convert("RGB").rotate(90, expand=True).save(f"{d}/flag.jpg", exif=exif, quality=95)
    im.rotate(90, expand=True).save(f"{d}/noflag.png")
    for f in ("flag.jpg", "noflag.png"):
        assert "Metoprolol" in t.ocr_label(f"{d}/{f}"), (f, t.ocr_label(f"{d}/{f}"))
assert {s["name"] for s in c.list_tools()} == set(t.FUNCTIONS)
print("tools self-check ok")
