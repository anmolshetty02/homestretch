"""HomeStretch caregiver app. Mobile-first, one step at a time: welcome -> check the bottles -> today -> ask.

    .venv/bin/python -m app.mcp_server --model deepseek-flash &     # optional: tools over MCP
    .venv/bin/streamlit run app/ui.py

Theme (colors, fonts) lives in .streamlit/config.toml. Developer settings (model, tools, trace, memory) are in the
sidebar only when HS_PUBLIC is not set; the public demo shows caregivers only what they need.
"""
import hashlib
import json
import os
import re
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # `streamlit run app/ui.py` puts app/, not the repo, on the path
from app import tools  # noqa: E402
from app.tools import ROOT, load_patient  # noqa: E402

st.set_page_config(page_title="HomeStretch", page_icon=":material/home_health:", layout="centered",
                   initial_sidebar_state="collapsed")

# Public demo (A6): the host sets HS_PUBLIC=1 in its secrets. Model fixed to deepseek-flash, tools in-process,
# no developer sidebar, a daily spend budget and per-session limits. The prepaid DeepSeek balance is the hard cap.
PUBLIC = os.environ.get("HS_PUBLIC") == "1"
DAILY_BUDGET_USD = float(os.environ.get("HS_DAILY_BUDGET_USD", "1.00"))
MAX_TURNS, MAX_PHOTOS, MAX_CHARS = 40, 15, 500
from evals.run import load_env  # noqa: E402
load_env()  # local .env; on Streamlit Cloud the secrets are already environment variables
if os.environ.get("LANGSMITH_API_KEY"):  # traces only the app: evals import the same graph but never set this
    os.environ.setdefault("LANGSMITH_TRACING", "true")
    os.environ.setdefault("LANGSMITH_PROJECT", "homestretch-demo")
os.environ.setdefault("HS_REAL_DATES", "1")  # fixture dates follow the real calendar (app/tools.py _to_real_dates)
if PUBLIC:  # a hung model fails within 20 s per call, and one failure ends the turn at the fallback (app/graph.py)
    os.environ.setdefault("HS_CALL_TIMEOUT_S", "20")

MANIFEST = json.loads((ROOT / "fixtures" / "labels" / "manifest.json").read_text())
# Rosa is the demo patient; testers/t01..t05 are the A5 user-test patients (tester code T1..T5 opens its own)
PRACTICE = ["p001", "testers/t02", "testers/t04", "testers/t05"]  # offered on the welcome page without a code
PACKETS = ROOT / "docs" / "hardening" / "tester-packets"  # each tester patient's bottle photos, T1..T5
STICKERS = {  # cabinet-check labels in the caregiver's words, styled like pharmacy auxiliary stickers
    "stopped_still_present": ("Stopped at discharge", "red", ":material/block:"),
    "dose_changed": ("Dose changed", "orange", ":material/swap_vert:"),
    "new_not_filled": ("Not picked up yet", "blue", ":material/local_pharmacy:"),
    "not_on_list": ("Not on the list", "orange", ":material/help:"),
    "duplicate": ("Two of the same", "orange", ":material/content_copy:"),
    "pharmacist_check": ("Ask the pharmacist", "orange", ":material/local_pharmacy:"),
    "ok": ("Matches the plan", "green", ":material/check_circle:"),
}
NAV = {"Bottles": "1  Check bottles", "Today": "2  Today", "Ask": "3  Ask"}  # the order a caregiver goes through
STEPS = {"route": "Reading your message", "emergency_reply": "Emergency: getting the 911 steps", "read_photos": "Reading the labels",
         "check_names": "Checking the drug names", "load_memory": "Remembering this conversation",
         "agent": "Looking things up", "tools": "Looking up the plan and drug labels", "answer": "Writing the answer",
         "output_check": "Safety-checking the answer", "safety_backstop": "Final safety check",
         "fallback_reply": "Using the plan's phone numbers", "save_memory": "Saving notes"}


