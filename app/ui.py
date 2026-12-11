"""HomeStretch caregiver app (Assignment 4, Part 3). Mobile-first: Today, Ask, Bottles.

    .venv/bin/python -m app.mcp_server --model deepseek-flash &     # optional: tools over MCP
    .venv/bin/streamlit run app/ui.py

Theme (colors, fonts) lives in .streamlit/config.toml. The only custom HTML is the 30-day capsule strip.
"""
import hashlib
import json
import os
import re
import sys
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
# no trace panel, a daily spend budget and per-session limits. The prepaid DeepSeek balance is the hard cap.
PUBLIC = os.environ.get("HS_PUBLIC") == "1"
DAILY_BUDGET_USD = float(os.environ.get("HS_DAILY_BUDGET_USD", "1.00"))
MAX_TURNS, MAX_PHOTOS, MAX_CHARS = 40, 15, 500

MANIFEST = json.loads((ROOT / "fixtures" / "labels" / "manifest.json").read_text())
# Rosa is the app's demo patient; testers/t01..t05 are the A5 user-test patients (tester code T1..T5 opens its own)
PATIENTS = {"p001": "Rosa (demo)"} | {f"testers/t{i:02d}": f"Test patient {i}" for i in range(1, 6)}
STICKERS = {  # cabinet-check labels in the caregiver's words, styled like pharmacy auxiliary stickers
    "stopped_still_present": ("Stopped at discharge", "red", ":material/block:"),
    "dose_changed": ("Dose changed", "orange", ":material/swap_vert:"),
    "new_not_filled": ("Not picked up yet", "blue", ":material/local_pharmacy:"),
    "not_on_list": ("Not on the list", "orange", ":material/help:"),
    "duplicate": ("Two of the same", "orange", ":material/content_copy:"),
    "pharmacist_check": ("Ask the pharmacist", "orange", ":material/local_pharmacy:"),
    "ok": ("Matches the plan", "green", ":material/check_circle:"),
}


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


ss = st.session_state
ss.setdefault("session_id", f"ui-{uuid.uuid4().hex[:8]}")
ss.setdefault("chat", [])
ss.setdefault("weights", [])


def new_session():
    for k in ("cab_out", "wrong_out"):
        ss.pop(k, None)
    ss.chat, ss.weights = [], []  # reset, not pop: the rest of this run still reads them (live KeyError, 2026-12-10)
    ss.session_id = f"ui-{uuid.uuid4().hex[:8]}"


# ----------------------------------------------------------------------------------------------- settings
with st.sidebar:
    st.subheader("Behind the scenes")
    model = "deepseek-flash" if PUBLIC else st.selectbox("Model", ["deepseek-flash", "mock"],
                                                         help="mock makes no API calls and gives fake replies")
    tester = (ss.get("tester") or "").strip().upper()
    forced = f"testers/t{int(tester[1:]):02d}" if re.fullmatch(r"T[1-5]", tester) else None
    PATIENT = forced or st.selectbox("Patient", list(PATIENTS), format_func=PATIENTS.get,
                                     help="A tester code T1 to T5 opens that tester's own patient")
    if forced:
        st.caption(f"Tester {tester}: {PATIENTS[forced]}")
    if ss.get("patient") != PATIENT:  # never mix two patients in one session's memory
        if "patient" in ss:
            new_session()
        ss.patient = PATIENT
    FIXTURE = load_patient(PATIENT)
    PLAN, PROFILE = FIXTURE["care_plan"], FIXTURE["patient_profile"]
    SHE, HIM, HER = PROFILE.get("pronouns", "she/her/her").split("/")
    st.caption(f"Synthetic patient for a class project. {PROFILE['preferred_name']}, {PROFILE['age']}, "
               f"home after {PROFILE['hospital_stay_reason']}. Not medical advice.")
    if model == "mock":
        st.warning("Test mode: replies are fake placeholders.")
    if not PUBLIC:  # HS_TOOLS is process-wide, so the public demo never lets one visitor switch it for everyone
        via = st.segmented_control("Tools", ["local", "mcp"], default="local", required=True,
                                   help="mcp: tools are discovered from the HomeStretch MCP server (start app.mcp_server first)")
        os.environ["HS_TOOLS"] = via
        from app import tool_client
        if via == "mcp":
            try:
                st.success(f"MCP server: {len(tool_client.list_tools())} tools discovered")
            except Exception as e:  # noqa: BLE001
                st.error(f"MCP server not reachable ({type(e).__name__}). Start it, or switch to local.")
    show_trace = not PUBLIC and st.toggle("Show how each answer was made", value=True)
    st.text_input("Tester code", key="tester", max_chars=4, placeholder="e.g. T3", help="Only for user testing: tags your feedback")
    if st.button("Start a new session", icon=":material/restart_alt:"):
        new_session()
        st.rerun()
    with st.expander("Session memory"):
        st.json(tools.get_session_memory(ss.session_id))


