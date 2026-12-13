"""HomeStretch website logic, shared by both ways of hosting the new website:

- web/streamlit_app.py  runs it inside Streamlit (Streamlit Community Cloud, free)
- api/server.py         runs it as a FastAPI web API (any Docker host)

Nothing in app/ changes. This module only calls app.graph.run_turn and app.tools, with the same public-demo rules as
app/ui.py: fixed model, daily spend budget, per-session limits, plan phone numbers on any error, and log lines that
hold sizes, never the caregiver's words. No web framework is imported here.
"""
import base64
import hashlib
import json
import os
import re
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evals.run import load_env  # noqa: E402
load_env()  # local .env; on Streamlit Cloud the secrets are already environment variables
if os.environ.get("LANGSMITH_API_KEY"):  # same as app/ui.py: traces only the app, never the evals
    os.environ.setdefault("LANGSMITH_TRACING", "true")
    os.environ.setdefault("LANGSMITH_PROJECT", "homestretch-demo")
os.environ.setdefault("HS_REAL_DATES", "1")  # fixture dates follow the real calendar (app/tools.py _to_real_dates)
from app import tools  # noqa: E402
from app.tools import ROOT, load_patient  # noqa: E402

PUBLIC = os.environ.get("HS_PUBLIC") == "1"
MODEL = "deepseek-flash" if PUBLIC else os.environ.get("HS_MODEL", "deepseek-flash")
DAILY_BUDGET_USD = float(os.environ.get("HS_DAILY_BUDGET_USD", "1.00"))
MAX_TURNS, MAX_PHOTOS, MAX_CHARS, MAX_PHOTO_BYTES = 40, 15, 500, 8_000_000
if PUBLIC:  # same as app/ui.py: a hung model fails within 20 s per call, and one failure ends the turn
    os.environ.setdefault("HS_CALL_TIMEOUT_S", "20")

MANIFEST = json.loads((ROOT / "fixtures" / "labels" / "manifest.json").read_text())
PRACTICE = ["p001", "testers/t02", "testers/t04", "testers/t05"]  # same practice parents as the Streamlit app
PACKETS = ROOT / "docs" / "hardening" / "tester-packets"
FEEDBACK = tools.SESSIONS / "feedback.jsonl"  # same files as app/ui.py, so evals/logstats.py reads both
SURVEY = tools.SESSIONS / "survey.jsonl"
SURVEY_QUESTIONS = ("Easy to use", "Trust the answers", "Clear answers", "Would use it")
STICKERS = {  # cabinet-check labels in the caregiver's words (same wording as app/ui.py)
    "stopped_still_present": ("Stopped at discharge", "stop"),
    "dose_changed": ("Dose changed", "caution"),
    "new_not_filled": ("Not picked up yet", "info"),
    "not_on_list": ("Not on the list", "caution"),
    "duplicate": ("Two of the same", "caution"),
    "pharmacist_check": ("Ask the pharmacist", "caution"),
    "ok": ("Matches the plan", "ok"),
}

SESSIONS = {}  # session id -> {"patient", "tester", "turns", "replies"}; in memory, like Streamlit's session state
_sessions_lock = threading.Lock()
PENDING = {}  # uploaded plan id -> plan read from a discharge paper, waiting for the caregiver to confirm it
MAX_SHEET_FILES = 5


class HSError(Exception):
    """A request the website should refuse, with the message to show the visitor."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


# ------------------------------------------------------------------------------------------- helpers from app/ui.py
# Copied, not imported: importing app/ui.py would start a Streamlit page.
def slots(when):
    w = when.lower()
    out = [s for s, words in (("Morning", ("morning",)), ("Afternoon", ("afternoon",)),
                              ("Evening", ("evening", "bedtime", "dinner", "night"))) if any(x in w for x in words)]
    return out or (["Morning", "Evening"] if w.startswith("twice") else ["Morning", "Afternoon", "Evening"]
                   if w.startswith("three") else ["Morning"])


def safe(text):
    """Drop images and keep only link text, so an injected link or image cannot carry text out (A5, OWASP LLM05).
    The website renders replies as text nodes, never as HTML."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"(?m)^\s*\[[^\]]+\]:\s*\S+.*$", "", text)
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)


