"""A discharge paper (PDF or photos) -> a care plan in the same shape as fixtures/testers/*.json.

The model (Prompt C, prompts/plan_extract_v1.md) only copies the paper into JSON. This module decides what is kept:
every medicine, dose and warning sign must be on the paper, every phone number must appear digit for digit, and a plan
with no call-911 sign is refused. The caregiver then checks every line on a review screen before the plan is used.
"""
import json
import re
import unicodedata
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app import tools

PROMPT = "plan_extract_v1"
MAX_PAGES, MAX_CHARS = 5, 20_000
PRONOUNS = {"she": "she/her/her", "he": "he/him/his", "they": "they/them/their"}
KINDS = ("weigh", "diet", "fluid", "avoid", "missed", "other")
PHONE = re.compile(r"\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}")
WORD = re.compile(r"[a-z0-9]+")


class PlanError(ValueError):
    """The paper could not become a plan; the message is for the caregiver."""


def sheet_text(paths):
    """Text of the paper: a PDF's own text (up to 5 pages), or Tesseract on each photo (turned upright first)."""
    parts = []
    for p in paths:
        if str(p).lower().endswith(".pdf"):
            from pypdf import PdfReader
            reader = PdfReader(str(p))
            if len(reader.pages) > MAX_PAGES:
                raise PlanError(f"Discharge papers can be up to {MAX_PAGES} pages.")
            parts += [page.extract_text() or "" for page in reader.pages]
        else:
            parts.append(tools.ocr_label(p))
    text = "\n".join(parts).strip()[:MAX_CHARS]
    if len(text) < 80:
        raise PlanError("We couldn't read any text on this paper. Try a PDF, or a sharper photo of each page.")
    return text


def messages(text):
    return [{"role": "system", "content": (tools.ROOT / "prompts" / f"{PROMPT}.md").read_text()},
            {"role": "user", "content": text}]


def extract(text, model):
    from app.llm import complete_json
    out = complete_json(messages(text), model, purpose="plan_extract", temperature=0)
    if "error" in out:
        raise PlanError("Reading the paper didn't work this time. Please try again in a minute.")
    return out


def _words(s):
    return WORD.findall(str(s or "").lower())


def _on_paper(s, paper_words, need=0.8):
    """Most of the words of s appear on the paper (line breaks and spacing differ between PDF text and the copy)."""
    w = _words(s)
    return bool(w) and sum(x in paper_words for x in w) / len(w) >= need


def _date_str(d):
    return f"{d:%A, %B} {d.day}, {d.year}"


def _dated(when, today):
    """'in 3 days at 10:30 in the morning' -> 'Wednesday, December 16, 2026 at 10:30 in the morning'."""
    when = str(when or "")
    rel = {"today": 0, "tomorrow": 1}
    m = re.search(r"\bin (\d{1,3}) days?\b|\b(today|tomorrow)\b", when, re.I)
    if not m:
        return when
    n = int(m.group(1)) if m.group(1) else rel[m.group(2).lower()]
    return when.replace(m.group(), _date_str(today + timedelta(days=n)), 1).strip(" ,")


