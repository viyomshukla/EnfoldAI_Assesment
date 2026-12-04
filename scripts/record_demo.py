"""Record a demo video of the studio by driving the real web app in a headless browser.

  streamlit run app.py --server.port 8622 --server.fileWatcherType none   # in another terminal
  python scripts/record_demo.py               # writes demo/enfoldai_demo.mp4
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8622"
RAW = ROOT / "output" / "_demo_raw"
OUT = ROOT / "demo" / "enfoldai_demo.mp4"
FF = imageio_ffmpeg.get_ffmpeg_exe()

SMS = (ROOT / "inputs" / "01_sms_kyc.txt").read_text(encoding="utf-8").strip()
SHOT = ROOT / "inputs" / "04_screenshot_qr_cashback.png"

CAPTION_JS = """(t) => {
  let d = document.getElementById('demo-cap');
  if (!d) { d = document.createElement('div'); d.id = 'demo-cap'; document.body.appendChild(d);
    Object.assign(d.style, {position:'fixed', left:'50%', bottom:'28px', transform:'translateX(-50%)', zIndex: 99999,
      background:'#111', color:'#FFD21F', font:'700 24px sans-serif', padding:'14px 26px', borderRadius:'14px',
      boxShadow:'0 6px 24px rgba(0,0,0,.35)', maxWidth:'1100px', textAlign:'center'}); }
  d.textContent = t; d.style.display = t ? 'block' : 'none'; }"""

marks = []  # (label, seconds since start) used to speed up the waiting parts


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for f in RAW.glob("*.webm"):
        f.unlink()
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1100, "height": 688}, record_video_dir=str(RAW),
                            record_video_size={"width": 1100, "height": 688})
        pg = ctx.new_page()
        t0 = time.time()
        mark = lambda label: marks.append((label, time.time() - t0))  # noqa: E731
        say = lambda text: pg.evaluate(CAPTION_JS, text)  # noqa: E731
        main_scroll = lambda y: pg.evaluate(  # noqa: E731
            "(y) => { const m = document.querySelector('[data-testid=\"stMain\"]') || document.scrollingElement;"
            " m.scrollTo({top: y, behavior: 'smooth'}); }", y)

        pg.goto(URL)
        pg.wait_for_selector("textarea", timeout=60000)
        pg.wait_for_timeout(1500)
        say("EnfoldAI Scam Studio: turn any scam into warnings families will share")
        pg.wait_for_timeout(3500)

        # ---- run 1: a scam SMS
        say("1 · Paste a scam SMS (written for this demo)")
        pg.click("textarea")
        pg.keyboard.type(SMS, delay=8)
        pg.wait_for_timeout(1200)
        say("2 · Pick languages, formats and audience, then one click")
        pg.wait_for_timeout(2500)
        pg.get_by_text("Make it shareable").click()
        say("Reading → removing personal details → finding the scam → writing Hindi & English scripts → rendering")
        mark("wait1_start")
        pg.wait_for_selector("text=Carousel slide", timeout=300000)
        mark("wait1_end")
        pg.wait_for_timeout(1500)
        show_results(pg, say, main_scroll, first=True)

        # ---- run 2: a screenshot with a QR code
        main_scroll(0)
        pg.wait_for_timeout(1500)
        say("3 · Screenshots work too: a fake 'cashback' chat with a QR code")
        pg.get_by_role("tab", name="Screenshot").click()
        pg.wait_for_timeout(800)
        pg.locator('[data-testid="stFileUploaderDropzoneInput"]').first.set_input_files(str(SHOT))
        pg.wait_for_timeout(2500)
        pg.get_by_text("Make it shareable").click()
        say("Reading the screenshot · decoding and blurring the QR code · removing phone numbers")
        mark("wait2_start")
        pg.wait_for_timeout(4000)
        pg.wait_for_function("() => document.body.innerText.includes('UPI') && "
                             "document.body.innerText.includes('Carousel slide') && "
                             "!document.body.innerText.includes('Working…')", timeout=300000)
        mark("wait2_end")
        pg.wait_for_timeout(1500)
        show_results(pg, say, main_scroll, first=False)

        main_scroll(0)
        say("EnfoldAI · 9 Indian languages · poster, carousel, reel · help only from 1930, cybercrime.gov.in, Chakshu")
        pg.wait_for_timeout(5000)
        mark("end")
        video = pg.video.path()
        ctx.close()
        b.close()
    edit(Path(video))


def show_results(pg, say, main_scroll, first):
    exp = pg.get_by_text("What the studio understood").last
    exp.scroll_into_view_if_needed()
    say("It finds the scam type, the hook and the warning signs, and shows what it removed")
    exp.click()
    pg.wait_for_timeout(4500 if first else 3500)
    pg.locator('[data-testid="stTextArea"]').filter(has_text="Input after redaction").last.scroll_into_view_if_needed()
    say("Phone numbers, names and UPI IDs hidden · links disabled (hxxp://…[.]in)")
    pg.wait_for_timeout(4500)
    exp.click()
    pg.wait_for_timeout(800)
    poster = pg.get_by_text("Poster (phone)").first
    poster.scroll_into_view_if_needed()
    pg.evaluate("() => { const m = document.querySelector('[data-testid=\"stMain\"]'); if (m) m.scrollBy(0, 260); }")
    say("Hindi: phone poster · reel with voiceover and captions · swipeable carousel")
    pg.evaluate("() => { const v = document.querySelector('video'); if (v) { v.muted = true; v.play(); } }")
    pg.wait_for_timeout(2500)
    slider = pg.get_by_role("slider").first
    slider.focus()
    for _ in range(6):
        slider = pg.get_by_role("slider").first
        slider.focus()
        pg.keyboard.press("ArrowRight")
        pg.wait_for_timeout(1300 if first else 900)
    say("One tap to share: the phone's share sheet, or straight to WhatsApp. A4 PDF for printing.")
    pg.wait_for_timeout(4000)


def edit(video: Path):
    """Speed up the two waits (the AI and rendering) 8x; keep everything else at normal speed."""
    m = dict(marks)
    cuts = [(0, m["wait1_start"] + 2, 1), (m["wait1_start"] + 2, m["wait1_end"], 8),
            (m["wait1_end"], m["wait2_start"] + 2, 1), (m["wait2_start"] + 2, m["wait2_end"], 8),
            (m["wait2_end"], m["end"] + 1, 1)]
    parts, filt = [], []
    for i, (a, b_, speed) in enumerate(cuts):
        filt.append(f"[0:v]trim={a:.2f}:{b_:.2f},setpts=(PTS-STARTPTS)/{speed}[v{i}]")
        parts.append(f"[v{i}]")
    filt.append("".join(parts) + f"concat=n={len(parts)}:v=1:a=0,scale=1280:800:flags=lanczos,fps=25,format=yuv420p[out]")
    OUT.parent.mkdir(exist_ok=True)
    subprocess.run([FF, "-y", "-i", str(video), "-filter_complex", ";".join(filt), "-map", "[out]",
                    "-c:v", "libx264", "-crf", "28", "-preset", "veryfast", "-movflags", "+faststart", str(OUT)],
                   check=True, capture_output=True)
    shutil.rmtree(RAW, ignore_errors=True)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