def slots(when):
    """Plan wording -> Morning / Afternoon / Evening. Rosa's plan names times; Synthea plans say only "twice a day"."""
    w = when.lower()
    out = [s for s, words in (("Morning", ("morning",)), ("Afternoon", ("afternoon",)),
                              ("Evening", ("evening", "bedtime", "dinner", "night"))) if any(x in w for x in words)]
    # ponytail: unnamed times assumed morning (+ evening, + afternoon); a real plan would carry exact times
    return out or (["Morning", "Evening"] if w.startswith("twice") else ["Morning", "Afternoon", "Evening"]
                   if w.startswith("three") else ["Morning"])


def _date(s):
    return datetime.strptime(s, "%A, %B %d, %Y")


def tester_patient(code):
    """T1..T5 -> that tester's patient, else None."""
    code = (code or "").strip().upper()
    return f"testers/t{int(code[1:]):02d}" if re.fullmatch(r"T[1-5]", code) else None


ss = st.session_state
ss.setdefault("session_id", f"ui-{uuid.uuid4().hex[:8]}")
ss.setdefault("chat", [])
ss.setdefault("weights", [])


def new_session():
    for k in ("cab_out", "wrong_out"):
        ss.pop(k, None)
    ss.chat, ss.weights = [], []  # reset, not pop: the rest of this run still reads them (live KeyError, 2026-12-10)
    ss.session_id = f"ui-{uuid.uuid4().hex[:8]}"


def sign_in(patient, tester=""):
    new_session()  # never mix two patients in one session's memory
    ss.patient, ss.tester, ss.page = patient, tester, "Bottles"  # first step: check the bottles


def sign_out():
    new_session()
    for k in ("patient", "tester", "page"):
        ss.pop(k, None)


def use_code():
    patient = tester_patient(ss.get("code_in"))
    if patient:
        sign_in(patient, ss.code_in.strip().upper())
    else:
        ss.code_error = True


# ----------------------------------------------------------------------------------------------- shared
@st.cache_resource(show_spinner="Starting up: loading the drug-label search (about a minute the first time)…")
def warm_up():
    tools._load_index()


# ----------------------------------------------------------------------------------------------- welcome
if "patient" not in ss:
    st.title("HomeStretch")
    st.markdown("Your parent just came home from the hospital after heart failure. HomeStretch helps you get "
                "the first 30 days right.")
    with st.container(border=True):
        st.markdown(":material/medication: **Check the bottles at home** against the discharge list  \n"
                    ":material/today: **Know what to do today:** pills, weight, appointments  \n"
                    ":material/call: **Know when to call for help,** and whom to call")
    with st.container(border=True):
        st.markdown("**Have a tester code?**")
        row = st.container(horizontal=True, vertical_alignment="bottom")
        row.text_input("Tester code", key="code_in", max_chars=4, placeholder="e.g. T3", label_visibility="collapsed",
                       on_change=use_code)
        row.button("Start", type="primary", on_click=use_code)
        if ss.pop("code_error", False):
            st.error("Tester codes are T1 to T5.")
    st.markdown("**Or try it with a practice parent**")
    row = st.container(horizontal=True)
    for pid in PRACTICE:
        p = load_patient(pid)["patient_profile"]
        row.button(f"{p['preferred_name']}, {p['age']}", key=f"try_{pid}", icon=":material/person:",
                   on_click=sign_in, args=(pid,))
    st.caption("Everything here is made up for a class project: please don't type real health information. "
               "Not medical advice. In an emergency, call 911.")
    if PUBLIC:
        warm_up()  # load the search models while the visitor reads
    st.stop()

PATIENT = ss.patient
FIXTURE = load_patient(PATIENT)
PLAN, PROFILE = FIXTURE["care_plan"], FIXTURE["patient_profile"]
SHE, HIM, HER = PROFILE.get("pronouns", "they/them/their").split("/")  # the file's pronouns; never guessed from a name
SHES, S = ("they're", "") if SHE == "they" else (f"{SHE}'s", "s")  # "they're dizzy when they stand up"
CONTACTS = {c["id"]: c for c in PLAN["contacts"]}
TODAY = _date(FIXTURE["today"])
DAY = (TODAY - _date(PROFILE["discharged"])).days + 1