def plain(detail):
    detail = re.sub(r"\bcab-(\d+)\b", r"photo \1", str(detail or ""))
    return safe(re.sub(r"\s*\[?\b(?:med|stopped|ref|flag|name)-\d+\b\]?", "", detail))


def unique_flags(flags):
    seen, out = set(), []
    for x in flags:
        k = (x.get("label"), x.get("plan_ref") or x.get("cabinet_ref") or x.get("detail"))
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def _date(s):
    return datetime.strptime(s, "%A, %B %d, %Y")


def tester_patient(code):
    code = (code or "").strip().upper()
    return f"testers/t{int(code[1:]):02d}" if re.fullmatch(r"T[1-5]", code) else None


def tel(phone):
    return "tel:" + re.sub(r"\D", "", phone)


# ------------------------------------------------------------------------------------------- logging
def log(event, sid=None, chars=0, photos=0, **fields):
    """One JSON line per turn, error or rating (A6 observability). Sizes only, never the caregiver's words."""
    s = SESSIONS.get(sid) or {}
    print(json.dumps({"event": event, "surface": "web", "time": datetime.now().isoformat(timespec="seconds"),
                      "session": sid, "tester": s.get("tester") or "", "patient": s.get("patient"),
                      "chars": chars, "photos": photos, **fields}), flush=True)


# ------------------------------------------------------------------------------------------- patient views
def samples(patient):
    """Sample photos a visitor can use instead of their own: Rosa's synthetic labels, or a tester's packet."""
    if patient.startswith("uploads/"):  # a plan from an uploaded paper: the caregiver photographs their own bottles
        return []
    if patient == "p001":
        return [{"path": lab["path"], "caption": f"{lab['truth']['name']} {lab['truth']['strength']}"}
                for lab in MANIFEST["labels"] if lab["style"] == "clean"]
    packet = sorted((PACKETS / f"T{patient[-1]}" / "bottle-photos").glob("*.png"),
                    key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))
    return [{"path": str(p.relative_to(ROOT)), "caption": f"Bottle {i + 1}"} for i, p in enumerate(packet)]


def sample_path(patient_key, index):
    """The file behind one sample photo, or None. Only the practice parents' and testers' own photos."""
    patient = patient_key.replace("-", "/")
    if patient not in PRACTICE and tester_patient("T" + patient[-1:]) != patient:
        return None
    items = samples(patient)
    return ROOT / items[index]["path"] if 0 <= index < len(items) else None


