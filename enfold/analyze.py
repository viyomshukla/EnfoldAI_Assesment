"""Understand the scam, then write short, localized scripts for every format."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from . import llm
from .config import AUDIENCES, LANGUAGES, UI
from .icons import ICON_NAMES
from .knowledge import SCAMS, SCAM_TYPES, classify_offline
from .redact import leaks, redact_text

SYSTEM = (
    "You are the analyst for EnfoldAI Scam Studio, an Indian public fraud-awareness tool. You read a scam "
    "(or a story/advisory about one) and explain how ordinary people can RECOGNISE it. Rules: never explain how "
    "to run a scam; never include personal names, phone numbers, UPI IDs, account numbers or working links; "
    "never name real banks, companies or brands (say 'your bank', 'a courier company'); no victim-blaming and no "
    "stereotypes about any group; advice must stay consistent with official Indian guidance (helpline 1930, "
    "cybercrime.gov.in, Chakshu on Sanchar Saathi, RBI and SEBI rules)."
)

ITEM = {"type": "object", "properties": {"icon": {"type": "string", "enum": ICON_NAMES},
                                         "text": {"type": "string"}},
        "required": ["icon", "text"], "additionalProperties": False}

ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "is_scam_related": {"type": "boolean"},
        "scam_type": {"type": "string", "enum": SCAM_TYPES},
        "scam_name": {"type": "string"},
        "summary": {"type": "string"},
        "channel": {"type": "string", "enum": ["sms", "whatsapp", "call", "website", "qr", "email", "social",
                                                "app", "job_offer", "other"]},
        "hook": {"type": "string"},
        "lure_excerpt": {"type": "string"},
        "warning_signs": {"type": "array", "items": ITEM},
        "targets": {"type": "string"},
        "actions": {"type": "array", "items": ITEM},
        "person_names_seen": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["is_scam_related", "scam_type", "scam_name", "summary", "channel", "hook", "lure_excerpt",
                 "warning_signs", "targets", "actions", "person_names_seen"],
    "additionalProperties": False,
}

SIGN = {"type": "object", "properties": {"icon": {"type": "string", "enum": ICON_NAMES},
                                         "short": {"type": "string"}, "spoken": {"type": "string"}},
        "required": ["icon", "short", "spoken"], "additionalProperties": False}

CONTENT_SCHEMA = {
    "type": "object",
    "properties": {
        "scam_name": {"type": "string"},
        "headline": {"type": "string"},
        "hook_spoken": {"type": "string"},
        "lure_excerpt": {"type": "string"},
        "signs": {"type": "array", "items": SIGN},
        "actions": {"type": "array", "items": SIGN},
        "share_text": {"type": "string"},
        "alt_text": {"type": "string"},
    },
    "required": ["scam_name", "headline", "hook_spoken", "lure_excerpt", "signs", "actions", "share_text",
                 "alt_text"],
    "additionalProperties": False,
}


# ------------------------------------------------------------------ analysis
def analyze(clean_text: str, input_kind: str) -> dict:
    if not llm.available():
        return _analyze_offline(clean_text)
    reference = "\n".join(f"- {sid}: hook '{v['en']['hook']}'; signs: " + "; ".join(t for _, t in v['en']['signs'])
                          for sid, v in SCAMS.items())
    prompt = (
        f"Input type: {input_kind}. The text below has personal details already masked.\n"
        "Work out:\n"
        "- scam_type: the closest type from the enum (if the input describes a scam, classify the scam it describes).\n"
        "- scam_name: plain name, max 5 words. summary: one sentence.\n"
        "- hook: ONE true rule that exposes this scam, max 9 words, e.g. 'Police never arrest anyone on a video "
        "call', 'To receive money you never enter your PIN'.\n"
        "- lure_excerpt: the bait as the victim sees it, max 10 words, details masked, no brand names.\n"
        "- warning_signs: 3 red flags a person can SPOT in this message or call (what the scammer says or asks "
        "for), max 8 words each. Not advice, not 'how to' steps.\n"
        "- targets: who it is aimed at, without stereotypes.\n"
        "- actions: 2 short instructions, max 8 words each (e.g. hang up, don't click, never share OTP/PIN, "
        "verify on the official app). Reporting only via 1930, cybercrime.gov.in or Chakshu.\n"
        "- person_names_seen: any person names in the text.\n"
        "Vetted reference per scam type (prefer this wording when it fits the input; make it specific when the "
        "input shows something more concrete):\n" + reference + "\n\nWrite in English.\n---\n" + clean_text[:12000]
    )
    a = llm.chat_json(SYSTEM, prompt, ANALYSIS_SCHEMA)
    a["warning_signs"] = a["warning_signs"][:4] or _curated_items(a["scam_type"], "signs")
    a["actions"] = a["actions"][:3] or _curated_items(a["scam_type"], "actions")
    a["source"] = "model"
    return a


def _curated_items(sid, key):
    return [{"icon": i, "text": t} for i, t in SCAMS[sid]["en"][key]]


def _analyze_offline(text: str) -> dict:
    sid = classify_offline(text)
    en = SCAMS[sid]["en"]
    return {
        "is_scam_related": True, "scam_type": sid, "scam_name": en["name"],
        "summary": f"Looks like a {en['name'].lower()} (offline keyword match).",
        "channel": "other", "hook": en["hook"], "lure_excerpt": en["lure"],
        "warning_signs": _curated_items(sid, "signs"), "targets": "Anyone with a phone",
        "actions": _curated_items(sid, "actions"), "person_names_seen": [], "source": "offline",
    }


# ------------------------------------------------------------------ scripts
def write_content(analysis: dict, lang: str, audience: str = "family") -> dict:
    """Short on-screen lines and spoken lines for one language."""
    if llm.available():
        try:
            c = _content_model(analysis, lang, audience)
            c["source"] = "model"
            return _final_check(c, analysis, lang)
        except Exception as e:  # fall back to curated content if allowed
            if not LANGUAGES[lang]["curated"]:
                raise
            print(f"[warn] model content failed for {lang}: {e}; using curated text")
    if not LANGUAGES[lang]["curated"]:
        raise RuntimeError(f"{LANGUAGES[lang]['name']} needs an API key (curated text exists for en, hi only)")
    return _final_check(_content_curated(analysis, lang), analysis, lang)


def _content_model(a: dict, lang: str, audience: str) -> dict:
    L = LANGUAGES[lang]
    facts = {k: a[k] for k in ("scam_name", "hook", "lure_excerpt", "warning_signs", "targets", "actions")}
    ref = SCAMS[a["scam_type"]].get(lang) or SCAMS[a["scam_type"]]["en"]
    prompt = (
        f"Write warning content in {L['name']} ({L['native']}), in its own script, for this audience: "
        f"{AUDIENCES.get(audience, AUDIENCES['family'])}\n"
        "Use everyday spoken words, not formal or literary ones; common English words like OTP, PIN, UPI, link, "
        "app, KYC may stay in Latin letters. Write the helpline as 1930 in Latin digits, never native digits.\n"
        "Translate the MEANING naturally, as a local person would say it, not word for word. Signs are red flags "
        "the person can spot; actions are simple instructions.\n"
        "Fields:\n- scam_name: max 5 words.\n- headline: the hook as ONE complete, natural sentence (subject + "
        "verb), max 9 words, e.g. 'बैंक कभी SMS पर खाता बंद नहीं करता'. Not a fragment, not a label.\n"
        "- hook_spoken: first line of a voiceover, said in under 3 seconds, max 10 words.\n"
        "- lure_excerpt: the bait as a short chat message, max 10 words, no real names/numbers/links/brands.\n"
        "- signs: 3 items (2-4 allowed). short: max 7 words for a slide. spoken: one sentence, max 14 words.\n"
        "- actions: 2 items. short: max 7 words. spoken: max 14 words. Only official channels for help.\n"
        "- share_text: a WhatsApp forward of max 30 words, ending with 'Helpline 1930'. No links except "
        "cybercrime.gov.in.\n- alt_text: one sentence describing the poster for screen readers.\n"
        "Pick icons from the enum. No victim-blaming, no stereotypes, no real brands.\n\nFacts (English):\n"
        + str(facts) + "\n\nVetted wording for this scam type (reuse where it fits):\n" + str(ref)
    )
    c = llm.chat_json(SYSTEM, prompt, CONTENT_SCHEMA)
    c["signs"] = c["signs"][:4]
    c["actions"] = c["actions"][:2]
    return c


def _content_curated(a: dict, lang: str) -> dict:
    s = SCAMS[a["scam_type"]][lang]
    ui = UI[lang]
    signs = [{"icon": i, "short": t, "spoken": ui["sign_prefix"] + t.replace(":", ",")} for i, t in s["signs"]]
    actions = [{"icon": i, "short": t, "spoken": t} for i, t in s["actions"]]
    return {
        "scam_name": s["name"], "headline": s["hook"], "hook_spoken": s["hook"], "lure_excerpt": s["lure"],
        "signs": signs, "actions": actions,
        "share_text": f"{ui['alert']}: {s['hook']}. {ui['call']} · cybercrime.gov.in",
        "alt_text": f"{ui['alert']} — {s['hook']}. " + "; ".join(t for _, t in s["signs"]) + ". " + ui["call"],
        "source": "curated",
    }


def _final_check(c: dict, a: dict, lang: str) -> dict:
    """Second safety pass on everything that will be printed or spoken."""
    names = a.get("person_names_seen", [])
    issues = []

    def clean(s: str) -> str:
        out, _ = redact_text(s, names)
    detected_issues = leaks(out)

    if detected_issues:
       issues.extend(detected_issues)
       return out

    for k in ("scam_name", "headline", "hook_spoken", "lure_excerpt", "share_text", "alt_text"):
        c[k] = clean(c[k])
    for group in ("signs", "actions"):
        for it in c[group]:
            it["short"] = clean(it["short"])
            it["spoken"] = clean(it["spoken"])
    c["lang"] = lang
    c["safety_issues"] = issues
    return c


def write_all(analysis: dict, langs: list[str], audience: str) -> dict:
    with ThreadPoolExecutor(max_workers=len(langs) or 1) as ex:
        futs = {l: ex.submit(write_content, analysis, l, audience) for l in langs}
        out = {l: f.result() for l, f in futs.items()}
    for c in out.values():
        c["audience"] = audience
    return out
