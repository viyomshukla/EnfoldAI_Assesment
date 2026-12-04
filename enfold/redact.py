"""Safety layer: remove personal details, defang links, blur QR codes and faces.

Runs twice: on the input (before any model sees the cleaned text that goes into
outputs) and on every generated string (final check before rendering).
"""
from __future__ import annotations

import re
from pathlib import Path

from .config import OFFICIAL_DOMAINS

TLDS = r"(?:com|in|org|net|co|xyz|info|top|online|site|live|app|io|me|ly|biz|club|shop|link|click|icu|vip|cc|tk|ml|ga|cf|gq|pw|ws|ru|cn|us|uk|gov\.in|co\.in|org\.in|net\.in)"

RULES = [
    # (name, regex, replacement-or-callable)
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[email hidden]"),
    ("upi", re.compile(r"\b[\w.\-]{2,}@(?:ok)?[a-z]{2,15}\b", re.I), "[UPI ID hidden]"),
    ("card", re.compile(r"\b(?:\d{4}[\s-]){3}\d{4}\b"), "[card/Aadhaar hidden]"),
    ("aadhaar", re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b"), "[Aadhaar hidden]"),
    ("phone", re.compile(r"(?<![\w])(?:\+?91[\s-]?|0)?[6-9](?:[\s-]?\d){9}(?!\d)"), "[number hidden]"),
    ("tollfree", re.compile(r"\b1800[\s-]?\d{3}[\s-]?\d{3,4}\b"), "[number hidden]"),
    ("landline", re.compile(r"\b0\d{2,4}[\s-]\d{6,8}\b"), "[number hidden]"),
    ("account", re.compile(r"\b\d{9,18}\b"), "[account no. hidden]"),
    ("masked_acct", re.compile(r"\b[xX*]{2,}\d{3,6}\b"), "[account no. hidden]"),
    ("ifsc", re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b"), "[IFSC hidden]"),
    ("pan", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"), "[PAN hidden]"),
]

URL_RE = re.compile(
    r"(?:(?:https?|hxxps?)://|www\.)[^\s<>\"']+|\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+" + TLDS + r"\b(?:/[^\s<>\"']*)?",
    re.I,
)

# Light-weight name patterns (the model also returns names it sees, which we mask too).
NAME_PATTERNS = [
    re.compile(r"\b(Dear|Hi|Hello|Mr\.?|Mrs\.?|Ms\.?|Shri|Smt\.?|Sir|Madam|[Oo]fficer|[Aa]gent|[Ee]xecutive|"
               r"[Ii]nspector|[Mm]anager|[Nn]amed|[Cc]alled)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)"),
    re.compile(r"\b((?i:my name is|this is|I am|I'm))\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)"),
    re.compile(r"(मेरा नाम|मैं)\s+([ऀ-ॿ]+)\s+(है|हूँ|हूं|बोल)"),
]
NOT_NAMES = {"Customer", "User", "Sir", "Madam", "Team", "Officer", "Bank", "Your", "The", "From", "Calling",
             "Inspector", "Police", "Cbi", "Cyber", "Crime", "Department", "Speaking", "Here", "Not", "Going",
             "Very", "Sorry", "Happy", "Glad", "Lucky", "Winner"}


def defang(url: str) -> str:
    u = re.sub(r"^https", "hxxps", url, flags=re.I)
    u = re.sub(r"^http", "hxxp", u, flags=re.I)
    host_part, sep, rest = u.partition("/") if "://" not in u else (u, "", "")
    if "://" in u:
        scheme, _, tail = u.partition("://")
        host, slash, path = tail.partition("/")
        host = host.replace(".", "[.]")
        return f"{scheme}://{host}{slash}{path[:20]}{'…' if len(path) > 20 else ''}"
    host, slash, path = u.partition("/")
    return host.replace(".", "[.]") + (slash + path[:20] if slash else "")


def _is_official(url: str) -> bool:
    from urllib.parse import urlsplit

    try:
        url = url.strip().rstrip(".,);]")

        if "://" not in url:
            url = "https://" + url

        parsed = urlsplit(url)

        return (
            parsed.scheme == "https"
            and parsed.hostname in OFFICIAL_DOMAINS
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
        )

    except ValueError:
        return False


def redact_text(text: str, extra_names: list[str] | None = None, keep_official: bool = True) -> tuple[str, dict]:
    """Return (clean_text, report). Report counts what was removed, never the values."""
    report: dict[str, int] = {}

    def bump(k, n=1):
        report[k] = report.get(k, 0) + n

    # 1. links first so the TLD dots are not touched by other rules
    def link_sub(m):
        url = m.group(0).rstrip(".,);]")
        tail = m.group(0)[len(url):]
        if keep_official and _is_official(url):
            return m.group(0)
        if "[.]" in url:
            return m.group(0)
        bump("links_disabled")
        return defang(url) + tail

    text = URL_RE.sub(link_sub, text)

    # 2. identifiers (protect already-defanged links from the email/UPI rules)
    for name, rx, rep in RULES:
        def sub(m, name=name, rep=rep):
            if name == "upi" and "[.]" in m.group(0):
                return m.group(0)
            bump(name)
            return rep
        text = rx.sub(sub, text)

    # 3. names
    for rx in NAME_PATTERNS:
        def nsub(m):
            who = m.group(2)
            if who.split()[0].capitalize() in NOT_NAMES:
                return m.group(0)
            bump("names")
            return m.group(0).replace(who, "[name]")
        text = rx.sub(nsub, text)
    for n in extra_names or []:
        n = n.strip()
        if len(n) >= 3 and n in text:
            bump("names", text.count(n))
            text = text.replace(n, "[name]")
    return text, report


def leaks(text: str) -> list[str]:
    """Final check on generated content: anything that still looks personal or clickable."""
    found = []
    for name, rx, _ in RULES:
        if rx.search(text):
            found.append(name)
    for m in URL_RE.finditer(text):
        if not _is_official(m.group(0)) and "[.]" not in m.group(0):
            found.append("link")
    return found


def scan_image(path: str | Path, out_path: str | Path | None = None) -> dict:
    """Detect (and blur) QR codes and faces. Returns decoded QR payloads (defanged) and counts.

    The input image is never reused in outputs; the blurred copy is only for the operator preview.
    """
    import cv2
    import numpy as np

    data = np.fromfile(str(path), dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        return {"qr": 0, "faces": 0, "qr_payloads": []}
    boxes = []
    payloads = []
    det = cv2.QRCodeDetector()
    try:
        ok, decoded, points, _ = det.detectAndDecodeMulti(img)
    except cv2.error:
        ok, decoded, points = False, [], None
    if ok and points is not None:
        for txt, pts in zip(decoded, points):
            x, y, w, h = cv2.boundingRect(pts.astype("int32"))
            boxes.append((x, y, w, h))
            if txt:
                payloads.append(redact_text(txt)[0])
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = cascade.detectMultiScale(gray, 1.1, 6, minSize=(40, 40))
    for (x, y, w, h) in faces:
        boxes.append((x, y, w, h))
    if out_path:
        for (x, y, w, h) in boxes:
            pad = int(0.1 * max(w, h))
            x0, y0 = max(0, x - pad), max(0, y - pad)
            x1, y1 = min(img.shape[1], x + w + pad), min(img.shape[0], y + h + pad)
            roi = img[y0:y1, x0:x1]
            if roi.size:
                small = cv2.resize(roi, (8, 8), interpolation=cv2.INTER_LINEAR)
                img[y0:y1, x0:x1] = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
        cv2.imencode(".jpg", img)[1].tofile(str(out_path))
    return {"qr": len(boxes) - len(faces), "faces": len(faces), "qr_payloads": payloads}
