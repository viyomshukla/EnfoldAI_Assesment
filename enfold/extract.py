"""Turn any input into plain text: typed text, screenshot, audio / voice note, web article."""
from tempfile import TemporaryDirectory
from __future__ import annotations

from pathlib import Path

from . import llm
from .redact import scan_image

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".ogg", ".opus", ".aac", ".flac", ".webm", ".amr"}
TEXT_EXT = {".txt", ".md"}


def detect_kind(source: str) -> str:
    s = source.strip()
    if s.lower().startswith(("http://", "https://")) and "\n" not in s:
        return "url"
    p = Path(s)
    if len(s) < 400 and p.suffix and p.exists():
        ext = p.suffix.lower()
        if ext in IMAGE_EXT:
            return "image"
        if ext in AUDIO_EXT:
            return "audio"
        if ext in TEXT_EXT:
            return "text_file"
    return "text"


def extract(source: str, kind: str | None = None, workdir: Path | None = None) -> dict:
    kind = kind or detect_kind(source)
    info: dict = {"kind": kind}
    if kind == "text":
        info["text"] = source
    elif kind == "text_file":
        info["text"] = Path(source).read_text(encoding="utf-8")
        info["kind"] = "text"
    elif kind == "image":
        if not llm.available():
            raise RuntimeError(
                "Screenshot input needs an API key in .env"
            )

        with TemporaryDirectory() as temp_dir:
            preview = Path(temp_dir) / "sanitized.jpg"

            scan = scan_image(source, preview)

            if not preview.exists():
                raise ValueError("Unable to sanitize screenshot.")

            info["image_scan"] = {
                "qr_codes_blurred": scan["qr"],
                "faces_blurred": scan["faces"]
            }

            text = llm.read_image(str(preview))

            if scan["qr_payloads"]:
                text += "\n[QR code in image points to: "
                text += ", ".join(scan["qr_payloads"]) + "]"

            info["text"] = text
    elif kind == "audio":
        info["text"] = llm.transcribe(source)
    elif kind == "url":
        info["text"] = fetch_article(source)
    else:
        raise ValueError(f"Unknown input kind: {kind}")
    return info


def fetch_article(url: str) -> str:
    import requests
    from bs4 import BeautifulSoup

    r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (EnfoldAI scam-awareness studio)"})
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    for t in soup(["script", "style", "nav", "footer", "header", "aside", "form"]):
        t.decompose()
    root = soup.find("article") or soup.find("main") or soup.body or soup
    paras = [p.get_text(" ", strip=True) for p in root.find_all(["h1", "h2", "p", "li"])]
    text = "\n".join(p for p in paras if len(p) > 30)
    title = soup.title.get_text(strip=True) if soup.title else ""
    return (title + "\n" + text).strip()
