# EnfoldAI Scam Studio

**Make the warning travel as fast as the scam.** EnfoldAI Scam Studio takes a scam, or a story about one, and produces a **poster**, a **carousel** and a **reel** in Hindi, English and other Indian languages. The outputs are made to be forwarded in family WhatsApp groups. Personal details are removed and links are disabled automatically. The only advice given is official: **1930**, **cybercrime.gov.in** and **Chakshu on Sanchar Saathi**.

<p align="center">
<img src="samples/01_sms_kyc/hi/poster_phone.jpg" width="200">
<img src="samples/03_advisory_digital_arrest/ta/poster_phone.jpg" width="200">
<img src="samples/04_screenshot_qr_cashback/hi/carousel_02.jpg" width="200">
<img src="samples/06_victim_story_loan_app/te/poster_phone.jpg" width="200">
</p>
<p align="center"><b>Browse every output: <a href="samples/README.md">samples gallery</a> · Watch the <a href="demo/enfoldai_demo.mp4">90-second demo video</a></b></p>

Nothing is edited by hand. One input produces every output in under a minute.

---

## What works

| | Status | What it produces |
|---|---|---|
| **A. Reel** | ✅ | 9:16 MP4 (720×1280), about 25–40 s. The hook is spoken in the first seconds over a recreated fake message. A voiceover in the chosen language plays with matching burned-in captions, plus a `.srt` file. It ends on one action: call 1930. Each reel is about 0.5 MB. |
| **B. Carousel** | ✅ | 7 slides (1080×1350 JPG) plus one PDF: cover → what the scam message looks like → one warning sign per slide → what to do → official help. Each slide has one idea and at most about 12 words. |
| **C. Static poster** | ✅ | A phone poster (1080×1350 JPG) and an **A4 print PDF + PNG**. A greyscale proof checks it still reads when photocopied. |

