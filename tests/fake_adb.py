#!/usr/bin/env python3
"""A pretend phone for the tests. State lives in $FAKE/phone.json, its files in $FAKE/sdcard."""
import hashlib, json, os, re, shlex, shutil, sys
F = os.environ["FAKE"]; J = os.path.join(F, "phone.json")
a = sys.argv[1:]
if a == ["devices"]:
    print("List of devices attached\nFAKE1\tdevice"); sys.exit()
a = a[2:]                                   # drop -s SERIAL
with open(J) as f: s = json.load(f)
local = lambda p: F + p
if a[0] == "get-state": print("device"); sys.exit()
if a[0] == "pull": shutil.copy2(local(a[2]), a[3]); sys.exit()
c = a[1]; w = shlex.split(c.split(" 2>/dev/null")[0])
def out(x): print(x, end="" if x.endswith("\n") else "\n")
if c.startswith("pm list packages"):
    off = set(s["off"])
    pool = {"-e": [p for p in s["system"] + s["user"] if p not in off], "-d": sorted(off), "-s": s["system"], "-3": s["user"]}[w[3]]
    out("\n".join("package:" + p for p in pool))
elif w[:2] == ["pm", "disable-user"]:
    if w[-1] not in s["stubborn"]: s["off"].append(w[-1])
elif w[:2] == ["pm", "enable"]: s["off"] = [p for p in s["off"] if p != w[-1]]
elif w[:2] == ["settings", "list"]: out("\n".join(f"{k}={v}" for k, v in s["set"][w[2]].items()))
elif w[:2] == ["settings", "get"]: out(s["set"][w[2]].get(w[3], "null"))
elif w[:2] == ["settings", "put"]: s["set"][w[2]][w[3]] = w[4]
elif w[:2] == ["settings", "delete"]: s["set"][w[2]].pop(w[3], None)
elif c == "dumpsys telephony.registry":
    out(f"Phone Id=0\n mCallState={s['call']}\n mServiceState={{mVoiceRegState=0(IN_SERVICE)}}\n")
elif c == "dumpsys media.camera": out(f"Number of camera devices: {0 if 'com.oem.breakscamera' in s['off'] else 4}")
elif c == "dumpsys wifi": out("Wi-Fi is enabled")
elif c == "dumpsys user": out("State: RUNNING_UNLOCKED")
elif c == "dumpsys role": out("name=android.app.role.SMS\nholders=com.example.sms\nname=android.app.role.SYSTEM_AUTOMOTIVE_PROJECTION\nholders=com.example.car")
elif c.startswith("service check"): out(f"Service {w[2]}: found")
elif c.startswith("pidof com.android"): out("100")
elif c.startswith("cmd package resolve-activity"): out("priority=0\ncom.example.homeapp/.Main")
elif c.startswith("cat /proc/meminfo"): out("MemTotal: 5767168 kB\nMemAvailable: 1310720 kB\nSwapTotal: 3145728 kB\nSwapFree: 1048576 kB")
elif c.startswith("ls -A1"): out("\n".join(sorted(os.listdir(local("/sdcard")))))
elif w and w[0] == "find":
    fs = [os.path.join(r, f) for r, _, x in os.walk(local(w[1])) for f in x]
    out(str(len(fs)) if "wc -l" in c else "\n".join(f"{os.path.getsize(f)} {f[len(F):]}" for f in sorted(fs)))
elif w and w[0] == "sha256sum":
    if os.path.exists(local(w[1])): out(hashlib.sha256(open(local(w[1]), "rb").read()).hexdigest() + "  " + w[1])
elif w and w[0] == "rm": os.remove(local(w[1]))
with open(J, "w") as f: json.dump(s, f)
