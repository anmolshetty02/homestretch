"""Where an answer comes from: numbered sources and the exact line behind each one. Shared by the Streamlit app
(app/ui.py) and the website (api/core.py), so both show the same numbers and the same lines."""
import re

from app import tools

TAG = re.compile(r"\[([a-z]+-\d+)\]")
SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
DAILYMED = "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid="
SET_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
SECTION = {"medications": "medicines", "stopped_medications": "stopped medicines", "instructions": "at home",
           "warning_signs": "warning signs", "appointments": "appointments", "contacts": "phone numbers"}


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


def best_lines(passage, said):
    """The label sentence that shares the most words with the reply's sentence: the exact line it rests on."""
    words = set(re.findall(r"[a-z]{4,}", tools.expand(said).lower()))  # caregiver words + label terms (hypokalemia)
    sents = [x for x in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", passage)) if x]
    score = {k: len(words & set(re.findall(r"[a-z]{4,}", x.lower()))) for k, x in enumerate(sents)}
    # ponytail: word overlap, not meaning; a reranker per sentence if quotes miss. The full section is one link away.
    return sents[max(score, key=score.get)][:400] if sents else ""


def _lower1(text):
    return text[:1].lower() + text[1:]


def plan_line(it, today):
    """One plan item as the caregiver reads it on the sheet. today is the fixture's "today" (for "in 3 days")."""
    if "sign" in it:
        line = f"{it['sign']}. {it['action']}"
    elif "dose" in it:
        line = f"{it['name']} {it['dose']}, {it['when']}. {it.get('status', '').capitalize()}"
    elif "phone" in it:
        line = f"{it['name']}: {it['phone']}, {it.get('hours', '')}"
    elif "with" in it:
        line = f"{it['with']}, {_lower1(tools.relative_day(it['when'], today))}, {it['where']}"
    else:
        line = it.get("text") or f"{it.get('name', '')}: {it.get('note', '')}"
    return re.sub(r"\s*\(\b[a-z]+-\d+\b\)", "", line).strip(" ,.") + "."  # "replaced by metoprolol succinate (med-2)"


def ref_of(i, refs):
    kind, n = i.rsplit("-", 1)
    return refs[int(n) - 1] if kind in ("ref", "name") and 0 < int(n) <= len(refs or []) else None


def doc_of(i, refs):
    """The document a cited id comes from: one label, the name check, the bottle check, or the discharge plan."""
    r = ref_of(i, refs)
    if r:
        return "name" if r.get("kind") == "name" else f"label:{r['drug']}"
    return "bottle" if i.startswith("flag-") else "plan"


def source_line(i, said, refs, plan, diff, today):
    """(section, exact line) for one cited id, from the passages the answer actually saw."""
    r = ref_of(i, refs)
    if r:
        return ("", r["text"]) if r.get("kind") == "name" else \
            (r["section"].replace("_", " ").capitalize(), best_lines(r["text"], said))
    if i.startswith("flag-"):
        f = next((x for x in diff or [] if isinstance(x, dict) and x.get("id") == i), {})
        return "", f.get("summary") or f.get("detail") or ""
    for section, items in plan.items():
        for it in items:
            if it.get("id") == i:
                return SECTION.get(section, section).capitalize(), plan_line(it, today)
    return "", ""
