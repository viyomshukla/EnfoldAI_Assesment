"""Thin model layer. Uses whichever key is configured in .env:

  ANTHROPIC_API_KEY -> Claude (text + screenshots)
  GEMINI_API_KEY    -> Gemini (text + screenshots + audio)
  GROQ_API_KEY      -> Groq   (text + screenshots + Whisper audio)

ENFOLD_PROVIDER can force one. With no key, the pipeline runs on its curated
offline knowledge base (English + Hindi) instead.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

CLAUDE_MODEL = os.getenv("ENFOLD_CLAUDE_MODEL", "claude-opus-5-5")
GEMINI_MODEL = os.getenv("ENFOLD_GEMINI_MODEL", "gemini-2.5-flash")
GROQ_MODEL = os.getenv("ENFOLD_GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_VISION = os.getenv("ENFOLD_GROQ_VISION_MODEL", "qwen/qwen3.8-27b")
GROQ_STT = os.getenv("ENFOLD_GROQ_STT_MODEL", "whisper-large-v3")


def providers() -> list[str]:
    forced = os.getenv("ENFOLD_PROVIDER")
    found = [p for p, k in (("anthropic", "ANTHROPIC_API_KEY"), ("gemini", "GEMINI_API_KEY"),
                            ("groq", "GROQ_API_KEY")) if os.getenv(k)]
    if forced and forced in found:
        found.remove(forced)
        found.insert(0, forced)
    return found


def available() -> bool:
    return bool(providers())


def _parse_json(text: str) -> dict:
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0) if m else text)


def _image_part(path: str):
    mime = mimetypes.guess_type(path)[0] or "image/png"
    data = base64.standard_b64encode(Path(path).read_bytes()).decode()
    return mime, data


# ---------------------------------------------------------------- text / JSON
def _with_retry(fn, *args, attempts: int = 6):
    """Retry on rate limits (free tiers have small per-minute token budgets) and malformed JSON."""
    import time

    for i in range(attempts):
        try:
            return fn(*args)
        except Exception as e:
            msg = str(e)
            limited = "429" in msg or "rate" in msg.lower()
            bad_json = isinstance(e, (json.JSONDecodeError, KeyError))
            if i == attempts - 1 or not (limited or bad_json):
                raise
            m = re.search(r"try again in ([\d.]+)(ms|s)", msg)
            wait = (float(m.group(1)) / (1000 if m.group(2) == "ms" else 1)) if m else 2 ** i
            time.sleep(min(wait + 0.5, 30))


def chat_json(system: str, prompt: str, schema: dict, image: str | None = None) -> dict:
    last_err = None
    for p in providers():
        fn = {"anthropic": _claude_json, "gemini": _gemini_json, "groq": _groq_json}[p]
        try:
            return _with_retry(fn, system, prompt, schema, image)
        except Exception as e:  # try the next configured provider
            last_err = e
    raise RuntimeError(f"No model could answer: {last_err}")


def _claude_json(system, prompt, schema, image):
    import anthropic

    client = anthropic.Anthropic()
    content = []
    if image:
        mime, data = _image_part(image)
        content.append({"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}})
    content.append({"type": "text", "text": prompt})
    kwargs = dict(
        model=CLAUDE_MODEL,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": content}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
    )
    try:
        # Server-side fallback if the main model declines a request.
        resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
    except (TypeError, anthropic.BadRequestError):
        resp = client.messages.create(**kwargs)
    if resp.stop_reason == "refusal":
        raise RuntimeError("model declined the request")
    text = next(b.text for b in resp.content if b.type == "text")
    return json.loads(text)


def _gemini_json(system, prompt, schema, image):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    parts = []
    if image:
        mime, _ = _image_part(image)
        parts.append(types.Part.from_bytes(data=Path(image).read_bytes(), mime_type=mime))
    parts.append(prompt + "\n\nReturn only JSON matching this schema:\n" + json.dumps(schema))
    resp = client.models.generate_content(
        model=GEMINI_MODEL, contents=parts,
        config=types.GenerateContentConfig(system_instruction=system, response_mime_type="application/json",
                                           temperature=0.4),
    )
    return _parse_json(resp.text)


def _groq_json(system, prompt, schema, image):
    from groq import Groq

    client = Groq(api_key=os.environ["GROQ_API_KEY"])
    user: list | str
    model = GROQ_MODEL
    full = prompt + "\n\nReturn only JSON matching this schema:\n" + json.dumps(schema)
    if image:
        mime, data = _image_part(image)
        user = [{"type": "text", "text": full},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}}]
        model = GROQ_VISION
    else:
        user = full
    resp = client.chat.completions.create(
        model=model, temperature=0.4, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    return _parse_json(resp.choices[0].message.content)


# ---------------------------------------------------------------- vision & audio
def read_image(path: str) -> str:
    schema = {"type": "object", "properties": {"text": {"type": "string"}, "visual_notes": {"type": "string"}},
              "required": ["text", "visual_notes"], "additionalProperties": False}
    out = chat_json(
        "You transcribe screenshots of suspected scam messages, fake websites, QR posters and job offers "
        "for a fraud-awareness tool.",
        "Transcribe all readable text in this image exactly (keep the original language). In visual_notes, "
        "describe in one sentence what kind of screen it is (chat, SMS, website, QR poster, offer letter), "
        "without naming any person.",
        schema, image=path)
    return (out.get("text", "") + "\n[Screen: " + out.get("visual_notes", "") + "]").strip()


def transcribe(path: str) -> str:
    order = [p for p in providers() if p in ("groq", "gemini")]
    if not order:
        raise RuntimeError("Audio input needs GROQ_API_KEY or GEMINI_API_KEY in .env")
    p = order[0]
    if p == "groq":
        from groq import Groq

        client = Groq(api_key=os.environ["GROQ_API_KEY"])
        with open(path, "rb") as f:
            r = client.audio.transcriptions.create(file=(Path(path).name, f.read()), model=GROQ_STT)
        return r.text
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    mime = mimetypes.guess_type(path)[0] or "audio/mpeg"
    resp = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=[types.Part.from_bytes(data=Path(path).read_bytes(), mime_type=mime),
                  "Transcribe this call recording or voice note word for word in its original language."])
    return resp.text