**Inputs (5 types):** typed text (SMS, WhatsApp message, job offer, victim's story), a **screenshot** (chat, fake website, QR code), a **call recording or WhatsApp voice note**, a text file, and a **news or advisory link**.
The studio works out the **scam type** (from a fixed list of 11), the **hook**, **2–4 warning signs**, **who it targets** and **what to do**.

**Languages (9):** English, hHindi, Tamil, Bengali, Marathi, Telugu, Kannada, Gujarati and Malayalam, each with its own native voice and font. English and Hindi also work fully offline from a reviewed knowledge base.
**Audiences:** family, elders, youth, shopkeepers. The tone and examples change with the audience (needs an AI key). The **elders** version also changes the design: text starts 15% larger, the poster shows 2 warning signs instead of 3, reel captions are bigger and the voice is slower. Compare `samples/01_sms_kyc` with `samples/07_sms_kyc_for_elders`.
**Sharing:** in the web app, **📤 Share** opens the phone's share sheet with the actual image or video file (Web Share API), and **💬 WhatsApp** opens a ready-made forward. Every output folder also contains `share_text.txt` and `alt_text.txt`.

---

## How to run

Requires Python 3.10+ (developed on 3.11, Windows).

```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
copy .env.example .env            # optional: add ANTHROPIC_API_KEY, GEMINI_API_KEY or GROQ_API_KEY
```

**Web app**
```bash
streamlit run app.py
```

**Command line**
```bash
python -m enfold inputs/01_sms_kyc.txt --lang hi,en
python -m enfold inputs/04_screenshot_qr_cashback.png --lang hi,en,ta --audience shopkeepers
python -m enfold inputs/05_voice_note_electricity.mp3 --lang hi,bn --formats reel,poster
python -m enfold "https://example.org/advisory-article" --lang hi
python -m enfold "Your parcel is on hold, pay Rs 25 at ..." --lang hi,en
```
Outputs go to `output/<run>/<lang>/`.

**Demo video:** [`demo/enfoldai_demo.mp4`](demo/enfoldai_demo.mp4) was recorded automatically by `scripts/record_demo.py`, which drives the real web app in a headless browser: a pasted SMS, then a QR-code screenshot.

**Regenerate the samples:** `python scripts/make_sample_inputs.py` (creates the screenshot and voice-note inputs), then `python scripts/make_samples.py --force`.

### AI engine
`enfold/llm.py` uses whichever key is in `.env`:

| Key | Text and scripts | Screenshots | Audio |
|---|---|---|---|
| `ANTHROPIC_API_KEY` (Claude) | ✅ | ✅ | – |
| `GEMINI_API_KEY` | ✅ | ✅ | ✅ |
| `GROQ_API_KEY` | ✅ gpt-oss-120b | ✅ qwen3.8 | ✅ Whisper large-v3 |
| *none* | ✅ curated EN + HI, keyword classifier | – | – |

The voiceover uses Microsoft Edge neural voices (`edge-tts`, no key needed). The video is encoded with the ffmpeg build that ships inside `imageio-ffmpeg`.

---

## How it works

```
INPUT ──► EXTRACT ──────► REDACT ──────────► ANALYZE ─────────► SCRIPT ──────────► RENDER ─────────► SHARE
text      vision OCR,     numbers, UPI,      scam type (fixed   per language &    HTML templates →  share sheet,
image     QR decode,      accounts, cards,   list), hook,       audience; short   Chromium: poster, WhatsApp link,
audio     speech-to-text, names, IFSC, PAN;  2–4 signs, target, lines + spoken    carousel, reel    A4 PDF,
URL       article text    links → hxxp[.]    actions            lines             frames + TTS +    alt text
                          QR & faces blurred                    final safety pass ffmpeg
```

| File | Role |
|---|---|
| `enfold/extract.py` | Reads each input type: screenshot (vision model + QR decode), audio (Whisper or Gemini), URL (article text) |
| `enfold/redact.py` | Removes personal details with regex rules (phone, UPI, card/Aadhaar, account, IFSC, PAN, email, names) and defangs links. Detects and blurs QR codes and faces with OpenCV. Runs a final check on generated text |
| `enfold/analyze.py` | Structured analysis (JSON schema) grounded in the vetted scam list, then localized scripts for each language and audience. Falls back to curated text |
| `enfold/knowledge.py` | 11 scam types with reviewed English and Hindi warning signs and actions |
| `enfold/render.py` + `templates/` | HTML/CSS layouts drawn by headless Chromium with bundled Noto fonts |
| `enfold/reel.py` | Plans the scenes, voices each one, cuts captions, encodes with ffmpeg |
| `app.py` | Streamlit studio |

---

## Safety rules

- **Personal details** are removed twice: from the input before anything is written, and from every generated line before rendering. Names the model spots in the input are masked too. `report.json` records *how many* items were removed, never the values.
- **Links** are disabled: `https://xyzbank-kyc-verify.in/update` becomes `hxxp://xyzbank-kyc-verify[.]in/update`. Only `cybercrime.gov.in` and `sancharsaathi.gov.in` stay readable.
- **QR codes and faces** in screenshots are detected and blurred. The QR payload is decoded, defanged and used as evidence. **The input image is never reused in an output.** The scam message is recreated as a generic chat bubble from the redacted text.
- **No real logos, faces or deepfakes.** All icons are simple line drawings made for this project, and the prompts forbid brand names.
- **Warning signs only.** Prompts and curated text describe how to *recognise* a scam, never how to run one.
- **Official advice only.** The help block (1930 · cybercrime.gov.in · Chakshu on Sanchar Saathi) is a fixed template. A model never writes it.
- **Data:** every input in `inputs/` was written by our team or generated by our scripts. The voice note is synthetic, and the numbers and names in it are invented.

## Tests

```bash
python -m unittest discover tests -v
```
There are 12 checks. They cover phone, UPI, email, card, Aadhaar, account, IFSC, PAN and name redaction, link defanging, and making sure official domains and 1930 are kept. They check that the QR code in the sample screenshot is detected and defanged, that every language has every interface string, and that the knowledge base stays within the word limits. They scan **every sample file for leaked personal details or live links**, and confirm every reel ends on the 1930 action.

## Inclusive by design
- **Scripts render correctly.** Chromium shapes the text with bundled **Noto Sans Devanagari, Tamil, Bengali, Telugu, Kannada, Gujarati and Malayalam** fonts, so conjuncts and matras come out right. PIL and ffmpeg's text drawing were avoided because they break these scripts.
- Pictures first, few words, and a large icon on every slide. A shrink-to-fit step keeps long translations inside the frame.
- **Strong contrast** (black, yellow and white) that **reads in black and white** (`poster_bw_check.jpg`). Meaning is never carried by **red vs green**: warning signs and actions use different shapes and icons (⚠ vs ✓).
- Every reel has a **voiceover and captions**. Every poster has **alt text**, and the poster HTML carries an ARIA label.
- **No victim-blaming and no stereotypes.** The scammer is the subject of every sentence ("They ask…", "Real jobs never…").
- **Small files for cheap phones:** reels are about 0.5 MB, slides about 80 KB, and the phone poster about 130 KB.

---

## Samples

**[Open the visual gallery →](samples/README.md)**

`samples/<input>/` holds the outputs for each input, with one folder per language plus `report.json` (what was understood and removed):

| Input | Kind | Scam found | Languages · audience | Removed automatically |
|---|---|---|---|---|
| `01_sms_kyc.txt` | SMS text | Fake bank KYC update | Hindi, English · family | 1 link, 1 phone number, name |
| `02_whatsapp_job_offer.txt` | WhatsApp text | Fake job / task scam | Hindi, English · youth | UPI ID, phone number, name |
| `03_advisory_digital_arrest.txt` | Advisory text | "Digital arrest" | Hindi, English, **Tamil** · elders | – |
| `04_screenshot_qr_cashback.png` | **Screenshot with QR code** | UPI / QR scam | Hindi, English · shopkeepers | 2 phone numbers; QR decoded, defanged and blurred |
| `05_voice_note_electricity.mp3` | **Hindi voice note** | Fake electricity bill | Hindi, English, **Bengali** · family | phone number spoken in the call |
| `01_sms_kyc.txt` → `07_sms_kyc_for_elders` | Same SMS, **elders version** | Fake bank KYC update | Hindi · elders (bigger text, fewer items, slower voice) | as 01 |
| `06_victim_story_loan_app.txt` | Victim's story | Fake instant-loan app | Hindi, English, **Marathi, Telugu, Kannada, Gujarati, Malayalam** · family | – |

These samples were generated with the Groq engine (`openai/gpt-oss-120b` for text, `qwen/qwen3.8-27b` for screenshots, `whisper-large-v3` for audio). Run `python scripts/make_samples.py --force` to regenerate them (and `python scripts/make_gallery.py` for the gallery), or run `python scripts/rerender.py samples/*` to redraw them from the saved scripts without any AI call.

Every output carries the name **EnfoldAI**.