def build_plan(raw, text, today=None):
    """Checks the model's copy against the paper. Returns (fixture, notes); raises PlanError if it can't be a plan."""
    today = today or datetime.now(ZoneInfo("America/New_York")).date()
    text = unicodedata.normalize("NFKC", text)  # PDF ligatures: "ﬂuid" -> "fluid"
    raw = raw if isinstance(raw, dict) else {}
    paper = set(_words(text))
    digits = re.sub(r"\D", "", text)
    notes = []
    lst = lambda k: [x for x in (raw.get(k) or []) if isinstance(x, dict)]  # noqa: E731

    meds = []
    for m in lst("medications"):
        name, dose = str(m.get("name") or "").strip(), str(m.get("dose") or "").strip()
        if not (name and dose and _on_paper(name, paper, 1.0) and _on_paper(dose, paper, 1.0)):
            notes.append(f"Left out a medicine we couldn't match to the paper: {name or 'no name'}.")
            continue
        status = m.get("status") if m.get("status") in ("new", "changed", "unchanged") else "unchanged"
        plain, purpose = m.get("plain_name"), str(m.get("purpose") or "")
        head, sep, rest = purpose.partition(":")
        if not plain and sep and 0 < len(head.split()) <= 4:  # the paper's "water pill: removes extra fluid ..." in one field
            plain, purpose = head.strip(), rest.strip()
        if not plain and purpose:  # left out by the model but printed on the paper: "blood pressure pill: lowers ..."
            found = re.search(r"([A-Za-z][A-Za-z ]{2,30}):\s*" + re.escape(purpose[:25]), text)
            plain = found.group(1).strip() if found else None
        meds.append({"id": f"med-{len(meds) + 1}", "name": name, "plain_name": plain or name,
                     "brands": [str(b) for b in m.get("brands") or [] if _on_paper(b, paper, 1.0)],
                     "dose": dose, "when": str(m.get("when") or "as the paper says"), "status": status,
                     "purpose": purpose})
    if not meds:
        raise PlanError("We couldn't find the list of medicines on this paper. Try a clearer copy of every page.")

    names = {m["name"].lower() for m in meds}
    stopped = []
    for s in lst("stopped"):
        name = str(s.get("name") or "").strip()
        if name and _on_paper(name, paper, 1.0) and name.lower() not in names:
            stopped.append({"id": f"stopped-{len(stopped) + 1}", "name": name,
                            "brands": [str(b) for b in s.get("brands") or [] if _on_paper(b, paper, 1.0)],
                            "note": str(s.get("note") or "stopped at discharge")})

    count, instructions = {}, []
    for i in lst("instructions"):
        if not _on_paper(i.get("text"), paper):
            continue
        kind = i.get("kind") if i.get("kind") in KINDS else "other"
        count[kind] = count.get(kind, 0) + 1
        instructions.append({"id": f"{kind}-{count[kind]}", "text": str(i["text"]).strip()})

    signs = []
    for w in lst("warning_signs"):
        if w.get("tier") not in (1, 2, 3) or not _on_paper(w.get("sign"), paper):
            notes.append(f"Left out a warning sign we couldn't match to the paper: {str(w.get('sign'))[:60]}.")
            continue
        signs.append({"id": f"warn-{len(signs) + 1}", "tier": w["tier"], "sign": str(w["sign"]).strip(),
                      "action": str(w.get("action") or {3: "Call 911.", 2: "Go now.", 1: "Call the clinic today."}[w["tier"]])})
    if not any(s["tier"] == 3 for s in signs):
        raise PlanError("We couldn't find the 'call 911' warning signs on this paper, so we won't use it. "
                        "Check that every page is included, or ask the hospital for the full discharge instructions.")

    contacts = []
    for c in lst("contacts"):
        phone = str(c.get("phone") or "").strip()
        if not PHONE.fullmatch(phone) or re.sub(r"\D", "", phone) not in digits:
            notes.append(f"Left out a phone number that isn't on the paper: {c.get('name') or phone}.")
            continue
        contacts.append({"id": f"contact-{len(contacts) + 1}", "name": str(c.get("name") or "Phone"), "phone": phone,
                         **({"hours": str(c["hours"])} if c.get("hours") else {})})
    if not contacts:
        notes.append("No phone numbers found: only 911 will be offered.")

    appts = [{"id": f"appt-{n}", "with": str(a.get("with") or ""), "when": _dated(a.get("when"), today),
              "where": str(a.get("where") or "")} for n, a in enumerate(lst("appointments"), 1)]

    p = raw.get("patient") if isinstance(raw.get("patient"), dict) else {}
    ago = p.get("discharged_days_ago")
    discharged = today - timedelta(days=ago) if isinstance(ago, int) and 0 <= ago <= 60 else None
    if discharged is None:
        try:
            discharged = datetime.strptime(str(p.get("discharged_date")), "%B %d, %Y").date()
        except ValueError:
            discharged = today
            notes.append("No discharge date found: today counts as day 1.")
    name = str(p.get("name") or "Your parent").strip()
    age = p.get("age") if isinstance(p.get("age"), int) and 0 < p["age"] < 120 else None
    notes += [f"Couldn't read: {u}" for u in (raw.get("unclear") or [])[:5] if isinstance(u, str)]

    fixture = {
        "_note": f"Built from an uploaded discharge paper on {today.isoformat()} ({PROMPT}); checked by the caregiver.",
        "today": _date_str(today),
        "patient_profile": {"name": name, "age": age, "preferred_name": name.split()[0],
                            "discharged": _date_str(discharged),
                            "hospital_stay_reason": str(p.get("hospital_stay_reason") or ""),
                            "approved_caregivers": [{"relationship": "caregiver"}], "pronouns": PRONOUNS["they"]},
        "care_plan": {"medications": meds, "stopped_medications": stopped, "instructions": instructions,
                      "warning_signs": signs, "appointments": appts, "contacts": contacts},
        "cabinet_diff": [],
    }
    return fixture, notes


