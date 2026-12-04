"""Vertical 9:16 reel: hook in the first seconds, voiceover with matching captions, one action at the end."""
from __future__ import annotations

import asyncio
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import imageio_ffmpeg

from .config import LANGUAGES, UI
from .render import Renderer, reel_frame

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
GAP = 0.35  # silence after each scene, seconds


def plan(c: dict) -> list[dict]:
    """Scenes: hook (with the fake message) -> signs -> action -> official help."""
    ui = UI[c["lang"]]
    scenes = [{"kind": "lure", "spoken": c["hook_spoken"]}]
    for i, s in enumerate(c["signs"][:3], 1):
        scenes.append({"kind": "sign", "item": s, "n": i, "total": min(3, len(c["signs"])), "spoken": s["spoken"]})
    scenes.append({"kind": "action", "spoken": c["actions"][0]["spoken"]})
    scenes.append({"kind": "help", "spoken": ui["end_spoken"]})
    return scenes


async def _tts(text: str, voice: str, out: Path, rate: str):
    import edge_tts

    await edge_tts.Communicate(text, voice, rate=rate).save(str(out))


def _duration(path: Path) -> float:
    p = subprocess.run([FFMPEG, "-i", str(path), "-f", "null", "-"], capture_output=True, text=True,
                       encoding="utf-8", errors="ignore")
    times = re.findall(r"time=(\d+):(\d+):([\d.]+)", p.stderr)
    if not times:
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", p.stderr)
        times = [m.groups()] if m else [("0", "0", "3")]
    h, m, s = times[-1]
    return int(h) * 3600 + int(m) * 60 + float(s)


def _chunks(text: str, max_words: int = 6) -> list[str]:
    """Split a spoken line into short caption chunks, keeping punctuation."""
    words = text.split()
    if len(words) <= max_words + 2:
        return [text]
    n = -(-len(words) // max_words)
    size = -(-len(words) // n)
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size)]


def make_reel(r: Renderer, c: dict, scam_type: str, outdir: Path, rate: str = "+5%") -> dict:
    lang = c["lang"]
    voice = LANGUAGES[lang]["voice"]
    if c.get("audience") == "elders":
        rate = "-10%"  # slower, calmer voice for parents and grandparents
    outdir = Path(outdir).resolve()
    work = outdir / "_reel"
    work.mkdir(parents=True, exist_ok=True)
    scenes = plan(c)

    # 1. voice for every scene
    async def all_tts():
        await asyncio.gather(*[_tts(s["spoken"], voice, work / f"a{i}.mp3", rate) for i, s in enumerate(scenes)])

    # Playwright owns this thread's event loop, so speak in a separate thread.
    with ThreadPoolExecutor(1) as ex:
        ex.submit(asyncio.run, all_tts()).result()
    durs = [_duration(work / f"a{i}.mp3") + GAP for i in range(len(scenes))]
    total = sum(durs)

    # 2. frames: one per caption chunk, timed by its share of the spoken characters
    lines, t, k = [], 0.0, 0
    captions_srt = []
    for i, (s, d) in enumerate(zip(scenes, durs)):
        chunks = _chunks(s["spoken"])
        weights = [max(len(ch), 1) for ch in chunks]
        for ch, wgt in zip(chunks, weights):
            cd = d * wgt / sum(weights)
            img = work / f"f{k:03d}.png"
            reel_frame(r, c, scam_type, s, ch, (t + cd) / total, img)
            lines.append(f"file '{img.name}'\nduration {cd:.3f}")
            captions_srt.append((t, t + cd, ch))
            t += cd
            k += 1
    lines.append(f"file '{img.name}'")  # concat demuxer needs the last frame twice
    (work / "frames.txt").write_text("\n".join(lines), encoding="utf-8")

    # 3. audio track with short pauses between scenes
    ins, filt = [], []
    for i in range(len(scenes)):
        ins += ["-i", str(work / f"a{i}.mp3")]
        filt.append(f"[{i}:a]apad=pad_dur={GAP}[p{i}]")
    filt.append("".join(f"[p{i}]" for i in range(len(scenes))) + f"concat=n={len(scenes)}:v=0:a=1[a]")
    audio = work / "voice.m4a"
    subprocess.run([FFMPEG, "-y", *ins, "-filter_complex", ";".join(filt), "-map", "[a]", "-c:a", "aac",
                    "-b:a", "64k", str(audio)], check=True, capture_output=True)

    # 4. video: small file that plays on any phone
    out = outdir / "reel.mp4"
    subprocess.run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(work / "frames.txt"), "-i", str(audio),
                    "-vf", "fps=25,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
                    "-tune", "stillimage", "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(out)],
                   check=True, capture_output=True, cwd=str(work))

    # 5. captions file (for players / accessibility) and the script
    def ts(x):
        h, rem = divmod(x, 3600)
        m, s = divmod(rem, 60)
        return f"{int(h):02d}:{int(m):02d}:{s:06.3f}".replace(".", ",")

    srt = "\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{txt}\n" for i, (a, b, txt) in enumerate(captions_srt, 1))
    (outdir / "reel_captions.srt").write_text(srt, encoding="utf-8")
    (outdir / "reel_script.txt").write_text("\n".join(s["spoken"] for s in scenes), encoding="utf-8")
    # keep a cover image, drop the working files
    first = work / "f000.png"
    from PIL import Image
    Image.open(first).convert("RGB").save(outdir / "reel_cover.jpg", "JPEG", quality=82)
    for f in work.iterdir():
        f.unlink()
    work.rmdir()
    return {"file": out, "seconds": round(total, 1), "scenes": len(scenes)}
