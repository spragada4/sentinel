"""Earnings-call analysis with segmentation.
Handles the common web-scrape layout: a 'Company Participants' roster, then speaker
names alone on a line followed by their remarks. Segments: prepared remarks vs Q&A,
management vs analysts, per speaker, plus hedging/confidence language and guidance tone."""
import re
from collections import defaultdict
from .sentiment import score_long, score_texts

HEDGE = ["uncertain", "headwind", "challeng", "cautious", "visibility", "softness", "pressure",
         "volatil", "depends", "difficult", "slowdown", "macro", "risk", "delay", "hope"]
CONF = ["record", "strong", "accelerat", "momentum", "raised", "exceed", "confident",
        "robust", "outperform", "ahead of", "growth", "ramp"]

# Where the call moves from prepared remarks to questions
QA_START = re.compile(
    r"first question (?:is|comes)|questions? from (?:\S+\.com|our (?:investors|shareholders))"
    r"|go to questions|open (?:it|the call|the line) up for questions|take (?:your|our) first question", re.I)
NOT_HEADERS = {"yes", "no", "great", "okay", "sure", "thanks", "right", "absolutely",
               "correct", "exactly", "sorry", "thank you", "good", "fantastic"}


def parse_roster(lines):
    """Finds 'Company Participants' and parses 'Name - Role, Company' / '- Role, Company'.
    Returns (people, index_of_line_after_roster)."""
    start = None
    for i, l in enumerate(lines):
        if "participants" in l.lower() and len(l) < 60:
            start = i + 1
            break
    if start is None:
        return [], 0
    j = start
    while j < len(lines) and not lines[j].strip():
        j += 1
    people = []
    while j < len(lines) and lines[j].strip():
        raw = lines[j].strip()
        if raw.startswith("-"):
            name, rest = None, raw.lstrip("-").strip()
        elif " - " in raw:
            name, rest = [x.strip() for x in raw.split(" - ", 1)]
        else:
            break
        role, company = (rest.rsplit(",", 1) + [""])[:2] if "," in rest else (rest, "")
        people.append({"name": name, "role": role.strip(), "company": company.strip()})
        j += 1
    return people, j


def _looks_like_header(s):
    words = s.split()
    return (1 <= len(words) <= 4 and len(s) <= 35 and s[-1] not in ".?!,;:" and
            all(w[0].isupper() for w in words) and not any(c.isdigit() for c in s) and
            s.lower() not in NOT_HEADERS)


def parse_turns(lines, names, qa_idx):
    """[[speaker, text, start_line], ...]. Names come from the roster; in the Q&A part,
    short capitalised lines followed by a long paragraph are treated as (unlisted) analysts."""
    turns, cur = [], None
    for i, l in enumerate(lines):
        s = l.strip()
        if not s:
            continue
        nxt = next((x.strip() for x in lines[i + 1:i + 4] if x.strip()), "")
        long_next = len(nxt.split()) >= 8
        low = s.lower()
        hdr = None
        if low in names and long_next:
            hdr = s
        elif low == "operator" and long_next:
            hdr = "Operator"
        elif i >= qa_idx and long_next and _looks_like_header(s):
            hdr = s
        if hdr:
            cur = [hdr, "", i]
            turns.append(cur)
        elif cur:
            cur[1] += " " + s
    return turns


def rate(text, words):
    t = text.lower()
    return 1000.0 * sum(t.count(w) for w in words) / max(len(t.split()), 1)


def _score(text):
    return score_long(text) if len(text.split()) >= 30 else None


def guidance_sentences(text):
    sents = re.split(r"(?<=[.!?])\s+", text)
    return [s for s in sents if re.search(r"\b(guidance|outlook|expect\w*|forecast\w*|target\w*)\b", s, re.I)][:40]


def analyze(text):
    lines = text.splitlines()
    roster, end = parse_roster(lines)
    names = {p["name"].lower(): p for p in roster if p["name"]}
    issuer = roster[0]["company"].lower() if roster else ""
    mgmt = {n for n, p in names.items() if p["company"].lower() == issuer}

    # trim site junk + slide deck: start at the first roster name that opens a real speech
    start = end
    for i in range(end, len(lines)):
        if lines[i].strip().lower() in names:
            nxt = next((x.strip() for x in lines[i + 1:i + 4] if x.strip()), "")
            if len(nxt.split()) >= 8:
                start = i
                break
    call = lines[start:]
    footer = re.compile(r"^(site map|privacy policy|terms of (use|service)|sign up|subscribe|follow us|about us)$", re.I)
    cut = next((i for i, l in enumerate(call) if footer.match(l.strip())), len(call))
    call = call[:cut]

    qa_idx = next((i for i, l in enumerate(call) if QA_START.search(l)), len(call))
    turns = parse_turns(call, names, qa_idx)
    qa_turn = len(turns)
    if qa_idx < len(call):
        started = [k for k, t in enumerate(turns) if t[2] <= qa_idx]
        qa_turn = started[-1] if started else 0
    prep_turns, qa_turns = turns[:qa_turn], turns[qa_turn:]

    def is_mgmt(s):
        return s.lower() in mgmt

    def join(ts):
        return " ".join(t for _, t, _ in ts)

    prep = join([t for t in prep_turns if t[0] != "Operator"])
    mgmt_qa = join([t for t in qa_turns if is_mgmt(t[0])])
    analyst_qa = join([t for t in qa_turns if not is_mgmt(t[0]) and t[0] != "Operator"])
    mgmt_all = join([t for t in prep_turns + qa_turns if is_mgmt(t[0])])

    f = {
        "tc_prepared": _score(prep),
        "tc_qa_mgmt": _score(mgmt_qa),
        "tc_qa_analysts": _score(analyst_qa),
        "tc_hedge": rate(mgmt_all, HEDGE),
        "tc_conf": rate(mgmt_all, CONF),
        "tc_has_qa": int(bool(qa_turns)),
        "tc_n_turns": len(turns),
    }
    f["tc_gap"] = (f["tc_qa_mgmt"] - f["tc_prepared"]) if None not in (f["tc_qa_mgmt"], f["tc_prepared"]) else None
    g = score_texts(guidance_sentences(mgmt_all))
    f["tc_guidance"] = sum(g) / len(g) if g else None

    by = defaultdict(list)
    for s, t, _ in turns:
        if s != "Operator":
            by[s].append(t)
    speakers = {}
    for s, ts in by.items():
        sc = _score(" ".join(ts))
        if sc is not None:
            speakers[s + (" [mgmt]" if is_mgmt(s) else " [analyst]")] = round(sc, 2)
    f["tc_speakers"] = speakers
    return f