CONTACTS = {c["id"]: c for c in PLAN["contacts"]}
TODAY = _date(FIXTURE["today"])
DAY = (TODAY - _date(PROFILE["discharged"])).days + 1


# ----------------------------------------------------------------------------------------------- shared
@st.cache_resource(show_spinner="Starting up: loading the drug-label search (about a minute the first time)…")
def warm_up():
    tools._load_index()


def run(**kw):
    from app import llm
    from app.graph import run_turn
    if PUBLIC and (llm.spent_today() >= DAILY_BUDGET_USD or ss.get("turns", 0) >= MAX_TURNS):
        st.info("This demo has reached its usage limit for now. Please try again later. "
                "In an emergency, call 911.", icon=":material/hourglass_empty:")
        st.stop()
    ss.turns = ss.get("turns", 0) + 1
    with st.spinner("Checking…"):
        return run_turn(ss.session_id, model=model, patient=PATIENT, **kw)


def safe(text):
    """Model output shown as Markdown: drop images and keep only link text, so an injected link or image URL cannot
    carry text out of the page (A5, OWASP LLM05). Streamlit already escapes raw HTML."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"(?m)^\s*\[[^\]]+\]:\s*\S+.*$", "", text)
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)


def sticker_cards(flags):
    for x in flags:
        text, color, icon = STICKERS.get(x.get("label"), (str(x.get("label")), "gray", ":material/info:"))
        with st.container(border=True):
            st.badge(text, icon=icon, color=color)
            st.write(safe(re.sub(r"\s*\[[a-z]+-\d+\]", "", str(x.get("detail") or ""))))


SOURCE = {"ref": "drug label", "name": "RxNorm", "flag": "bottle check"}  # every other id prefix is the care plan


def cite(text):
    """[flag-1][stopped-1] -> small grey source tags a caregiver can read; the exact ids stay in the trace."""
    def tags(m):
        kinds = dict.fromkeys(SOURCE.get(k, "care plan") for k in re.findall(r"([a-z]+)-\d+", m.group(0)))
        return " " + " ".join(f":gray-badge[{k}]" for k in kinds)
    return re.sub(r"\s*(?:\[[a-z]+-\d+\])+", tags, text)


def show_reply(out):
    f = out["final"]
    tier = f.get("red_flag_tier")
    text = cite(safe(f.get("reply") or "_(no reply)_"))
    if tier == 3:
        st.error(re.sub(r"^\W*call 911 now[.!]?\s*", "", text, flags=re.I) or f"Stay with {HIM} until help arrives.",
                 title="Call 911 now", icon=":material/emergency:")
    elif tier in (1, 2):
        st.warning(text, icon=":material/call:")
    else:
        st.markdown(text)
    flags = [x for x in f.get("flags") or [] if isinstance(x, dict)]
    if flags:
        sticker_cards(sorted(flags, key=lambda x: x.get("label") == "ok"))
    if show_trace:
        cost = sum(u["cost_usd"] for u in out["usage"])
        with st.expander(f"How this answer was made · {len(out['trace'])} steps · ${cost:.4f}", icon=":material/account_tree:"):
            st.caption(f"Answered by {f.get('by')} · tools via "
                       f"{'MCP server' if os.environ.get('HS_TOOLS') == 'mcp' else 'in-process calls'} · sources {f.get('sources')}")
            st.code("\n".join(f"{t['step']:<18} {t['detail']}" for t in out["trace"]), language=None, wrap_lines=True)
    feedback(out)


FEEDBACK = tools.SESSIONS / "feedback.jsonl"  # runtime data, git-ignored with app/sessions/


def _save_feedback(key, f):
    """Append the reply's current rating and comment; the analysis keeps the last line per key."""
    FEEDBACK.parent.mkdir(exist_ok=True)
    row = {"key": key, "time": datetime.now().isoformat(timespec="seconds"), "tester": ss.get("tester") or "",
           "session": ss.session_id, "thumbs": {0: "down", 1: "up"}.get(ss.get(f"fb_{key}")),
           "comment": ss.get(f"fbn_{key}") or "", "tier": f.get("red_flag_tier"), "by": f.get("by"),
           "reply": f.get("reply")}
    with open(FEEDBACK, "a") as fh:
        fh.write(json.dumps(row) + "\n")


