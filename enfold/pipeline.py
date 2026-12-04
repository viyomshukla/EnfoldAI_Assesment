"""One call from any input to finished, shareable outputs."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import llm
from .analyze import analyze, write_all
from .config import FORMATS, LANGUAGES
from .extract import extract
from .redact import redact_text
from .render import Renderer, carousel, poster
from .reel import make_reel


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "run"


def run(source: str, langs=("hi", "en"), formats=FORMATS, audience: str = "family", outdir: str | Path = "output",
        name: str | None = None, kind: str | None = None, log=print) -> dict:
    t0 = time.time()
    langs = [l for l in langs if l in LANGUAGES]
    formats = [f for f in formats if f in FORMATS]

    log(f"1/5 Reading input ({kind or 'auto'})…")
    info = extract(source, kind)

    log("2/5 Removing personal details and disabling links…")
    clean, red_report = redact_text(info["text"])

    log("3/5 Working out the scam, its hook and warning signs…")
    analysis = analyze(clean, info["kind"])
    # second pass with any names the model spotted
    clean, red2 = redact_text(clean, analysis.get("person_names_seen"))
    for k, v in red2.items():
        red_report[k] = red_report.get(k, 0) + v

    run_dir = Path(outdir) / (name or f"{time.strftime('%H%M%S')}-{slugify(analysis['scam_type'])}")
    run_dir.mkdir(parents=True, exist_ok=True)

    log(f"4/5 Writing scripts in {', '.join(LANGUAGES[l]['name'] for l in langs)} for '{audience}'…")
    contents = write_all(analysis, langs, audience)
        # Safety validation before rendering
    unsafe_content = {
        lang: content["safety_issues"]
        for lang, content in contents.items()
        if content.get("safety_issues")
    }

    if unsafe_content:
        raise ValueError(
            "Safety validation failed. "
            "Unsafe content has been blocked."
        )

    log("Safety validation passed.")

    log("5/5 Rendering " + ", ".join(formats) + "…")
    files: dict[str, dict] = {}
    with Renderer(run_dir) as r:
        for lang, c in contents.items():
            d = run_dir / lang
            d.mkdir(exist_ok=True)
            files[lang] = {}
            if "poster" in formats:
                files[lang]["poster"] = [p.name for p in poster(r, c, analysis["scam_type"], d)]
            if "carousel" in formats:
                files[lang]["carousel"] = [p.name for p in carousel(r, c, analysis["scam_type"], d)]
            if "reel" in formats:
                log(f"   reel ({lang})…")
                rinfo = make_reel(r, c, analysis["scam_type"], d)
                files[lang]["reel"] = {"file": rinfo["file"].name, "seconds": rinfo["seconds"]}
            (d / "alt_text.txt").write_text(c["alt_text"], encoding="utf-8")
            (d / "share_text.txt").write_text(c["share_text"], encoding="utf-8")
            (d / "content.json").write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "brand": "EnfoldAI",
        "input_kind": info["kind"],
        "engine": llm.providers()[0] if llm.available() else "offline (curated knowledge base)",
        "audience": audience,
        "languages": langs,
        "redacted_input": clean,
        "redaction_counts": red_report,
        "image_scan": info.get("image_scan"),
        "analysis": {k: v for k, v in analysis.items() if k != "person_names_seen"},
        "safety_issues": {l: c["safety_issues"] for l, c in contents.items()},
        "files": files,
        "seconds_total": round(time.time() - t0, 1),
    }
    (run_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"Done in {report['seconds_total']} s → {run_dir}")
    report["dir"] = str(run_dir)
    return report