# ----------------------------------------------------------------------------------------------- developer sidebar
model = "deepseek-flash"
if not PUBLIC:
    with st.sidebar:
        st.subheader("Developer")
        model = st.selectbox("Model", ["deepseek-flash", "mock"], help="mock makes no API calls and gives fake replies")
        if model == "mock":
            st.warning("Test mode: replies are fake placeholders.")
        # HS_TOOLS is process-wide, so only the local developer build can switch it
        via = st.segmented_control("Tools", ["local", "mcp"], default="local", required=True,
                                   help="mcp: tools are discovered from the HomeStretch MCP server (start app.mcp_server first)")
        os.environ["HS_TOOLS"] = via
        from app import tool_client
        if via == "mcp":
            try:
                st.success(f"MCP server: {len(tool_client.list_tools())} tools discovered")
            except Exception as e:  # noqa: BLE001
                st.error(f"MCP server not reachable ({type(e).__name__}). Start it, or switch to local.")
        with st.expander("Session memory"):
            st.json(tools.get_session_memory(ss.session_id))


def run(**kw):
    from app import llm
    from app.graph import run_turn
    if PUBLIC and (llm.spent_today() >= DAILY_BUDGET_USD or ss.get("turns", 0) >= MAX_TURNS):
        st.info("This demo has reached its usage limit for now. Please try again later. "
                "In an emergency, call 911.", icon=":material/hourglass_empty:")
        st.stop()
    ss.turns = ss.get("turns", 0) + 1
    t0 = time.monotonic()
    try:
        with st.status("Checking…") as box:
            def step(t):
                label = STEPS.get(t["step"].split()[0], t["step"])
                box.update(label=label + "…")
                box.write(label)
            out = run_turn(ss.session_id, model=model, patient=PATIENT, on_step=step, **kw)
            box.update(label="Checked", state="complete")
    except Exception as e:  # noqa: BLE001  degrade to the plan's phone numbers, never a traceback
        log("error", kw, kind=type(e).__name__, latency_s=round(time.monotonic() - t0, 2))
        st.error("Something went wrong on our side, so this was not checked. Call " + ", or ".join(
            f"{c['name']}: {c['phone']}" for c in PLAN["contacts"]) + ". In an emergency, call 911.",
            icon=":material/error:")
        st.stop()
    f = out["final"]
    log("turn", kw, by=f.get("by"), tier=f.get("red_flag_tier"), steps=[t["step"] for t in out["trace"]],
        calls=len(out["usage"]), cached=sum(bool(u["cached"]) for u in out["usage"]),
        latency_s=round(time.monotonic() - t0, 2), cost_usd=round(sum(u["cost_usd"] for u in out["usage"]), 5))
    return out


def log(event, kw=None, **fields):
    """One JSON line per turn, error or rating on stdout, which Streamlit Cloud keeps in the app's logs (A6
    observability). Sizes only, never the caregiver's words: the logs are not a place for health information."""
    kw = kw or {}
    print(json.dumps({"event": event, "time": datetime.now().isoformat(timespec="seconds"), "session": ss.session_id,
                      "tester": ss.get("tester") or "", "patient": ss.get("patient"),
                      "chars": len(kw.get("message") or ""), "photos": len(kw.get("photos") or []), **fields}), flush=True)