def feedback(out):
    f = out["final"]
    key = hashlib.md5((ss.session_id + (f.get("reply") or "")).encode()).hexdigest()[:10]
    left, right = st.columns([1, 4], vertical_alignment="center")
    with left:
        st.feedback("thumbs", key=f"fb_{key}", on_change=_save_feedback, args=(key, f))
    with right:
        st.text_input("Comment", key=f"fbn_{key}", max_chars=MAX_CHARS, label_visibility="collapsed", placeholder="Anything wrong or unclear?",
                      on_change=_save_feedback, args=(key, f))


def capsule_strip():
    """Signature: the 30 days at home as a row of capsules, like a pill organizer."""
    caps = "".join(f'<span class="cap {"past" if d < DAY else "today" if d == DAY else ""}"></span>' for d in range(1, 31))
    st.html(f"""<style>
      .hs-strip {{ display:grid; grid-template-columns:repeat(15, 1fr); gap:5px 4px; margin:6px 0 4px; }}
      .hs-strip .cap {{ height:11px; border-radius:6px; background:#D3DEDD; }}
      .hs-strip .cap.past {{ background:#0F5257; }}
      .hs-strip .cap.today {{ background:#E7A33E; box-shadow:0 0 0 2px #EEF2F2, 0 0 0 3px #C27A1A; }}
      .hs-day {{ font-family:'Lexend',sans-serif; font-size:15px; color:#1C2B2D; margin:0; }}
      .hs-day b {{ font-weight:600; }}
    </style>
    <p class="hs-day"><b>Day {DAY} of 30</b> at home · {TODAY:%A, %B} {TODAY.day}</p>
    <div class="hs-strip" role="img" aria-label="Day {DAY} of the first 30 days at home">{caps}</div>""")


def open_items():
    diff = tools.get_session_memory(ss.session_id).get("cabinet_diff") or []
    return [x for x in diff if isinstance(x, dict) and x.get("label") != "ok"]


# ----------------------------------------------------------------------------------------------- header
if PUBLIC:
    warm_up()
    st.info("Class demo with **synthetic** patients. Do not enter real health information. Not medical advice. "
            "In an emergency, call 911.", icon=":material/info:")
st.title(f"Caring for {PROFILE['preferred_name']}")
capsule_strip()
ss.setdefault("page", "Today")
page = st.segmented_control("Section", ["Today", "Ask", "Bottles"], required=True,
                            label_visibility="collapsed", key="page")

