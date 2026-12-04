"""Render HTML templates to images and PDFs with headless Chromium.

All text is drawn by the browser (HarfBuzz shaping + bundled Noto fonts), which is
why Devanagari, Tamil and Bengali conjuncts come out correctly.
"""
from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup
from PIL import Image

from .config import FONTS, TEMPLATES, UI
from .icons import svg
from .knowledge import SCAMS

env = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=True)
env.globals["icon"] = lambda name: Markup(svg(name))
FONT_URI = FONTS.resolve().as_uri()

# Shrink a block until its content fits (long translations never overflow the frame).
FIT_JS = """() => { for (const el of document.querySelectorAll('.fit')) {
  let z = parseFloat(el.dataset.z || 1); el.style.zoom = z;
  while ((el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1) && z > 0.55) {
    z -= 0.03; el.style.zoom = z; } } }"""


def _css(w, h):
    return Markup(env.get_template("base.css").render(fonts=FONT_URI, w=w, h=h))


class Renderer:
    def __init__(self, workdir: Path):
        from playwright.sync_api import sync_playwright

        self.workdir = Path(workdir).resolve()
        self.workdir.mkdir(parents=True, exist_ok=True)
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch()
        self._n = 0

    def close(self):
        self.browser.close()
        self._pw.stop()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def _page(self, html: str, w: int, h: int, scale: float = 1):
        self._n += 1
        tmp = self.workdir / f"_tmp_{self._n}.html"
        tmp.write_text(html, encoding="utf-8")
        page = self.browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale)
        page.goto(tmp.as_uri())
        page.evaluate("document.fonts.ready")
        page.evaluate(FIT_JS)
        return page, tmp

    def shot(self, html, w, h, out: Path, scale=1, quality=86):
        page, tmp = self._page(html, w, h, scale)
        png = out.with_suffix(".png")
        page.screenshot(path=str(png), full_page=False)
        page.close()
        tmp.unlink(missing_ok=True)
        if out.suffix.lower() in (".jpg", ".jpeg"):
            Image.open(png).convert("RGB").save(out, "JPEG", quality=quality, optimize=True, progressive=True)
            png.unlink()
        return out

    def pdf(self, html, w, h, out: Path):
        page, tmp = self._page(html, w, h)
        page.pdf(path=str(out), width=f"{w}px", height=f"{h}px", print_background=True,
                 margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        page.close()
        tmp.unlink(missing_ok=True)
        return out


def _ctx(c: dict, scam_type: str, w: int, h: int, **kw):
    lang = c["lang"]
    elders = c.get("audience") == "elders"
    # Elders: fewer items and text that starts 15% larger (it only shrinks if it would not fit).
    return dict(c=c, ui=UI[lang], lang=lang, scam_icon=SCAMS[scam_type]["icon"], css=_css(w, h), w=w, h=h,
                zoom=1.15 if elders else 1, n_signs=2 if elders else 3, elders=elders, **kw)


# ------------------------------------------------------------------ poster
def poster(r: Renderer, c: dict, scam_type: str, outdir: Path) -> list[Path]:
    tpl = env.get_template("poster.html")
    files = []
    phone = tpl.render(**_ctx(c, scam_type, 1080, 1350, variant="v-phone"))
    files.append(r.shot(phone, 1080, 1350, outdir / "poster_phone.jpg"))
    a4 = tpl.render(**_ctx(c, scam_type, 794, 1123, variant="v-a4"))
    files.append(r.pdf(a4, 794, 1123, outdir / "poster_A4.pdf"))
    files.append(r.shot(a4, 794, 1123, outdir / "poster_A4.png", scale=2))
    # black & white proof, to check the poster still reads when photocopied
    bw = outdir / "poster_bw_check.jpg"
    Image.open(files[0]).convert("L").save(bw, "JPEG", quality=80)
    files.append(bw)
    return files


# ------------------------------------------------------------------ carousel
def carousel_plan(c: dict) -> list[dict]:
    slides = [{"kind": "cover"}, {"kind": "lure"}]
    signs = c["signs"][:4]
    for i, s in enumerate(signs, 1):
        slides.append({"kind": "sign", "item": s, "n": i, "total": len(signs)})
    slides += [{"kind": "action"}, {"kind": "help"}]
    return slides[:8]


def carousel(r: Renderer, c: dict, scam_type: str, outdir: Path) -> list[Path]:
    tpl = env.get_template("card.html")
    plan = carousel_plan(c)
    files = []
    for i, s in enumerate(plan, 1):
        title = s.get("item", {}).get("short") or c["headline"]
        size = 9 if len(title) < 30 else 7.6
        html = tpl.render(**_ctx(c, scam_type, 1080, 1350, reel=False, n_slide=i, n_slides=len(plan),
                                 title_size=size, **{k: v for k, v in s.items()}))
        files.append(r.shot(html, 1080, 1350, outdir / f"carousel_{i:02d}.jpg"))
    pdf = outdir / "carousel.pdf"
    imgs = [Image.open(f).convert("RGB") for f in files]
    imgs[0].save(pdf, save_all=True, append_images=imgs[1:], resolution=150)
    return files + [pdf]


# ------------------------------------------------------------------ reel frames
def reel_frame(r: Renderer, c: dict, scam_type: str, scene: dict, caption: str, progress: float, out: Path):
    tpl = env.get_template("card.html")
    title = scene.get("item", {}).get("short") or c["headline"]
    size = 9.5 if len(title) < 30 else 8
    html = tpl.render(**_ctx(c, scam_type, 720, 1280, reel=True, caption=caption, progress=round(progress * 100, 1),
                             title_size=size, **{k: v for k, v in scene.items() if k != "spoken"}))
    return r.shot(html, 720, 1280, out)
