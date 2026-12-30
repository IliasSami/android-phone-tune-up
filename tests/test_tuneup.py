"""Run: python3 -m unittest discover tests   (no phone needed)"""
import json, os, stat, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__)); TOOL = os.path.join(HERE, "..", "scripts", "tuneup.py")


class Tuneup(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup)
        self.f = os.path.join(self.t.name, "phone"); os.makedirs(self.f + "/sdcard/Download"); self.d = os.path.join(self.t.name, "ws")
        bin_ = os.path.join(self.t.name, "bin"); os.makedirs(bin_)
        with open(bin_ + "/adb", "w") as f: f.write(f'#!/bin/sh\nexec "{sys.executable}" "{HERE}/fake_adb.py" "$@"\n')
        os.chmod(bin_ + "/adb", 0o755)
        self.env = dict(os.environ, FAKE=self.f, ADB=bin_ + "/adb", TUNEUP_WAIT="0", PATH=bin_ + ":" + os.environ["PATH"])
        self.phone(system=["android", "com.android.systemui", "com.oem.logger", "com.oem.tester", "com.oem.breakscamera", "com.oem.stubborn",
                           "com.example.homeapp", "com.example.keys", "com.example.sms", "com.example.car", "com.mediatek.ims", "com.oem.camera"],
                   user=["com.bank.app"], off=[], stubborn=["com.oem.stubborn"], call=0,
                   set={"global": {"window_animation_scale": "1.0"}, "secure": {"default_input_method": "com.example.keys/.K"}, "system": {"screen_off_timeout": "1800000"}})
        self.run_("audit", "--out", self.d)

    def phone(self, **kw):
        p = self.f + "/phone.json"; s = json.loads(self.read(p)) if os.path.exists(p) else {}
        s.update(kw); self.file("phone/phone.json", json.dumps(s)); return s

    def read(self, p, mode="r"):
        with open(p, mode) as f: return f.read()

    def run_(self, *a, code=0):
        r = subprocess.run([sys.executable, TOOL, *a], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr); return r.stdout + r.stderr

    def file(self, name, text):
        p = os.path.join(self.t.name, name)
        with open(p, "w") as f: f.write(text)
        return p

    def sd(self, name, data):
        p = self.f + "/sdcard/" + name; os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f: f.write(data)
        return p

    def test_dry_run_changes_nothing(self):
        before = self.phone(); out = self.run_("apply", self.d, "--packages", self.file("p", "com.oem.logger\n"), "--settings", self.file("s", "global window_animation_scale 0.5\n"))
        self.assertIn("Nothing changed", out); self.assertEqual(before, self.phone())

    def test_apply_verify_restore(self):
        start = self.phone()
        self.run_("apply", self.d, "--yes", "--packages", self.file("p", "com.oem.logger\ncom.oem.tester\n"),
                  "--settings", self.file("s", "global window_animation_scale 0.5\nglobal animator_duration_scale 0.5\n"))
        now = self.phone(); self.assertEqual(now["off"], ["com.oem.logger", "com.oem.tester"]); self.assertEqual(now["set"]["global"]["animator_duration_scale"], "0.5")
        self.assertIn("ALL CHECKS PASSED", self.run_("verify", self.d))
        self.run_("restore", self.d, "--yes"); self.assertEqual(self.phone(), start)

    def test_standalone_undo_script(self):
        start = self.phone()
        self.run_("apply", self.d, "--yes", "--packages", self.file("p", "com.oem.logger\n"), "--settings", self.file("s", "global animator_duration_scale 0.5\n"))
        subprocess.run([self.d + "/restore.sh"], env=self.env, check=True, capture_output=True); self.assertEqual(self.phone(), start)

    def test_second_apply_keeps_first_value(self):
        start = self.phone()
        for v in ("60000", "120000"): self.run_("apply", self.d, "--yes", "--settings", self.file("s", f"system screen_off_timeout {v}\n"))
        self.run_("restore", self.d, "--yes"); self.assertEqual(self.phone(), start)

    def test_refuses_protected_used_and_user_apps(self):
        names = ["android", "com.android.systemui", "com.mediatek.ims", "com.oem.camera", "com.example.homeapp", "com.example.keys", "com.example.sms", "com.bank.app", "x;reboot"]
        out = self.run_("apply", self.d, "--yes", "--packages", self.file("p", "\n".join(names)))
        self.assertEqual(out.count("[REFUSED]"), len(names)); self.assertEqual(self.phone()["off"], [])

    def test_refuses_what_the_public_list_calls_unsafe(self):
        uad = self.file("uad.json", json.dumps({"com.oem.logger": {"removal": "Unsafe"}, "com.oem.tester": {"removal": "Recommended"}}))
        out = self.run_("rate", self.d, "--uad", uad); self.assertIn("CANDIDATE (1)", out)
        self.run_("apply", self.d, "--yes", "--packages", self.file("p", "com.oem.logger\ncom.oem.tester\n")); self.assertEqual(self.phone()["off"], ["com.oem.tester"])

    def test_car_role_does_not_block_android_auto(self):
        self.run_("apply", self.d, "--yes", "--packages", self.file("p", "com.example.car\ncom.example.sms\n")); self.assertEqual(self.phone()["off"], ["com.example.car"])

    def test_packs_pass_the_rules(self):
        sys.path.insert(0, os.path.dirname(TOOL)); import tuneup as t
        packs = os.path.join(HERE, "..", "packs")
        for f in ("oneplus-oxygenos11.txt", "nothing-cmf.txt", "optional-apps.txt"):
            for p in t.lines(os.path.join(packs, f)): self.assertIsNone(t.refusal(p, {p}, set()), p)
        self.assertEqual(len(t.wanted_settings(os.path.join(packs, "settings-balanced.txt"))), 6)
        for p in ("com.oneplus.faceunlock", "com.oneplus.orm", "com.android.stk", "net.oneplus.launcher", "org.codeaurora.ims", "com.google.android.gms"):
            self.assertIsNotNone(t.refusal(p, {p}, set()), p)

    def test_rolls_back_a_group_that_breaks_the_camera(self):
        out = self.run_("apply", self.d, "--yes", "--packages", self.file("p", "com.oem.logger\ncom.oem.breakscamera\n"), code=1)
        self.assertIn("cameras", out); self.assertEqual(self.phone()["off"], [])

    def test_stubborn_package_is_skipped(self):
        self.assertIn("[SKIPPED]", self.run_("apply", self.d, "--yes", "--packages", self.file("p", "com.oem.stubborn\n")))
        self.assertNotIn("stubborn", self.read(self.d + "/restore.sh"))

    def test_stops_during_a_call(self):
        self.phone(call=2); self.assertIn("call is active", self.run_("apply", self.d, "--yes", "--packages", self.file("p", "com.oem.logger\n"), code=1)); self.assertEqual(self.phone()["off"], [])

    def test_needs_a_real_snapshot(self):
        open(self.d + "/enabled.txt", "w").close(); self.assertIn("empty", self.run_("apply", self.d, "--yes", code=1))

    def test_duplicates_and_installers(self):
        big = os.urandom(120_000)
        a, b = self.sd("Download/it's a photo.jpg", big), self.sd("Download/it's a photo (1).jpg", big)
        apk, nid = self.sd("Download/old.apk", b"x" * 10), self.sd("Docs/passport copy.pdf", big)
        other = self.sd("Download/same size.jpg", os.urandom(120_000)); wa = self.sd("Android/media/app/photo.jpg", big)
        self.run_("dupes", self.d); lst = self.d + "/remove-list.tsv"
        self.run_("remove", self.d, "--list", lst); self.assertTrue(os.path.exists(b))
        self.run_("remove", self.d, "--list", lst, "--yes")
        self.assertEqual([os.path.exists(p) for p in (a, b, apk, nid, other, wa)], [True, False, False, True, True, True])
        self.assertEqual(self.read(self.d + "/removed-files/Download/it's a photo (1).jpg", "rb"), big)

    def test_remove_refuses_unsafe_rows(self):
        a, b = self.sd("Download/a.jpg", b"1"), self.sd("Download/b.jpg", b"2")
        rows = "/sdcard/Download/a.jpg\t\n/sdcard/Download/a.jpg\t/sdcard/Download/b.jpg\n/data/x.apk\t\n/sdcard/Android/x.apk\t\n/sdcard/../data/x.apk\t\n"
        out = self.run_("remove", self.d, "--yes", "--list", self.file("l", rows)); self.assertTrue(os.path.exists(a) and os.path.exists(b))
        self.assertEqual(out.count("[REFUSED]"), 4); self.assertIn("copies differ", out)
        both = "/sdcard/Download/a.jpg\t/sdcard/Download/b.jpg\n/sdcard/Download/b.jpg\t/sdcard/Download/a.jpg\n"
        self.assertEqual(self.run_("remove", self.d, "--yes", "--list", self.file("l", both)).count("[REFUSED]"), 2)


if __name__ == "__main__":
    unittest.main()
