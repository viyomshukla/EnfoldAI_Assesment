"""EnfoldAI Scam Studio — web app.   Run:  streamlit run app.py"""
import io
import zipfile
import base64
import json
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from enfold import llm
from enfold.config import AUDIENCES, LANGUAGES

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
UPLOADS = OUT / "_uploads"

st.set_page_config(page_title="EnfoldAI Scam Studio", page_icon="⚠️", layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.4rem}
h1{font-weight:900}
.pill{display:inline-block;background:#111;color:#FFD21F;border-radius:999px;padding:2px 12px;font-weight:700}
</style>""", unsafe_allow_html=True)

st.title("⚠️ EnfoldAI Scam Studio")
st.caption("Turn any scam — or a story about one — into a poster, carousel and reel your family will actually read. "
           "Personal details are removed and links disabled automatically.")

engine = llm.providers()[0] if llm.available() else None
if engine:
    st.markdown(f'<span class="pill">AI engine: {engine}</span>', unsafe_allow_html=True)
else:
    st.info("No API key found in `.env` — running on the curated offline knowledge base (English + Hindi, text and "
            "web-article inputs). Add a key to unlock screenshots, voice notes and more languages.")

# ------------------------------------------------------------------ input
tab_text, tab_img, tab_audio, tab_url = st.tabs(["✉️ Message / story text", "🖼️ Screenshot", "🎙️ Call or voice note",
                                                 "📰 News or advisory link"])
source, kind = None, None
with tab_text:
    txt = st.text_area("Paste an SMS, WhatsApp message, job offer, victim's story or advisory", height=160,
                       placeholder="Dear customer, your account will be blocked today. Update KYC at …")
with tab_img:
    img = st.file_uploader("Screenshot of a chat, fake website, QR code or job offer",
                           type=["png", "jpg", "jpeg", "webp"])
    if img:
        st.caption("QR codes and faces are detected and blurred; the screenshot itself is never reused in outputs.")
with tab_audio:
    aud = st.file_uploader("Call recording or WhatsApp voice note", type=["mp3", "wav", "m4a", "ogg", "opus", "aac"])
with tab_url:
    url = st.text_input("Link to a public news article or police / RBI advisory")

c1, c2, c3 = st.columns([2, 2, 1.4])
langs = c1.multiselect("Languages", list(LANGUAGES), default=["hi", "en"],
                       format_func=lambda l: f"{LANGUAGES[l]['native']} ({LANGUAGES[l]['name']})")
formats = c2.multiselect("Formats", ["poster", "carousel", "reel"], default=["poster", "carousel", "reel"])
audience = c3.selectbox("Audience", list(AUDIENCES), format_func=str.capitalize,
                        help="Changes tone and examples (needs an AI key).")

go = st.button("⚡ Make it shareable", type="primary", use_container_width=True)


def save_upload(f):
    UPLOADS.mkdir(parents=True, exist_ok=True)
    p = UPLOADS / f"{int(time.time())}_{Path(f.name).name}"
    p.write_bytes(f.getbuffer())
    return str(p)


if go:
    if img:
        source, kind = save_upload(img), "image"
    elif aud:
        source, kind = save_upload(aud), "audio"
    elif url.strip():
        source, kind = url.strip(), "url"
    elif txt.strip():
        UPLOADS.mkdir(parents=True, exist_ok=True)
        p = UPLOADS / f"{int(time.time())}_text.txt"
        p.write_text(txt, encoding="utf-8")
        source, kind = str(p), "text_file"
    if not source:
        st.warning("Add an input first.")
    elif not langs or not formats:
        st.warning("Pick at least one language and one format.")
    else:
        name = time.strftime("%Y%m%d-%H%M%S")
        cmd = [sys.executable, "-m", "enfold", source, "--kind", kind, "--lang", ",".join(langs),
               "--formats", ",".join(formats), "--audience", audience, "--name", name, "--json"]
        # The renderer runs in its own process (headless Chromium + its own event loop).
        with st.status("Working…", expanded=True) as status:
            proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                    encoding="utf-8", errors="replace", env={**__import__("os").environ,
                                                                             "PYTHONIOENCODING": "utf-8"})
            tail = []
            for line in proc.stdout:
                line = line.rstrip()
                tail.append(line)
                if line and not line.startswith(("REPORT_JSON", "Traceback", "  File")):
                    st.write(line)
            proc.wait()
            if proc.returncode == 0:
                status.update(label="Done", state="complete")
                st.session_state["run"] = str(OUT / name)
            else:
                status.update(label="Something went wrong", state="error")
                st.code("\n".join(tail[-12:]))

# ------------------------------------------------------------------ results


def share_button(file: Path, text: str, key: str):
    """One tap: native share sheet on phones (WhatsApp etc.), WhatsApp text link everywhere."""
    b64 = base64.b64encode(file.read_bytes()).decode()
    mime = "video/mp4" if file.suffix == ".mp4" else "image/jpeg"
    wa = "https://wa.me/?text=" + urllib.parse.quote(text)
    components.html(f"""
<div style="display:flex;gap:8px;font-family:sans-serif">
<button id="s{key}" style="flex:1;padding:10px;border:0;border-radius:10px;background:#111;color:#FFD21F;font-weight:700;cursor:pointer">
📤 Share</button>
<a href="{wa}" target="_blank" style="flex:1;text-align:center;padding:10px;border-radius:10px;background:#FFD21F;color:#111;font-weight:700;text-decoration:none;border:2px solid #111">
💬 WhatsApp</a></div>
<script>
document.getElementById('s{key}').onclick = async () => {{
  const r = await fetch('data:{mime};base64,{b64}'); const blob = await r.blob();
  const f = new File([blob], '{file.name}', {{type: '{mime}'}});
  if (navigator.canShare && navigator.canShare({{files:[f]}})) {{
    await navigator.share({{files:[f], text: {json.dumps(text)}}});
  }} else {{ const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download='{file.name}'; a.click(); }}
}};
</script>""", height=52)

def create_awareness_pack(run_dir):
    buffer = io.BytesIO()
    root = Path(run_dir)

    allowed_files = {
        "poster_phone.jpg",
        "poster_A4.pdf",
        "poster_A4.png",
        "poster_bw_check.jpg",
        "carousel.pdf",
        "reel.mp4",
        "reel_cover.jpg",
        "reel_captions.srt",
        "reel_script.txt",
        "alt_text.txt",
        "share_text.txt"
    }

    with zipfile.ZipFile(
        buffer,
        "w",
        zipfile.ZIP_DEFLATED
    ) as archive:

        for lang in LANGUAGES:
            folder = root / lang

            if not folder.is_dir():
                continue

            for file in folder.iterdir():
                if not file.is_file():
                    continue

                if (
                    file.name in allowed_files
                    or (
                        file.name.startswith("carousel_")
                        and file.suffix == ".jpg"
                    )
                ):
                    archive.write(
                        file,
                        file.relative_to(root)
                    )

    return buffer.getvalue()
run_dir = st.session_state.get("run")
if run_dir and Path(run_dir, "report.json").exists():
    rep = json.loads(Path(run_dir, "report.json").read_text(encoding="utf-8"))
    a = rep["analysis"]
    st.divider()
    st.subheader(f"🔎 {a['scam_name']}")
    m1, m2, m3 = st.columns(3)
    m1.metric("Scam type", a["scam_type"].replace("_", " "))
    m2.metric("Details removed", sum(rep["redaction_counts"].values()))
    m3.metric("Made in", f"{rep['seconds_total']} s")
    st.divider()
    st.subheader("🛡️ Safety & Privacy Report")

    counts = rep.get("redaction_counts", {})
    image_scan = rep.get("image_scan") or {}
    issues = rep.get("safety_issues", {})

    total_issues = sum(
        len(v) for v in issues.values()
    )

    personal_details = sum(
        v for k, v in counts.items()
        if k != "links_disabled"
    )

    s1, s2, s3, s4 = st.columns(4)

    s1.metric(
        "Personal Details Removed",
        personal_details
    )

    s2.metric(
        "Unsafe Links Disabled",
        counts.get("links_disabled", 0)
    )

    s3.metric(
        "QR Codes Detected",
        image_scan.get("qr_codes_blurred", 0)
    )

    s4.metric(
        "Safety Violations Detected",
        total_issues
    )

    if total_issues == 0:
        st.success(
            "No violations detected by automated safety checks."
        )
    else:
        st.error("Safety validation failed.")
        st.stop()

    st.caption(
        "Automated checks may not detect every personal detail."
    )

    st.divider()
    with st.expander("What the studio understood (and what it removed)"):
        st.markdown(f"**Hook:** {a['hook']}  \n**Targets:** {a['targets']}")
        st.markdown("**Warning signs:** " + " · ".join(s["text"] for s in a["warning_signs"]))
        st.markdown("**What to do:** " + " · ".join(s["text"] for s in a["actions"]))
        st.json(rep["redaction_counts"])
        if rep.get("image_scan"):
            st.json(rep["image_scan"])
        st.text_area("Input after redaction", rep["redacted_input"], height=140, disabled=True)
        st.subheader("📦 Complete Awareness Pack")

    st.caption(
        "Download generated posters, reels, carousel slides, "
        "captions and WhatsApp messages together."
    )

    st.download_button(
        label="⬇️ Download Complete Awareness Pack",
        data=create_awareness_pack(run_dir),
        file_name="EnfoldAI_Awareness_Pack.zip",
        mime="application/zip",
        use_container_width=True,
        key="complete_awareness_pack"
    )
    for lang in rep["languages"]:
        d = Path(run_dir) / lang
        share = (d / "share_text.txt").read_text(encoding="utf-8") if (d / "share_text.txt").exists() else ""
        alt = (d / "alt_text.txt").read_text(encoding="utf-8") if (d / "alt_text.txt").exists() else ""
        st.markdown(f"### {LANGUAGES[lang]['native']} · {LANGUAGES[lang]['name']}")
        cols = st.columns(3)
        if (d / "poster_phone.jpg").exists():
            with cols[0]:
                st.image(str(d / "poster_phone.jpg"), caption="Poster (phone)")
                st.caption(f"Alt text: {alt}")
                share_button(d / "poster_phone.jpg", share, f"p{lang}")
                st.download_button("⬇️ A4 print PDF", (d / "poster_A4.pdf").read_bytes(), "EnfoldAI_poster_A4.pdf",
                                   key=f"a4{lang}")
        if (d / "reel.mp4").exists():
            with cols[1]:
                st.video(str(d / "reel.mp4"))
                share_button(d / "reel.mp4", share, f"r{lang}")
                st.download_button("⬇️ Reel MP4", (d / "reel.mp4").read_bytes(), "EnfoldAI_reel.mp4", key=f"rv{lang}")
        slides = sorted(d.glob("carousel_*.jpg"))
        if slides:
            with cols[2]:
                i = st.slider("Carousel slide", 1, len(slides), 1, key=f"sl{lang}")
                st.image(str(slides[i - 1]), caption=f"Slide {i}/{len(slides)}")
                share_button(slides[0], share, f"c{lang}")
                st.download_button("⬇️ Carousel PDF", (d / "carousel.pdf").read_bytes(), "EnfoldAI_carousel.pdf",
                                   key=f"cp{lang}")
        st.text_area("WhatsApp message", share, height=80, key=f"t{lang}")
