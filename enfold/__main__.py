"""Command line:  python -m enfold INPUT [--lang hi,en] [--formats poster,carousel,reel] [--audience family]

INPUT can be scam text, a .txt file, a screenshot, an audio file / voice note, or a news/advisory URL.
"""
import argparse
import json
import sys

from .config import AUDIENCES, FORMATS, LANGUAGES
from .pipeline import run


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="enfold", description="EnfoldAI Scam Studio")
    ap.add_argument("input", help="text, file path (txt/image/audio) or URL")
    ap.add_argument("--lang", default="hi,en", help="comma list of: " + ",".join(LANGUAGES))
    ap.add_argument("--formats", default=",".join(FORMATS))
    ap.add_argument("--audience", default="family", choices=list(AUDIENCES))
    ap.add_argument("--kind", choices=["text", "text_file", "image", "audio", "url"])
    ap.add_argument("--out", default="output")
    ap.add_argument("--name", help="output folder name")
    ap.add_argument("--json", action="store_true", help="print the final report as JSON")
    a = ap.parse_args()
    rep = run(a.input, a.lang.split(","), a.formats.split(","), a.audience, a.out, a.name, a.kind)
    if a.json:
        print("REPORT_JSON=" + json.dumps({"dir": rep["dir"]}))


if __name__ == "__main__":
    main()