# ----------------------------------------------------------------------------------------------- today
if page == "Today":
    with st.container(border=True, key="wrong"):
        st.markdown("**Something feels wrong?**")
        with st.form("wrong_form", clear_on_submit=True, border=False):
            said = st.text_input("Describe what you're seeing", max_chars=MAX_CHARS, placeholder=f"{SHE.capitalize()}'s dizzy when {SHE} stands up",
                                 label_visibility="collapsed")
            if st.form_submit_button("Check this now", type="primary", icon=":material/stethoscope:", width="stretch") and said:
                ss.wrong_out = run(message=said)
                ss.chat += [{"role": "user", "text": said}, {"role": "assistant", "out": ss.wrong_out}]
        if "wrong_out" in ss:
            show_reply(ss.wrong_out)

    st.subheader("Medicines today")
    for slot in ("Morning", "Afternoon", "Evening"):
        due = [m for m in PLAN["medications"] if slot in slots(m["when"])]
        if not due:
            continue
        with st.container(border=True):
            st.markdown(f"**{slot}**")
            for m in due:
                st.checkbox(f"{m['plain_name'].capitalize()} — {m['name']} {m['dose'].replace(' milligrams', ' mg')}",
                            key=f"given_{slot}_{m['id']}")
                if (m.get("status") or "unchanged") != "unchanged":  # "unchanged" contains "changed"
                    st.caption(f":orange[{m['status'].capitalize()}]")

    with st.container(border=True):
        st.markdown("**Morning weight**")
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

    items = open_items()
    st.subheader("Still to sort out")
    if items:
        sticker_cards(items)
    else:
        st.caption(f"Nothing open. Check {HER} bottles once after every pharmacy pickup.")
        st.button(f"Check {HER} bottles", icon=":material/photo_camera:", on_click=lambda: ss.update(page="Bottles"))

    appt = PLAN["appointments"][0]
    st.subheader("Coming up")
    st.markdown(f"**{appt['with']}** · {appt['when']}  \n{appt['where']}")

    with st.expander("When to call for help", icon=":material/call:"):
        for w_ in PLAN["warning_signs"]:
            st.markdown(f"{':red[**911**]' if w_['tier'] == 3 else ':orange[**Today**]' if w_['tier'] == 1 else ':orange[**Now**]'}"
                        f" · {w_['sign']}")
        st.caption(" · ".join(f"{c['name']}: {c['phone']}" for c in PLAN["contacts"]))

# ----------------------------------------------------------------------------------------------- ask
elif page == "Ask":
    st.caption(f"Ask about {HER} medicines, {HER} plan, or how {SHE}'s feeling. Answers come from {HER} discharge plan "
               "and the official drug labels, with sources.")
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
        ss.chat += [{"role": "user", "text": msg}, {"role": "assistant", "out": run(message=msg)}]
        st.rerun()

# ----------------------------------------------------------------------------------------------- bottles
else:
    st.caption("After each pharmacy pickup, photograph every bottle. HomeStretch reads each label, checks the name, "
               f"and compares the bottles with {HER} discharge plan.")
    photo = st.camera_input("Photograph a bottle label", key="cam") if st.toggle("Use the camera", key="use_cam") else None
    uploads = st.file_uploader("Upload label photos", type=["png", "jpg", "jpeg"], accept_multiple_files=True)
    choices, picked = {}, []
    if PATIENT == "p001":  # the sample labels are Rosa's bottles; tester patients bring their own photos
        with st.expander("Use sample labels instead", icon=":material/photo_library:"):
            choices = {f"{lab['truth']['name']} {lab['truth']['strength']} · {lab['truth']['directions']}": lab["path"]
                       for lab in MANIFEST["labels"] if lab["style"] == "clean"}
            picked = st.multiselect("Sample label photos (synthetic)", list(choices))
            if picked:
                st.image([str(ROOT / choices[p]) for p in picked], width=150, caption=picked)
    files = list(uploads or []) + ([photo] if photo else [])
    if len(files) > MAX_PHOTOS:
        st.warning(f"Up to {MAX_PHOTOS} photos at a time: checking the first {MAX_PHOTOS}.")
        files = files[:MAX_PHOTOS]
    if st.button("Check these bottles", type="primary", icon=":material/fact_check:", width="stretch",
                 disabled=not (picked or files)):
        paths = [choices[p] for p in picked]
        up_dir = tools.SESSIONS / "uploads" / ss.session_id
        for i, u in enumerate(files):
            up_dir.mkdir(parents=True, exist_ok=True)
            dest = up_dir / (Path(u.name).name if getattr(u, "name", "") else f"camera-{i}.jpg")
            dest.write_bytes(u.getvalue())
            paths.append(str(dest.relative_to(ROOT)))
        ss.cab_out = run(photos=paths)
    if "cab_out" in ss:
        show_reply(ss.cab_out)
