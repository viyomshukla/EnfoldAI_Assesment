"""Re-render a finished run from its saved scripts (content.json), without calling any AI model.
Useful after a template change.

  python scripts/rerender.py samples/01_sms_kyc [--formats poster,carousel,reel]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from enfold.render import Renderer, carousel, poster  # noqa: E402
from enfold.reel import make_reel  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("runs", nargs="+")
ap.add_argument("--formats", default="poster,carousel,reel")
a = ap.parse_args()
formats = a.formats.split(",")

for run in a.runs:
    run = Path(run)
    rep = json.loads((run / "report.json").read_text(encoding="utf-8"))
    sid = rep["analysis"]["scam_type"]
    with Renderer(run) as r:
        for lang in rep["languages"]:
            d = run / lang
            c = json.loads((d / "content.json").read_text(encoding="utf-8"))
            c.setdefault("audience", rep["audience"])
            if "poster" in formats:
                poster(r, c, sid, d)
            if "carousel" in formats:
                carousel(r, c, sid, d)
            if "reel" in formats:
                make_reel(r, c, sid, d)
    print("re-rendered", run)