def _thumb(path):
    """A small JPEG of a sample photo as a data URL, for hosts that cannot serve files (Streamlit)."""
    from io import BytesIO

    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((420, 420))
    buf = BytesIO()
    im.save(buf, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def plan_view(patient, inline_samples=False, fx=None):
    fx = fx or load_patient(patient)
    plan, prof = fx["care_plan"], fx["patient_profile"]
    she, him, her = prof.get("pronouns", "they/them/their").split("/")  # the file's pronouns; never guessed from a name
    today = _date(fx["today"])
    meds = []
    for m in plan["medications"]:
        status = m.get("status") or "unchanged"
        meds.append({"id": m["id"], "plain_name": m["plain_name"], "name": m["name"],
                     "dose": m["dose"].replace(" milligrams", " mg"), "when": m["when"], "purpose": m.get("purpose", ""),
                     "status": status, "changed": status != "unchanged", "slots": slots(m["when"])})
    key = patient.replace("/", "-")
    return {
        "id": patient,
        "name": prof["preferred_name"], "full_name": prof.get("name", prof["preferred_name"]), "age": prof.get("age"),
        "pronouns": {"she": she, "him": him, "her": her, "shes": "they're" if she == "they" else f"{she}'s",
                     "s": "" if she == "they" else "s"},  # "they're dizzy when they stand up"
        "day": (today - _date(prof["discharged"])).days + 1,
        "today": f"{today:%A, %B} {today.day}", "discharged": prof["discharged"],
        "medications": meds,
        "stopped": [{"id": s["id"], "name": s["name"], "note": s.get("note", "")} for s in plan.get("stopped_medications", [])],
        "instructions": [{"id": i["id"], "text": i["text"]} for i in plan.get("instructions", [])],
        "warning_signs": [{"id": w["id"], "tier": w["tier"], "sign": w["sign"], "action": w.get("action", "")}
                          for w in plan["warning_signs"]],
        "contacts": [{**c, "tel": tel(c["phone"])} for c in plan["contacts"]],
        "appointments": plan.get("appointments", []),
        "samples": [{"index": i, "caption": s["caption"],
                     "url": _thumb(ROOT / s["path"]) if inline_samples else f"/api/samples/{key}/{i}"}
                    for i, s in enumerate(samples(patient))],
    }


def flag_view(x):
    title, tone = STICKERS.get(x.get("label"), (str(x.get("label") or "Note"), "info"))
    m = re.fullmatch(r"cab-(\d+)", str(x.get("cabinet_ref") or ""))
    return {"label": x.get("label"), "title": title, "tone": tone, "detail": plain(x.get("detail")),
            "photo": int(m.group(1)) if m else None}  # which checked photo it is about (1 = the first), if any


def with_numbers(text, contacts):
    """The model sometimes writes a contact id where the number belongs ("her pharmacy is [contact-2]."). Stripping the
    id would leave "her pharmacy is.", so put the plan's number there unless it is already in the reply."""
    phones = {c["id"]: c["phone"] for c in contacts}
    return re.sub(r"\[(contact-\d+)\]", lambda m: m.group() if m.group(1) not in phones or phones[m.group(1)] in text
                  else f"{phones[m.group(1)]} {m.group()}", text)


def cited(sid, text, out, fx):
    """Reply text with one superscript number per source, and per source the exact lines it rests on (the same code
    as the Streamlit app, app/sources.py). The plan source carries the whole plan with the cited lines marked."""
    from app import sources
    refs, plan, today = out.get("references") or [], fx["care_plan"], fx["today"]
    diff = (tools.get_session_memory(sid).get("cabinet_diff") or []) + (out["final"].get("flags") or [])
    her = fx["patient_profile"].get("pronouns", "they/them/their").split("/")[2]
    body, notes = sources.cite(text, lambda i: sources.doc_of(i, refs))
    titles = {"plan": f"{her.capitalize()} discharge plan", "bottle": "Your bottle check", "name": "Drug name check (RxNorm)"}
    out_list = []
    for d, (n, said) in notes.items():
        ids = {i for i, _ in said}
        lines = {}  # the same label sentence often sits in two sections: one line, both section names
        for sec, line in (sources.source_line(i, s, refs, plan, diff, today) for i, s in said):
            if line and sec not in lines.setdefault(line, []):
                lines[line].append(sec)
        item = {"n": n, "kind": d.split(":")[0], "title": titles.get(d) or f"FDA drug label: {d.split(':', 1)[1]}",
                "lines": [{"section": ", ".join(x for x in secs if x), "text": safe(line)} for line, secs in lines.items()]}
        if d == "plan":
            item["plan"] = [{"title": sources.SECTION.get(sec, sec).capitalize(),
                             "lines": [{"text": sources.plan_line(it, today), "cited": it.get("id") in ids} for it in items]}
                            for sec, items in plan.items() if items]
        elif d.startswith("label:"):
            r = next((sources.ref_of(i, refs) for i in ids if sources.ref_of(i, refs)), {}) or {}
            if sources.SET_ID.fullmatch(str(r.get("set_id", ""))):
                item["link"] = sources.DAILYMED + r["set_id"]
        out_list.append(item)
    return body, out_list


def reply_view(sid, out):
    f = out["final"]
    tier = f.get("red_flag_tier")
    fx = load_patient(SESSIONS[sid]["patient"])
    text, citations = cited(sid, with_numbers(safe(f.get("reply") or ""), fx["care_plan"]["contacts"]), out, fx)
    sources = [c["title"] for c in citations]
    if tier == 3:
        text = re.sub(r"^\W*call 911 now[.!]?\s*", "", text, flags=re.I)
    flags = unique_flags([x for x in f.get("flags") or [] if isinstance(x, dict)])
    rid = hashlib.md5((sid + (f.get("reply") or "") + str(time.time())).encode()).hexdigest()[:10]
    SESSIONS[sid]["replies"][rid] = {"tier": tier, "by": f.get("by"), "reply": f.get("reply")}
    return {"kind": "reply", "id": rid, "tier": tier, "text": text.strip(), "sources": sources, "citations": citations,
            "problems": [flag_view(x) for x in flags if x.get("label") != "ok"],
            "matches": [plain(x.get("detail")) for x in flags if x.get("label") == "ok"],
            "cabinet": [v for v in map(flag_view, flags) if v["photo"]],  # one sticker per checked photo
            "by": f.get("by"), "fallback": str(f.get("by") or "").startswith("fallback")}


def contacts_line(patient):
    return " · ".join(f"{c['name']}: {c['phone']}" for c in load_patient(patient)["care_plan"]["contacts"])


# ------------------------------------------------------------------------------------------- the turn
def run(sid, **kw):
    from app import llm
    from app.graph import run_turn
    s = SESSIONS[sid]
    chars, photos = len(kw.get("message") or ""), len(kw.get("photos") or [])
    if PUBLIC and (llm.spent_today() >= DAILY_BUDGET_USD or s["turns"] >= MAX_TURNS):
        log("limit", sid, chars, photos)
        return {"kind": "limit", "text": "This demo has reached its usage limit for now. Please try again later. "
                                         "In an emergency, call 911."}
    s["turns"] += 1
    t0 = time.monotonic()
    try:
        out = run_turn(sid, model=MODEL, patient=s["patient"], **kw)
    except Exception as e:  # noqa: BLE001  degrade to the plan's phone numbers, never a traceback
        log("error", sid, chars, photos, kind=type(e).__name__, latency_s=round(time.monotonic() - t0, 2))
        return {"kind": "error", "text": "Something went wrong on our side, so this was not checked. "
                                         f"{contacts_line(s['patient'])}. In an emergency, call 911."}
    f = out["final"]
    log("turn", sid, chars, photos, by=f.get("by"), tier=f.get("red_flag_tier"), steps=[t["step"] for t in out["trace"]],
        calls=len(out["usage"]), cached=sum(bool(u["cached"]) for u in out["usage"]),
        latency_s=round(time.monotonic() - t0, 2), cost_usd=round(sum(u["cost_usd"] for u in out["usage"]), 5))
    return reply_view(sid, out)


def ai_status():
    """Whether the model can be reached, as far as the server can tell without calling it. Never reveals the key."""
    if MODEL == "mock":
        return "mock"
    key = os.environ.get("DEEPSEEK_API_KEY") or ""
    return "ready" if key.startswith("sk-") and len(key) > 20 else "no_key"


def session(sid):
    s = SESSIONS.get(sid or "")
    if not s:
        raise HSError(404, "This session has ended. Please start again.")
    return s


# ------------------------------------------------------------------------------------------- what the website asks for
def parents():
    out = []
    for pid in PRACTICE:
        p = load_patient(pid)["patient_profile"]
        out.append({"id": pid, "name": p["preferred_name"], "age": p.get("age")})
    return out


def start(code=None, patient=None, inline_samples=False, upload=None, pronoun=None):
    tester = ""
    if upload:  # the caregiver checked the plan read from their paper and tapped "This matches the paper"
        fx = PENDING.pop(str(upload), None) if re.fullmatch(r"up-[0-9a-f]{12}", str(upload)) else None
        if not fx:
            raise HSError(404, "This upload has expired. Please upload the discharge paper again.")
        from app import discharge
        patient = discharge.save(fx, pronoun if pronoun in discharge.PRONOUNS else "they")
    elif code:
        patient = tester_patient(code)
        if not patient:
            raise HSError(400, "Tester codes are T1 to T5.")
        tester = code.strip().upper()
    elif patient not in PRACTICE:
        raise HSError(400, "Choose a practice parent or enter a tester code.")
    sid = f"web-{uuid.uuid4().hex[:12]}"
    with _sessions_lock:
        if len(SESSIONS) > 5000:  # keep memory bounded on a long-running host: drop the oldest sessions
            for k in list(SESSIONS)[:1000]:
                SESSIONS.pop(k, None)
        SESSIONS[sid] = {"patient": patient, "tester": tester, "turns": 0, "replies": {}}
    log("start", sid)
    return {"session": sid, "tester": tester, "plan": plan_view(patient, inline_samples),
            "limits": {"chars": MAX_CHARS, "photos": MAX_PHOTOS}}


def upload_plan(files):
    """files: raw bytes of one PDF or up to 5 page photos. Reads the paper into a plan for the caregiver to check."""
    import tempfile
    from app import discharge, llm
    if not files or len(files) > MAX_SHEET_FILES:
        raise HSError(400, f"Upload one PDF, or up to {MAX_SHEET_FILES} photos of the pages.")
    for data in files:
        if len(data) > MAX_PHOTO_BYTES or not (_image_ok(data) or data[:5] == b"%PDF-"):
            raise HSError(400, "The discharge paper must be a PDF, JPG or PNG under 8 MB.")
        if data[:5] != b"%PDF-" and _too_small(data):
            raise HSError(400, "A page photo is too small to read. Take each page again, filling the frame.")
    if PUBLIC and llm.spent_today() >= DAILY_BUDGET_USD:
        raise HSError(429, "This demo has reached its usage limit for now. Please try again later.")
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for i, data in enumerate(files):
            ext = ".pdf" if data[:5] == b"%PDF-" else ".png" if data[:4] == b"\x89PNG" else ".jpg"
            (path := Path(d) / f"page-{i + 1}{ext}").write_bytes(data)
            paths.append(path)
        try:
            text = discharge.sheet_text(paths)
            fx, notes = discharge.build_plan(discharge.extract(text, MODEL), text)
        except discharge.PlanError as e:
            log("plan_refused", None, chars=0, photos=len(files))
            raise HSError(422, str(e)) from None
        except Exception as e:  # noqa: BLE001  a broken PDF or image: say so, never a traceback
            log("plan_error", None, kind=type(e).__name__)
            raise HSError(422, "We couldn't open this file. Try a PDF, or a clear photo of each page.") from None
    plan_id = f"up-{uuid.uuid4().hex[:12]}"
    with _sessions_lock:
        if len(PENDING) > 500:
            for k in list(PENDING)[:100]:
                PENDING.pop(k, None)
        PENDING[plan_id] = fx
    log("plan_read", None, photos=len(files), meds=len(fx["care_plan"]["medications"]), notes=len(notes))
    return {"upload": plan_id, "plan": plan_view("uploads/pending", fx=fx), "notes": notes}


def ask(sid, message):
    session(sid)
    message = (message or "").strip()
    if not message or len(message) > MAX_CHARS:
        raise HSError(422, f"Questions can be up to {MAX_CHARS} characters.")
    return run(sid, message=message)


def _image_ok(data):
    return data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff"


def _too_small(data):
    """A photo too small to hold a readable label (a broken resize once sent 2x1 px images that read as nothing)."""
    from io import BytesIO
    from PIL import Image
    try:
        with Image.open(BytesIO(data)) as im:
            return min(im.size) < 40 or max(im.size) < 100
    except Exception:  # noqa: BLE001  not an image we can open
        return True


def bottles(sid, picks, uploads):
    """picks: sample indices. uploads: raw image bytes, one per photo."""
    s = session(sid)
    picks = [int(i) for i in picks if str(i).isdigit()]
    if len(picks) + len(uploads) == 0:
        raise HSError(400, "Add at least one photo.")
    if len(picks) + len(uploads) > MAX_PHOTOS:
        raise HSError(400, f"Up to {MAX_PHOTOS} photos at a time.")
    items = samples(s["patient"])
    up_dir = tools.SESSIONS / "uploads" / sid
    paths = []
    for i in picks:
        if not 0 <= i < len(items):
            continue
        src = ROOT / items[i]["path"]
        if src.is_relative_to(ROOT / "fixtures" / "labels"):
            paths.append(items[i]["path"])
        else:  # tester-packet photos: the label reader only opens fixtures/labels/ and uploads (same as app/ui.py)
            up_dir.mkdir(parents=True, exist_ok=True)
            dest = up_dir / f"sample-{i + 1}{src.suffix}"
            dest.write_bytes(src.read_bytes())
            paths.append(str(dest.relative_to(ROOT)))
    for i, data in enumerate(uploads):
        if len(data) > MAX_PHOTO_BYTES or not _image_ok(data):
            raise HSError(400, "Photos must be JPG or PNG images under 8 MB.")
        if _too_small(data):
            raise HSError(400, f"Photo {i + 1} is too small to read. Take it again with the label filling the frame.")
        up_dir.mkdir(parents=True, exist_ok=True)
        dest = up_dir / f"photo-{i + 1}{'.png' if data[:4] == b'\x89PNG' else '.jpg'}"  # never the visitor's file name
        dest.write_bytes(data)
        paths.append(str(dest.relative_to(ROOT)))
    out = run(sid, photos=paths)
    if out.get("kind") == "reply":
        out["open_items"] = open_items(sid)
    return out


def open_items(sid):
    session(sid)
    diff = tools.get_session_memory(sid).get("cabinet_diff") or []
    return [flag_view(x) for x in unique_flags([x for x in diff if isinstance(x, dict) and x.get("label") != "ok"])]


def feedback(sid, reply, thumbs):
    s = session(sid)
    r = s["replies"].get(reply)
    if not r or thumbs not in ("up", "down", None):
        raise HSError(404, "That reply is no longer available.")
    FEEDBACK.parent.mkdir(exist_ok=True)
    row = {"key": reply, "time": datetime.now().isoformat(timespec="seconds"), "tester": s["tester"],
           "session": sid, "thumbs": thumbs, "comment": "", "tier": r["tier"], "by": r["by"],
           "reply": r["reply"], "surface": "web"}
    with open(FEEDBACK, "a") as fh:
        fh.write(json.dumps(row) + "\n")
    log("rating", sid, thumbs=thumbs, tier=r["tier"], by=r["by"])
    return {"ok": True}


def survey(sid, scores, comment):
    s = session(sid)
    keep = {k: v for k, v in (scores or {}).items()
            if k in SURVEY_QUESTIONS and (v is None or (isinstance(v, int) and 1 <= v <= 5))}
    comment = str(comment or "")[:MAX_CHARS]
    SURVEY.parent.mkdir(exist_ok=True)
    with open(SURVEY, "a") as fh:
        fh.write(json.dumps({"time": datetime.now().isoformat(timespec="seconds"), "tester": s["tester"],
                             "session": sid, "patient": s["patient"], **keep, "comment": comment,
                             "surface": "web"}) + "\n")
    log("survey", sid, **keep, comment_chars=len(comment))
    return {"ok": True}


def handle(op, p):
    """One request from the website, as an operation name and a JSON payload (the Streamlit host's door)."""
    p = p if isinstance(p, dict) else {}
    if op == "health":
        return {"ok": True, "public": PUBLIC, "ai": ai_status()}
    if op == "parents":
        return parents()
    if op == "start":
        return start(p.get("code"), p.get("patient"), inline_samples=True, upload=p.get("upload"),
                     pronoun=p.get("pronoun"))
    if op == "plan":
        files = p.get("files") or []
        if not isinstance(files, list) or len(files) > MAX_SHEET_FILES:
            raise HSError(400, f"Upload one PDF, or up to {MAX_SHEET_FILES} photos of the pages.")
        try:
            raw = [base64.b64decode(str(x).split(",", 1)[-1], validate=True) for x in files]
        except ValueError:
            raise HSError(400, "The discharge paper must be a PDF, JPG or PNG under 8 MB.") from None
        return upload_plan(raw)
    if op == "ask":
        return ask(p.get("session"), str(p.get("message") or ""))
    if op == "bottles":
        photos = p.get("photos") or []
        if not isinstance(photos, list) or len(photos) > MAX_PHOTOS:
            raise HSError(400, f"Up to {MAX_PHOTOS} photos at a time.")
        try:  # data URLs from the browser: "data:image/jpeg;base64,...."
            raw = [base64.b64decode(str(x).split(",", 1)[-1], validate=True) for x in photos]
        except ValueError:
            raise HSError(400, "Photos must be JPG or PNG images under 8 MB.") from None
        return bottles(p.get("session"), p.get("sample") or [], raw)
    if op == "open_items":
        return open_items(p.get("session"))
    if op == "feedback":
        return feedback(p.get("session"), str(p.get("reply") or ""), p.get("thumbs"))
    if op == "survey":
        return survey(p.get("session"), p.get("scores") or {}, p.get("comment") or "")
    raise HSError(400, "Unknown request.")
