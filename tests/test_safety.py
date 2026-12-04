"""Safety and consistency checks.   Run:  python -m unittest discover tests -v"""
import glob
import json
import unittest
from pathlib import Path

from enfold.config import LANGUAGES, UI
from enfold.icons import ICONS
from enfold.knowledge import SCAMS, classify_offline
from enfold.redact import defang, leaks, redact_text, scan_image

ROOT = Path(__file__).resolve().parent.parent


class Redaction(unittest.TestCase):
    def check(self, raw, must_not_contain, must_contain=()):
        out, _ = redact_text(raw)
        for s in must_not_contain:
            self.assertNotIn(s, out, f"leaked {s!r} in {out!r}")
        for s in must_contain:
            self.assertIn(s, out)
        self.assertEqual(leaks(out), [], out)
        return out

    def test_phone_formats(self):
        for p in ["9876543210", "+91 98765 43210", "+91-98765-43210", "098765 43210", "987-654321-0",
                  "+919876543210", "1800 123 4567"]:
            self.check(f"Call {p} now", [p])

    def test_upi_email(self):
        self.check("Pay to rahul.k@okaxis or 98765@ybl, mail help@fake-bank.com",
                   ["rahul.k@okaxis", "98765@ybl", "help@fake-bank.com"])

    def test_bank_identifiers(self):
        self.check("A/c 123456789012, card 4111 1111 1111 1111, Aadhaar 2345 6789 0123, IFSC SBIN0001234, "
                   "PAN ABCDE1234F, a/c XX4521",
                   ["123456789012", "4111 1111", "2345 6789", "SBIN0001234", "ABCDE1234F", "XX4521"])

    def test_names(self):
        self.check("Dear Sunita Sharma, officer Rahul Verma will call. I am Priya from HR. मेरा नाम अमित है",
                   ["Sunita", "Rahul Verma", "Priya", "अमित"], ["[name]"])
        out, _ = redact_text("Mr Kapoor called", extra_names=["Kapoor"])
        self.assertNotIn("Kapoor", out)

    def test_links_defanged(self):
        out = self.check("Update at https://sbi-kyc.in/upd?id=1 or www.fake-sbi.co.in or bit.ly/x9",
                         ["https://sbi-kyc.in", "www.fake-sbi.co.in", "bit.ly/x9"])
        self.assertIn("hxxps://sbi-kyc[.]in", out)
        self.assertEqual(defang("http://fake-sbi.in"), "hxxp://fake-sbi[.]in")

    def test_official_and_safe_text_kept(self):
        out = self.check("Call 1930 or visit cybercrime.gov.in and sancharsaathi.gov.in. Fee Rs 25,000. OTP 4521",
                         [], ["1930", "cybercrime.gov.in", "sancharsaathi.gov.in", "Rs 25,000"])
        self.assertNotIn("[.]", out)


class Images(unittest.TestCase):
    def test_qr_detected_and_defanged(self):
        shot = ROOT / "inputs" / "04_screenshot_qr_cashback.png"
        if not shot.exists():
            self.skipTest("run scripts/make_sample_inputs.py first")
        r = scan_image(shot)
        self.assertEqual(r["qr"], 1)
        self.assertTrue(all("[.]" in p for p in r["qr_payloads"]))


class Content(unittest.TestCase):
    def test_every_language_has_every_ui_string(self):
        keys = set(UI["en"])
        for lang in LANGUAGES:
            self.assertEqual(keys - set(UI[lang]), set(), lang)
            self.assertIn("1930", UI[lang]["call"])
            self.assertIn("cybercrime", UI[lang]["end_spoken"])  # spoken form may say "dot"

    def test_knowledge_base_complete(self):
        for sid, s in SCAMS.items():
            self.assertIn(s["icon"], ICONS)
            for lang in ("en", "hi"):
                self.assertEqual(len(s[lang]["signs"]), 3, (sid, lang))
                self.assertEqual(len(s[lang]["actions"]), 2, (sid, lang))
                for icon, text in s[lang]["signs"] + s[lang]["actions"]:
                    self.assertIn(icon, ICONS)
                    self.assertLessEqual(len(text.split()), 12, text)

    def test_offline_classifier(self):
        self.assertEqual(classify_offline("CBI officer says you are under digital arrest"), "digital_arrest")
        self.assertEqual(classify_offline("Scan QR to receive cashback, enter UPI PIN"), "upi_qr")
        self.assertEqual(classify_offline("Part time job, like videos and earn daily"), "job_task")


class Samples(unittest.TestCase):
    def test_no_personal_details_or_live_links_in_samples(self):
        files = [f for f in glob.glob(str(ROOT / "samples" / "**" / "*"), recursive=True)
                 if f.endswith((".json", ".txt", ".srt", ".md"))]
        for f in files:
            self.assertEqual(leaks(Path(f).read_text(encoding="utf-8")), [], f)

    def test_samples_carry_brand_and_official_help(self):
        for rep in glob.glob(str(ROOT / "samples" / "*" / "report.json")):
            r = json.loads(Path(rep).read_text(encoding="utf-8"))
            self.assertEqual(r["brand"], "EnfoldAI")
            for lang in r["languages"]:
                d = Path(rep).parent / lang
                script = (d / "reel_script.txt").read_text(encoding="utf-8")
                self.assertIn("1930", script.splitlines()[-1])  # the reel always ends on the 1930 action
                self.assertTrue((d / "poster_A4.pdf").exists() and (d / "reel.mp4").exists())


if __name__ == "__main__":
    unittest.main()
