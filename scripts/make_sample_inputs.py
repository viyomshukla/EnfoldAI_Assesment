"""Create the image and audio sample inputs. All content is invented for this demo:
no real people, numbers, brands or recordings.

  python scripts/make_sample_inputs.py
"""
import asyncio
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

INPUTS = Path(__file__).resolve().parent.parent / "inputs"

# 1. A fake "cashback" chat screenshot that contains a QR code (UPI/QR scam).
qr = cv2.QRCodeEncoder.create().encode("http://cashback-reward-claim.example/pay?amt=2000")
qr = cv2.resize(qr, (qr.shape[1] * 8, qr.shape[0] * 8), interpolation=cv2.INTER_NEAREST)
qr = cv2.copyMakeBorder(qr, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=255)
qr_path = INPUTS / "_qr.png"
cv2.imwrite(str(qr_path), qr)

CHAT = f"""<html><body style="margin:0;font-family:Arial,sans-serif;background:#e9e4dc;width:540px">
<div style="background:#2f4f4f;color:#fff;padding:18px 20px;font-size:20px">◀ &nbsp; +91 81234 56789</div>
<div style="padding:18px">
<div style="background:#fff;border-radius:10px;padding:14px;margin:10px 60px 10px 0;font-size:18px">
Congratulations! 🎉 You have won ₹2,000 cashback from your UPI app Diwali offer.</div>
<div style="background:#fff;border-radius:10px;padding:14px;margin:10px 60px 10px 0;font-size:18px">
Scan this QR code and enter your UPI PIN to RECEIVE the money in your account. Offer valid only 30 minutes!
<img src="{qr_path.as_uri()}" style="display:block;width:260px;margin-top:10px"></div>
<div style="background:#fff;border-radius:10px;padding:14px;margin:10px 60px 10px 0;font-size:18px">
If any problem, call customer support 9123456780. - Team Rewards</div>
</div></body></html>"""

html = INPUTS / "_chat.html"
html.write_text(CHAT, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 540, "height": 900})
    page.goto(html.as_uri())
    page.screenshot(path=str(INPUTS / "04_screenshot_qr_cashback.png"), full_page=True)
    b.close()
html.unlink()
qr_path.unlink()

# 2. A Hindi voice note of a scripted fake "electricity department" call.
CALL = ("नमस्ते, मैं बिजली विभाग से बोल रहा हूँ। आपका पिछले महीने का बिल अपडेट नहीं हुआ है, "
        "इसलिए आज रात साढ़े नौ बजे आपकी बिजली काट दी जाएगी। अगर कनेक्शन बचाना है तो अभी "
        "मेरे पर्सनल नंबर नौ आठ सात छह पाँच चार तीन दो एक शून्य पर कॉल करें, और जो ऐप मैं भेज रहा हूँ "
        "उसे डाउनलोड करके दस रुपये का भुगतान करें। जल्दी कीजिए, समय बहुत कम है।")


async def speak():
    import edge_tts
    await edge_tts.Communicate(CALL, "hi-IN-MadhurNeural").save(str(INPUTS / "05_voice_note_electricity.mp3"))

asyncio.run(speak())
print("Created:", *sorted(x.name for x in INPUTS.iterdir()), sep="\n  ")