def safe(text):
    """Model output shown as Markdown: drop images and keep only link text, so an injected link or image URL cannot
    carry text out of the page (A5, OWASP LLM05). Streamlit already escapes raw HTML."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"(?m)^\s*\[[^\]]+\]:\s*\S+.*$", "", text)
    text = re.sub(r"\s*—\s*", ", ", text)
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)


TAG = re.compile(r"\[([a-z]+-\d+)\]")
SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def cite(text, doc=lambda i: i):
    """[ref-1][stopped-1] -> (text with superscript numbers, {document: (number, [(id, the sentence that cited it)])}).
    One number per source document (doc maps an id to it): raw tags repeated six times in a row read as clutter
    (persona tests, 2026-12-10), and eight numbers for one discharge plan did too (2026-12-12)."""
    text = re.sub(r"(\[[a-z]+-\d+\])\s+and\s+(?=\[[a-z]+-\d+\])", r"\1", text)  # "[flag-1] and [flag-2]" is one tag
    # "- [flag-1] The old bottle is here." -> "- The old bottle is here [flag-1]." so the number is not lost on the marker
    text = re.sub(r"(?m)^(\s*(?:\d+\.|[-*])\s+)((?:\[[a-z]+-\d+\])+)\s*([^\n]*?)(?=[.!?;:](?:\s|$))", r"\1\3\2", text)
    notes, num = {}, {}
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        for i in dict.fromkeys(TAG.findall(sentence)):
            d = doc(i)
            notes.setdefault(d, (len(notes) + 1, []))[1].append((i, re.sub(r"\s*\[[a-z]+-\d+\]", "", sentence)))
            num[i] = notes[d][0]
    def mark(m):
        if re.search(r"(?:^|\n)\s*(?:\d+\.|[-*])$", text[:m.start()]):  # leads a list item: no number on the marker
            return ""
        return " ".join(str(k).translate(SUP) for k in sorted({num[i] for i in TAG.findall(m.group())}))
    body = re.sub(r"\s*(?:\[[a-z]+-\d+\])+", mark, text)
    body = re.sub(r"(\s+and)+(?=[.,])", "", body)  # "bottle check and bottle check" leaves a dangling "and"
    return body, notes


DAILYMED = "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid="
SET_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
SECTION = {"medications": "medicines", "stopped_medications": "stopped medicines", "instructions": "at home",
           "warning_signs": "warning signs", "appointments": "appointments", "contacts": "phone numbers"}


def best_lines(passage, said):
    """The label sentence that shares the most words with the reply's sentence: the exact line it rests on."""
    words = set(re.findall(r"[a-z]{4,}", tools.expand(said).lower()))  # caregiver words + label terms (hypokalemia)
    sents = [x for x in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", passage)) if x]
    score = {k: len(words & set(re.findall(r"[a-z]{4,}", x.lower()))) for k, x in enumerate(sents)}
    # ponytail: word overlap, not meaning; a reranker per sentence if quotes miss. The full section is one link away.
    return sents[max(score, key=score.get)][:400] if sents else ""


def _lower1(text):
    return text[:1].lower() + text[1:]


def plan_line(it):
    return re.sub(r"\s*\(\b[a-z]+-\d+\b\)", "", _plan_line(it))  # "replaced by metoprolol succinate (med-2)"


def _plan_line(it):
    if "sign" in it:
        return f"{it['sign']}. {it['action']}"
    if "dose" in it:
        return f"{it['name']} {it['dose']}, {it['when']}. {it.get('status', '').capitalize()}"
    if "phone" in it:
        return f"{it['name']}: {it['phone']}, {it.get('hours', '')}"
    if "with" in it:
        return f"{it['with']}, {_lower1(tools.relative_day(it['when'], FIXTURE['today']))}, {it['where']}"
    return it.get("text") or f"{it.get('name', '')}: {it.get('note', '')}"


def _ref(i, out):
    kind, n = i.rsplit("-", 1)
    refs = out.get("references") or []
    return refs[int(n) - 1] if kind in ("ref", "name") and 0 < int(n) <= len(refs) else None


def doc_of(i, out):
    """The document a cited id comes from: one label, the name check, the bottle check, or the discharge plan."""
    r = _ref(i, out)
    if r:
        return "name" if r.get("kind") == "name" else f"label:{r['drug']}"
    return "bottle" if i.startswith("flag-") else "plan"


def source_line(i, said, out):
    """(section, exact line) for one cited id, from the passages the answer actually saw."""
    r = _ref(i, out)
    if r:
        return ("", r["text"]) if r.get("kind") == "name" else \
            (r["section"].replace("_", " ").capitalize(), best_lines(r["text"], said))
    if i.startswith("flag-"):
        diff = (tools.get_session_memory(ss.session_id).get("cabinet_diff") or []) + FIXTURE["cabinet_diff"]
        f = next((x for x in diff if isinstance(x, dict) and x.get("id") == i), {})
        return "", f.get("summary") or f.get("detail") or ""
    for section, items in PLAN.items():
        for it in items:
            if it.get("id") == i:
                return SECTION.get(section, section).capitalize(), plan_line(it)
    return "", ""


@st.dialog("Discharge plan", width="large")
def plan_dialog(cited):
    """The whole plan, cited lines highlighted where they sit: the same sheet the caregiver got at discharge."""
    st.caption(f"Highlighted: the lines this answer used. Discharged {_lower1(tools.relative_day(PROFILE['discharged'], FIXTURE['today']))}.")
    for section, items in PLAN.items():
        st.markdown(f"**{SECTION.get(section, section).capitalize()}**")
        st.markdown("\n".join(f"- :orange-background[**{plan_line(it)}**]" if it.get("id") in cited else f"- {plan_line(it)}"
                              for it in items))


def show_sources(notes, out, key):
    if not notes:
        return
    titles = {"plan": f"{HER.capitalize()} discharge plan", "bottle": "Your bottle check", "name": "Drug name check (RxNorm)"}
    with st.expander(f"Where this comes from ({len(notes)})", icon=":material/menu_book:"):
        for d, (n, cited) in notes.items():
            st.markdown(f"**{n}. {titles.get(d) or 'FDA drug label: ' + d.split(':', 1)[1]}**")
            lines = dict.fromkeys(source_line(i, said, out) for i, said in cited)  # the same sentence often sits in two sections
            st.markdown("\n".join(f"- {f'**{sec}:** ' if sec else ''}{safe(line)}" for sec, line in lines if line))
            if d == "plan":
                if st.button(f"Open {HER} discharge plan", key=f"plan_{key}_{n}", icon=":material/description:", type="tertiary"):
                    plan_dialog({i for i, _ in cited})
            elif d.startswith("label:"):
                r = next(_ref(i, out) for i, _ in cited)
                if SET_ID.fullmatch(r.get("set_id", "")):
                    st.markdown(f"[Read the full label on DailyMed]({DAILYMED + r['set_id']})")


def plain(detail):
    """Flag detail for a caregiver: cab-3 -> photo 3 (bottles are numbered in upload order); other ids dropped."""
    detail = re.sub(r"\bcab-(\d+)\b", r"photo \1", str(detail or ""))
    return safe(re.sub(r"\s*\[?\b(?:med|stopped|ref|flag|name)-\d+\b\]?", "", detail))


def unique_flags(flags):
    """One card per problem: a duplicate pair is flagged once per bottle, with the same plan item."""
    seen, out = set(), []
    for x in flags:
        k = (x.get("label"), x.get("plan_ref") or x.get("cabinet_ref") or x.get("detail"))
        if k not in seen:
            seen.add(k)
            out.append(x)
    return out


def sticker_cards(flags):
    for x in flags:
        text, color, icon = STICKERS.get(x.get("label"), (str(x.get("label")), "gray", ":material/info:"))
        with st.container(border=True):
            st.badge(text, icon=icon, color=color)
            st.write(plain(x.get("detail")))


def typed(text):
    for word in re.split(r"(\s+)", text):
        yield word
        time.sleep(0.015)


def show_reply(out, stream=False):
    f = out["final"]
    tier = f.get("red_flag_tier")
    text, notes = cite(safe(f.get("reply") or "_(no reply)_"), lambda i: doc_of(i, out))
    if tier == 3:
        st.error(re.sub(r"^\W*call 911 now[.!]?\s*", "", text, flags=re.I) or f"Stay with {HIM} until help arrives.",
                 title="Call 911 now", icon=":material/emergency:")
        st.link_button("Call 911", "tel:911", type="primary", icon=":material/call:", width="stretch")
    elif tier in (1, 2):
        st.warning(text, icon=":material/call:")
    elif stream:
        st.write_stream(typed(text))
    else:
        st.markdown(text)
    key = hashlib.md5((ss.session_id + (f.get("reply") or "")).encode()).hexdigest()[:10]
    show_sources(notes, out, key)
    flags = unique_flags([x for x in f.get("flags") or [] if isinstance(x, dict)])
    if flags:
        ok = [x for x in flags if x.get("label") == "ok"]
        if ok:
            with st.expander(f"{len(ok)} bottle{'s' if len(ok) > 1 else ''} match the plan", icon=":material/check_circle:"):
                for x in ok:
                    st.markdown(f"- {plain(x.get('detail'))}")
    feedback(out)


FEEDBACK = tools.SESSIONS / "feedback.jsonl"  # runtime data, git-ignored with app/sessions/
SURVEY = tools.SESSIONS / "survey.jsonl"


def _save_feedback(key, f, run_id=None):
    """Append the reply's current rating; the analysis keeps the last line per key."""
    FEEDBACK.parent.mkdir(exist_ok=True)
    row = {"key": key, "time": datetime.now().isoformat(timespec="seconds"), "tester": ss.get("tester") or "",
           "session": ss.session_id, "thumbs": {0: "down", 1: "up"}.get(ss.get(f"fb_{key}")),
           "comment": "", "tier": f.get("red_flag_tier"), "by": f.get("by"), "reply": f.get("reply")}
    with open(FEEDBACK, "a") as fh:
        fh.write(json.dumps(row) + "\n")
    log("rating", thumbs=row["thumbs"], tier=row["tier"], by=row["by"])
    if run_id and row["thumbs"] and os.environ.get("LANGSMITH_TRACING") == "true":
        try:  # the rating on the turn's trace; a LangSmith outage must never break the app
            from langsmith import Client
            Client().create_feedback(run_id, key="thumbs", score=int(row["thumbs"] == "up"))
        except Exception as e:  # noqa: BLE001
            log("langsmith_error", kind=type(e).__name__)


def feedback(out):
    f = out["final"]
    key = hashlib.md5((ss.session_id + (f.get("reply") or "")).encode()).hexdigest()[:10]
    st.feedback("thumbs", key=f"fb_{key}", on_change=_save_feedback, args=(key, f, out.get("run_id")))


def survey():
    """The four A5 questions and one comment, once per session, instead of a comment box under every answer."""
    with st.form("survey", border=False, clear_on_submit=True):
        st.markdown("**How was it?** 1 = not at all, 5 = very")
        scores = {q: st.segmented_control(q, [1, 2, 3, 4, 5], key=f"sv_{q}")
                  for q in ("Easy to use", "Trust the answers", "Clear answers", "Would use it")}
        note = st.text_area("What was most confusing?", max_chars=MAX_CHARS)
        if st.form_submit_button("Send", type="primary"):
            SURVEY.parent.mkdir(exist_ok=True)
            with open(SURVEY, "a") as fh:
                fh.write(json.dumps({"time": datetime.now().isoformat(timespec="seconds"), "tester": ss.get("tester") or "",
                                     "session": ss.session_id, "patient": PATIENT, **scores, "comment": note}) + "\n")
            log("survey", **scores, comment_chars=len(note or ""))
            st.success("Thank you!")


def open_items():
    diff = tools.get_session_memory(ss.session_id).get("cabinet_diff") or []
    return unique_flags([x for x in diff if isinstance(x, dict) and x.get("label") != "ok"])


# ----------------------------------------------------------------------------------------------- header
if PUBLIC:
    warm_up()
top = st.container(horizontal=True, vertical_alignment="center")
top.title(f"Caring for {PROFILE['preferred_name']}", width="stretch")
with top.popover("Feedback", icon=":material/rate_review:"):
    survey()
top.button("Switch", icon=":material/logout:", type="tertiary", on_click=sign_out, help="Choose another parent")
st.progress(min(DAY, 30) / 30, text=f"Day {DAY} of 30 at home. Today is {TODAY:%A, %B} {TODAY.day}.")
ss.setdefault("page", "Today")
page = st.segmented_control("Section", list(NAV), format_func=NAV.get, required=True, width="stretch",
                            label_visibility="collapsed", key="page")


# white cards on the grey page, and the call zones tinted like the paper zone sheet (colors from .streamlit/config.toml)
st.html("""<style>
[class*="st-key-card"] {background: #FFFFFF;}
.st-key-zone3 {background: #FBECEB; border-color: #E9B8B4 !important;}
.st-key-zone2 {background: #FBF2E4; border-color: #EBCD9F !important;}
.st-key-zone1 {background: #E9F1F1; border-color: #BCD3D2 !important;}
.st-key-zone3 a[kind="primary"], .st-key-zone3 [data-testid="stBaseLinkButton-primary"] {background: #B3261E; border-color: #B3261E;}
</style>""")


def card(title, icon, key=None):
    box = st.container(border=True, key=f"card_{key or icon}")
    box.subheader(f":material/{icon}: {title}")
    return box


def call_button(where, c, **kw):  # numbers from the plan, never from model text
    where.link_button(f"Call {c['name']}, {c['phone']}", "tel:" + re.sub(r"\D", "", c["phone"]),
                      icon=":material/call:", width="stretch", **kw)

# ----------------------------------------------------------------------------------------------- today
if page == "Today":
    with card("Something feels wrong?", "stethoscope", key="wrong"):
        with st.form("wrong_form", clear_on_submit=True, border=False):
            said = st.text_input("Describe what you're seeing", key="said", max_chars=MAX_CHARS, placeholder=f"{SHES.capitalize()} dizzy when {SHE} stand{S} up",
                                 label_visibility="collapsed")
            if st.form_submit_button("Check this now", type="primary", icon=":material/stethoscope:", width="stretch") and said:
                ss.wrong_out = run(message=said)
                ss.chat += [{"role": "user", "text": said}, {"role": "assistant", "out": ss.wrong_out}]
        if "wrong_out" in ss:
            show_reply(ss.wrong_out)

    items = open_items()
    if items:
        with card("To sort out", "checklist"):
            sticker_cards(items)

    with card("Medicines today", "medication"):
        for slot in ("Morning", "Afternoon", "Evening"):
            due = [m for m in PLAN["medications"] if slot in slots(m["when"])]
            if not due:
                continue
            st.markdown(f"**{slot}**")
            for m in due:
                st.checkbox(f"{m['plain_name'].capitalize()} ({m['name']} {m['dose'].replace(' milligrams', ' mg')})",
                            key=f"given_{slot}_{m['id']}")
                if (m.get("status") or "unchanged") != "unchanged":  # "unchanged" contains "changed"
                    st.caption(f":orange[{m['status'].capitalize()}]")

    with card("Morning weight", "scale"):
        st.caption("After the bathroom, before breakfast. Up 3 lb in a day or 5 lb in a week: call the clinic.")
        c = st.container(horizontal=True, vertical_alignment="bottom")
        w = c.number_input("Weight (lb)", min_value=60.0, max_value=400.0, value=None, step=0.5, placeholder="e.g. 182")
        if c.button("Log", icon=":material/scale:") and w:
            ss.weights.append(w)
        if ss.weights:
            last = ss.weights[-1]
            if len(ss.weights) > 1 and last - ss.weights[-2] >= 3:
                clinic = CONTACTS["contact-1"]
                st.warning(f"Up {last - ss.weights[-2]:.1f} lb since the last entry. Call {clinic['name']} today: {clinic['phone']}.",
                           icon=":material/call:")
            else:
                st.caption(f"Logged {last:.1f} lb.")

    appt = PLAN["appointments"][0]
    with card("Next appointment", "event"):
        st.markdown(f"**{tools.relative_day(appt['when'], FIXTURE['today'])}**  \n{appt['with']}, {appt['where']}")

    # the heart-failure zone sheet from discharge: worst signs first, each zone with its own call button
    with card("Who to call", "call"):
        for tier, color, head, icon in ((3, "red", "Call 911 now", "emergency"), (2, "orange", "Get help now", "local_hospital"),
                                        (1, "blue", "Call the clinic today", "call")):
            signs = [w_ for w_ in PLAN["warning_signs"] if w_["tier"] == tier]
            if not signs:
                continue
            with st.container(border=True, key=f"zone{tier}"):
                st.markdown(f"#### :{color}[:material/{icon}: {head}]")
                st.markdown("\n".join(f"- {w_['sign']}" for w_ in signs))
                if tier == 3:
                    st.link_button("Call 911", "tel:911", type="primary", icon=":material/call:", width="stretch")
                else:
                    for cid in ("contact-1", "contact-3") if tier == 2 else ("contact-1",):
                        if cid in CONTACTS:
                            call_button(st, CONTACTS[cid])
                            st.caption(CONTACTS[cid].get("hours", ""))
        if "contact-2" in CONTACTS:
            st.markdown("**Questions about the bottles**")
            call_button(st, CONTACTS["contact-2"], type="tertiary")

# ----------------------------------------------------------------------------------------------- ask
elif page == "Ask":
    st.caption(f"Ask about {HER} medicines, {HER} plan, or how {SHES} feeling. Answers come only from {HER} "
               "discharge plan and the official drug labels.")
    starters = [f"Does the water pill make {HIM} lose potassium?", f"Can {SHE} take Advil for {HER} knee?",
                "What should I ask the pharmacy about the bottles?"]
    def _use_starter():  # callbacks may reset a widget; code after it in the same run may not
        ss.pending, ss.starter = ss.starter, None

    st.pills("Try", starters, label_visibility="collapsed", key="starter", on_change=_use_starter)
    for m in ss.chat:
        with st.chat_message(m["role"], avatar=":material/person:" if m["role"] == "user" else ":material/home_health:"):
            if m["role"] == "assistant":
                show_reply(m["out"])
            else:
                st.markdown(m["text"])
    msg = st.chat_input(f"Ask a question about {HER} care", max_chars=MAX_CHARS) or ss.pop("pending", None)
    if msg:
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(msg)
        with st.chat_message("assistant", avatar=":material/home_health:"):
            out = run(message=msg)
            show_reply(out, stream=True)
        ss.chat += [{"role": "user", "text": msg}, {"role": "assistant", "out": out}]

# ----------------------------------------------------------------------------------------------- bottles
else:
    if "cab_out" in ss:  # results first; the upload controls fold away
        show_reply(ss.cab_out)
        st.button(f"Next: {HER} plan for today", type="primary", icon=":material/arrow_forward:", width="stretch",
                  on_click=lambda: ss.update(page="Today"))
        inputs = st.expander("Check other bottles", icon=":material/photo_camera:")
    else:
        st.subheader(f"First, check {HER} bottles")
        st.caption(f"Photograph every medicine bottle at home. HomeStretch reads each label and compares the bottles "
                   f"with {HER} discharge list, so nothing stopped, doubled or missing slips through.")
        inputs = st.container()
    with inputs:
        photo = st.camera_input("Photograph a bottle label", key="cam") if st.toggle("Use the camera", key="use_cam") else None
        uploads = st.file_uploader("Upload label photos", type=["png", "jpg", "jpeg"], accept_multiple_files=True)
        files = [(u.name, u.getvalue()) for u in uploads or []] + ([("camera.jpg", photo.getvalue())] if photo else [])
        choices, picked = {}, []
        if PATIENT == "p001":  # Rosa's sample labels
            with st.expander("No photos? Use sample labels", icon=":material/photo_library:"):
                choices = {f"{lab['truth']['name']} {lab['truth']['strength']}, {lab['truth']['directions']}": lab["path"]
                           for lab in MANIFEST["labels"] if lab["style"] == "clean"}
                picked = st.multiselect("Sample label photos (synthetic)", list(choices))
                if picked:
                    st.image([str(ROOT / choices[p]) for p in picked], width=150, caption=picked)
        else:  # tester patients: the bottle photos from their packet
            packet = sorted((PACKETS / f"T{PATIENT[-1]}" / "bottle-photos").glob("*.png"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0))
            if packet and st.toggle(f"No photos? Use the {len(packet)} sample photos of {HER} bottles", key="use_packet"):
                st.image([str(p) for p in packet], width=90)
                files += [(p.name, p.read_bytes()) for p in packet]
        if len(files) > MAX_PHOTOS:
            st.warning(f"Up to {MAX_PHOTOS} photos at a time: checking the first {MAX_PHOTOS}.")
            files = files[:MAX_PHOTOS]
        if st.button("Check these bottles", type="primary", icon=":material/fact_check:", width="stretch",
                     disabled=not (picked or files)):
            paths = [choices[p] for p in picked]
            up_dir = tools.SESSIONS / "uploads" / ss.session_id
            for i, (name, data) in enumerate(files):
                up_dir.mkdir(parents=True, exist_ok=True)
                dest = up_dir / (Path(name).name or f"camera-{i}.jpg")
                dest.write_bytes(data)
                paths.append(str(dest.relative_to(ROOT)))
            ss.cab_out = run(photos=paths)
            st.rerun()  # redraw with the results on top
