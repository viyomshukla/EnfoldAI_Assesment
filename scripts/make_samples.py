"""Regenerate the samples/ folder from the inputs/ folder, with no manual editing.

  python scripts/make_samples.py            # every input that the configured engine supports
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from enfold import llm  # noqa: E402
from enfold.pipeline import run  # noqa: E402

JOBS = [
    # input file,                          languages,          audience
    ("01_sms_kyc.txt",                     ["hi", "en"],       "family"),
    ("02_whatsapp_job_offer.txt",          ["hi", "en"],       "youth"),
    ("03_advisory_digital_arrest.txt",     ["hi", "en", "ta"], "elders"),
    ("04_screenshot_qr_cashback.png",      ["hi", "en"],       "shopkeepers"),
    ("05_voice_note_electricity.mp3",      ["hi", "en", "bn"], "family"),
    ("06_victim_story_loan_app.txt",       ["hi", "en", "mr", "te", "kn", "gu", "ml"], "family"),
    # same SMS as 01, written for a different audience: larger text, fewer items, slower voice
    ("01_sms_kyc.txt",                     ["hi"],             "elders", "07_sms_kyc_for_elders"),
]

has_key = llm.available()
audio_ok = any(p in ("groq", "gemini") for p in llm.providers())
for fname, langs, audience, *name in JOBS:
    src = ROOT / "inputs" / fname
    name = name[0] if name else src.stem
    if (ROOT / "samples" / name / "report.json").exists() and "--force" not in sys.argv:
        print(f"done already: {fname} (use --force to redo)"); continue
    if src.suffix == ".png" and not has_key:
        print(f"skip {fname}: screenshots need an API key"); continue
    if src.suffix == ".mp3" and not audio_ok:
        print(f"skip {fname}: audio needs GROQ_API_KEY or GEMINI_API_KEY"); continue
    if not has_key:
        langs = [l for l in langs if l in ("hi", "en")]
        audience = "family"
    print(f"\n=== {fname} → {langs} ({audience})")
    run(str(src), langs, ("poster", "carousel", "reel"), audience, ROOT / "samples", name=name)