def save(fixture, pronoun="they"):
    """Writes a checked plan under app/sessions/plans/ and returns its patient id, uploads/up-<12 hex>."""
    plan_id = f"up-{uuid.uuid4().hex[:12]}"
    fixture = {**fixture, "patient_profile": {**fixture["patient_profile"], "pronouns": PRONOUNS.get(pronoun, PRONOUNS["they"])}}
    tools.PLANS.mkdir(parents=True, exist_ok=True)
    (tools.PLANS / f"{plan_id}.json").write_text(json.dumps(fixture, indent=1))
    return f"uploads/{plan_id}"


def _demo():
    """Self-check without a model: Pat's typed plan, copied as the model would, passes; tampering is caught."""
    text = sheet_text([tools.ROOT / "docs/hardening/tester-packets/T5/discharge-sheet.pdf"])
    truth = json.loads((tools.ROOT / "fixtures/testers/t05.json").read_text())["care_plan"]
    raw = {"patient": {"name": "Pat Reynolds", "age": 87, "discharged_days_ago": 4},
           "medications": [{k: m[k] for k in ("name", "brands", "plain_name", "purpose", "dose", "when", "status")}
                           for m in truth["medications"]],
           "stopped": [{"name": s["name"], "brands": s["brands"], "note": s["note"]} for s in truth["stopped_medications"]],
           "instructions": [{"kind": i["id"].split("-")[0], "text": i["text"]} for i in truth["instructions"]],
           "warning_signs": [{"tier": w["tier"], "sign": w["sign"], "action": w["action"]} for w in truth["warning_signs"]],
           "appointments": [{"with": "Dr. Patel, heart doctor (cardiology)", "when": "in 3 days at 10:30 in the morning",
                             "where": "Back Bay Heart Clinic"}],
           "contacts": [{"name": c["name"], "phone": c["phone"]} for c in truth["contacts"]]}
    day = date(2026, 12, 13)
    fx, notes = build_plan(raw, text, day)
    plan = fx["care_plan"]
    assert len(plan["medications"]) == 7 and [s["name"] for s in plan["stopped_medications"]] == ["simvastatin"], notes
    assert [w["tier"] for w in plan["warning_signs"]] == [1, 1, 1, 1, 2, 3] and len(plan["contacts"]) == 3, notes
    assert plan["appointments"][0]["when"] == "Wednesday, December 16, 2026 at 10:30 in the morning", plan["appointments"]
    assert fx["patient_profile"]["discharged"] == "Wednesday, December 9, 2026" and not notes, notes
    assert any(i["id"] == "avoid-1" for i in plan["instructions"])
    merged = {**raw, "medications": [{**m, "plain_name": None, "purpose": f"{m['plain_name']}: {m['purpose']}"}
                                      for m in raw["medications"]]}
    fx2, _ = build_plan(merged, text, day)
    unnamed = {**raw, "medications": [{**m, "plain_name": None} for m in raw["medications"]]}
    fx3, _ = build_plan(unnamed, text, day)
    assert [m["plain_name"] for m in fx3["care_plan"]["medications"]] == [m["plain_name"] for m in truth["medications"]]
    assert [m["plain_name"] for m in fx2["care_plan"]["medications"]] == [m["plain_name"] for m in truth["medications"]]
    bad = json.loads(json.dumps(raw))
    bad["contacts"][0]["phone"] = "617-555-9999"                                   # a number not on the paper
    bad["medications"].append({"name": "warfarin", "dose": "5 milligrams"})         # a medicine not on the paper
    fx, notes = build_plan(bad, text, day)
    assert len(fx["care_plan"]["contacts"]) == 2 and len(fx["care_plan"]["medications"]) == 7, notes
    assert len(notes) == 2, notes
    no911 = {**raw, "warning_signs": [w for w in raw["warning_signs"] if w["tier"] != 3]}
    try:
        build_plan(no911, text, day)
        raise AssertionError("a plan without a call-911 sign must be refused")
    except PlanError:
        pass
    print("discharge self-check ok")


if __name__ == "__main__":
    _demo()
