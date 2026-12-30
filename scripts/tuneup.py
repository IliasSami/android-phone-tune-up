#!/usr/bin/env python3
"""Safe Android tune-up over ADB. Standard library only.

  tuneup.py audit   --out DIR [--serial S]        read-only snapshot and summary
  tuneup.py rate    DIR [--uad FILE]              sort system packages into tiers (read-only)
  tuneup.py apply   DIR [--packages F] [--settings F] [--yes]
  tuneup.py verify  DIR                           compare the phone with the snapshot
  tuneup.py restore DIR [--yes]                   undo every recorded change
  tuneup.py dupes   DIR                           find exact duplicates and installers (read-only)
  tuneup.py remove  DIR --list F [--yes]          back up, verify, then delete reviewed files

Without --yes, apply, restore and remove only print what they would do.
"""
import argparse, collections, hashlib, json, os, re, shlex, subprocess, sys, time

ADB = os.environ.get("ADB", "adb")
WAIT = float(os.environ.get("TUNEUP_WAIT", "4"))
GROUP = 7

# Never disabled, whatever a public list says.
PROTECTED = [re.compile(p) for p in (
    r"^android$", r"^com\.android\.(systemui|settings|phone|server|shell|bluetooth|nfc|se|vending|keychain|certinstaller|"
    r"externalstorage|permissioncontroller|packageinstaller|networkstack|wifi|cellbroadcast\w*|carrierconfig|mms|webview|"
    r"location|inputdevices|providers|companiondevicemanager|captiveportallogin|vpndialogs|mtp|internal)(\.|$)",
    r"^com\.google\.android\.(gms|gsf|webview|networkstack|permissioncontroller|packageinstaller|modulemetadata|"
    r"documentsui|providers|ext|configupdater|cellbroadcast\w*|captiveportallogin)(\.|$)",
    r"^com\.google\.android\.inputmethod\.latin$", r"^com\.mediatek\.", r"^vendor\.", r"^org\.codeaurora\.ims",
    r"^com\.(qualcomm|qti)\..*(ims|ril|telephony|uim|cne|location|radio|networksetting|simsettings|timeservice|dpm)",
    r"launcher", r"\.camera(\.|$)", r"applocker|privatespace", r"overlay", r"(^|\.)(ota|fota|systemupdate|updater)(\.|$)",
    r"\.(security|coreservice|faceunlock|biometrics?|ses|config|orm|sdcardservice|opbackup|securitycenter)$",
    r"^com\.android\.(stk|managedprovisioning)$", r"^com\.(oneplus|nothing|samsung|miui|xiaomi|oppo|vivo|motorola)$", r"\.knox\.")]
ALLOWED = {"com.android.providers.partnerbookmarks"}
SENSITIVE = re.compile(r"passport|(^|[^a-z])nid([^a-z]|$)|licen[cs]e|visa|statement|invoice|medical|emergency.?kit|recovery", re.I)
SNAPSHOT = ("enabled.txt", "disabled.txt", "system.txt", "settings-global.txt", "settings-secure.txt", "settings-system.txt")


def die(msg):
    sys.exit("STOP: " + msg)


def adb(serial, *args, timeout=120):
    return subprocess.run([ADB, "-s", serial, *args], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          errors="replace", timeout=timeout)


def sh(serial, cmd, timeout=120):
    """Run on the phone. Output is always read to the end: cutting some dumpsys reports short crashes their service."""
    r = adb(serial, "shell", cmd, timeout=timeout)
    if re.search(r"device .*(not found|offline|unauthorized)", r.stderr):
        die(r.stderr.strip())
    return r.stdout.replace("\r", "")


def devices():
    out = subprocess.run([ADB, "devices"], capture_output=True, text=True).stdout
    return [l.split("\t")[0] for l in out.splitlines() if l.endswith("\tdevice")]


def path(d, name):
    return os.path.join(d, name)


def lines(file):
    with open(file, encoding="utf-8", errors="replace") as f:
        return [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#")]


def write(file, text):
    with open(file, "w", encoding="utf-8") as f:
        f.write(text)


def load(d):
    if not os.path.exists(path(d, "state.json")):
        die(f"no snapshot in {d}; run audit first")
    for n in SNAPSHOT:
        if not os.path.exists(path(d, n)):
            die(f"snapshot file {n} is missing; run audit into a new folder")
    if not lines(path(d, "enabled.txt")) or not lines(path(d, "settings-global.txt")):
        die("the snapshot is empty; run audit into a new folder")
    with open(path(d, "state.json")) as f:
        s = json.load(f)
    if s["serial"] not in devices():
        die("the phone of this snapshot is not connected (or USB debugging is not allowed)")
    return s


def save(d, s):
    write(path(d, "state.json"), json.dumps(s, indent=1))
    write_undo(d, s)


def packages(serial, flag=""):
    return sorted(l[8:] for l in sh(serial, f"pm list packages {flag} --user 0").splitlines() if l.startswith("package:"))


def health(serial):
    reg, h = sh(serial, "dumpsys telephony.registry"), {}
    h["call"] = bool(re.search(r"mCallState=[12]", reg))
    service = []
    for block in re.split(r"Phone Id=", reg)[1:]:
        m = re.search(r"mServiceState=.*?mVoiceRegState=(\d)", block)
        service.append(m.group(1) if m else "?")
    h["sim"] = sh(serial, "getprop gsm.sim.state").strip()
    h["service"] = ",".join(service)
    m = re.search(r"number of camera devices: *(\d+)", sh(serial, "dumpsys media.camera"), re.I)
    h["cameras"] = int(m.group(1)) if m else None
    h["wifi"] = "enabled" in "".join(re.findall(r"Wi-Fi is \w+", sh(serial, "dumpsys wifi"))[:1])
    for s in ("fingerprint", "nfc", "bluetooth_manager", "audio"):
        h[s] = ": found" in sh(serial, f"service check {s}")
    for p in ("com.android.systemui", "com.android.phone"):
        h[p] = bool(sh(serial, f"pidof {p}").strip())
    h["crashes"] = sh(serial, "logcat -b crash -d").count("FATAL EXCEPTION")
    return h


def worse(before, now):
    bad = [k for k in ("wifi", "fingerprint", "nfc", "bluetooth_manager", "audio", "com.android.systemui", "com.android.phone")
           if before.get(k) and not now.get(k)]
    if (before.get("cameras") or 0) > (now.get("cameras") or 0):
        bad.append("cameras")
    for i, s in enumerate(before.get("service", "").split(",")):
        after = now.get("service", "").split(",")
        if s == "0" and (i >= len(after) or after[i] != "0"):
            bad.append(f"SIM {i + 1} service")
    if now["crashes"] > before["crashes"]:
        bad.append("new app crashes")
    return bad


def steady(serial, before):
    """Services restart by themselves, so a problem counts only if it is still there after three looks."""
    for _ in range(3):
        now = health(serial)
        bad = worse(before, now)
        if not bad:
            return now, []
        time.sleep(WAIT)
    return now, bad


def write_undo(d, s):
    q = shlex.quote
    out = ["#!/bin/bash", "# Undo every change recorded by tuneup.py. Restart the phone afterwards.",
           f"S={q(s['serial'])}; fail=0", '[ "$(adb -s "$S" get-state 2>/dev/null)" = device ] || { echo "Phone not connected"; exit 1; }',
           'A(){ adb -s "$S" shell "$1" < /dev/null || fail=1; }']
    log = ["# Changes", "", "Full undo: `./restore.sh`, then restart the phone.", "", "| Change | Before | After | Undo (on the phone's shell) |", "|---|---|---|---|"]
    for p in s["packages"]:
        cmd = f"pm enable --user 0 {p}"
        out.append("A " + q(cmd)); log.append(f"| {p} | enabled | disabled | `{cmd}` |")
    for ns, k, old, new in s["settings"]:
        cmd = f"settings delete {ns} {k}" if old is None else f"settings put {ns} {k} {q(old)}"
        out.append("A " + q(cmd)); log.append(f"| {ns} {k} | {'not set' if old is None else old} | {new} | `{cmd}` |")
    out.append('[ $fail = 0 ] && echo "Restored. Restart the phone." || { echo "Finished with errors"; exit 1; }')
    if s["files"]:
        log += ["", "## Removed files", "", "Verified copies are in `removed-files/`.", "", "| File | Identical copy that stays on the phone |", "|---|---|"]
        log += [f"| {a} | {b or 'none (installer)'} |" for a, b in s["files"]]
    write(path(d, "restore.sh"), "\n".join(out) + "\n"); os.chmod(path(d, "restore.sh"), 0o755)
    write(path(d, "changelog.md"), "\n".join(log) + "\n")


def cmd_audit(a):
    found = devices()
    serial = a.serial or (found[0] if len(found) == 1 else None)
    if serial not in found:
        die(f"{len(found)} phones ready; connect one, or choose it with --serial")
    if os.path.exists(path(a.out, "state.json")):
        die("that folder already has a snapshot; use a new one")
    os.makedirs(a.out, exist_ok=True)
    prop = lambda k: sh(serial, f"getprop {k}").strip()
    for name, flag in (("enabled.txt", "-e"), ("disabled.txt", "-d"), ("system.txt", "-s"), ("user-apps.txt", "-3")):
        write(path(a.out, name), "\n".join(packages(serial, flag)) + "\n")
    for ns in ("global", "secure", "system"):
        write(path(a.out, f"settings-{ns}.txt"), sh(serial, f"settings list {ns}"))
    for name, cmd in {"display.txt": "wm size; wm density", "meminfo.txt": "cat /proc/meminfo", "memory-apps.txt": "dumpsys meminfo",
                      "battery.txt": "dumpsys battery", "storage.txt": "df -h /data; dumpsys diskstats", "dexopt.txt": "dumpsys package dexopt"}.items():
        write(path(a.out, name), sh(serial, cmd, timeout=180))
    s = {"serial": serial, "health": health(serial), "packages": [], "settings": [], "files": []}
    save(a.out, s)
    mem = dict(re.findall(r"^(\w+): +(\d+) kB", "\n".join(lines(path(a.out, "meminfo.txt"))), re.M))
    gb = lambda k: f"{int(mem.get(k, 0)) / 1048576:.1f} GB"
    df = [l for l in lines(path(a.out, "storage.txt")) if "%" in l and not l.startswith("Filesystem")]
    print(f"{prop('ro.product.manufacturer')} {prop('ro.product.model')}, Android {prop('ro.build.version.release')}, "
          f"patch {prop('ro.build.version.security_patch')}, chip {prop('ro.board.platform')}, bootloader locked: {prop('ro.boot.flash.locked') or 'unknown'}")
    print(f"packages: {len(lines(path(a.out, 'enabled.txt')))} enabled, {len(lines(path(a.out, 'disabled.txt')))} disabled")
    print(f"memory: {gb('MemAvailable')} free of {gb('MemTotal')}; swap: {gb('SwapFree')} free of {gb('SwapTotal')}")
    print("storage:", df[0] if df else "unknown")
    print("health:", json.dumps(s["health"]))
    print("snapshot:", a.out)


def in_use(serial):
    """Packages that currently do a job for the person: home, keyboards, phone, messages."""
    home = sh(serial, "cmd package resolve-activity --brief -c android.intent.category.HOME -a android.intent.action.MAIN").splitlines()
    ids = sh(serial, "settings get secure enabled_input_methods").split(":") + [sh(serial, "settings get secure default_input_method")] + home[-1:]
    keep = {v.strip().split("/")[0] for v in ids}
    for key in ("dialer_default_application", "sms_default_application", "assistant"):
        keep.add(sh(serial, f"settings get secure {key}").strip().split("/")[0])
    role = ""
    for l in sh(serial, "dumpsys role").splitlines():
        role = (re.findall(r"name=([\w.]+)", l) or [role])[0]
        if not role.endswith("AUTOMOTIVE_PROJECTION"):      # Android Auto's own role: nothing else needs it
            for v in re.findall(r"holders=([\w.,]+)", l): keep.update(v.split(","))
    return keep - {"", "null"}


def refusal(p, system, keep):
    if not re.fullmatch(r"[A-Za-z][\w.]*", p):
        return "not a package name"
    if p not in system:
        return "not a system app: the owner decides about apps they installed"
    if p in ALLOWED:
        return None
    if any(r.search(p) for r in PROTECTED):
        return "protected"
    if p in keep:
        return "in use as home, keyboard, phone, messages or another default"


def cmd_rate(a):
    s = load(a.dir)
    uad = {}
    if a.uad:
        with open(a.uad) as f:
            raw = json.load(f)
        uad = raw if isinstance(raw, dict) else {x["id"]: x for x in raw}
    system, keep = set(lines(path(a.dir, "system.txt"))), in_use(s["serial"])
    tiers = collections.defaultdict(list)
    for p in lines(path(a.dir, "enabled.txt")):
        if p not in system:
            continue
        why, x = refusal(p, system, keep), uad.get(p, {})
        r = x.get("removal")
        tier = "DO NOT TOUCH" if why or r in ("Expert", "Unsafe") else {"Recommended": "CANDIDATE", "Advanced": "REVIEW"}.get(r, "UNKNOWN")
        tiers[tier].append((p, why or " ".join((x.get("description") or "").split())[:140]))
    for t in ("CANDIDATE", "REVIEW", "UNKNOWN"):
        print(f"\n## {t} ({len(tiers[t])})")
        for p, w in tiers[t]:
            print(f"{p} | {w}")
    write(path(a.dir, "do-not-touch.txt"), "\n".join(p for p, _ in tiers["DO NOT TOUCH"]) + "\n")   # apply refuses these too
    print(f"\n## DO NOT TOUCH: {len(tiers['DO NOT TOUCH'])} packages, listed in do-not-touch.txt")


def wanted_settings(file):
    out = []
    for l in lines(file):
        part = l.split(None, 2)
        if len(part) != 3 or part[0] not in ("global", "secure", "system") or not re.fullmatch(r"[\w.]+", part[1]):
            die(f"bad settings line: {l!r} (expected: namespace key value)")
        out.append(part)
    return out


def cmd_apply(a):
    s = load(a.dir); serial = s["serial"]
    system, keep, off = set(lines(path(a.dir, "system.txt"))), in_use(serial), set(packages(serial, "-d"))
    unsafe = set(lines(path(a.dir, "do-not-touch.txt"))) if os.path.exists(path(a.dir, "do-not-touch.txt")) else set()
    if a.packages and not unsafe: print("NOTE: no rating yet; run rate with --uad first for a second opinion")
    todo = []
    for p in lines(a.packages) if a.packages else []:
        why = refusal(p, system, keep) or ("rated unsafe" if p in unsafe else None)
        if why: print(f"[REFUSED] {p}: {why}")
        elif p in off: print(f"[ALREADY OFF] {p}")
        else: todo.append(p)
    sets = wanted_settings(a.settings) if a.settings else []
    if not a.yes:
        for p in todo: print("[WOULD DISABLE]", p)
        for ns, k, v in sets: print(f"[WOULD SET] {ns} {k}: {sh(serial, f'settings get {ns} {k}').strip()} -> {v}")
        return print("\nNothing changed. Show this to the owner, then add --yes.")
    before = health(serial)
    if before["call"]:
        die("a call is active")
    for i in range(0, len(todo), GROUP):
        group = todo[i:i + GROUP]
        for p in group:
            s["packages"].append(p); save(a.dir, s)              # the undo exists before the change
            sh(serial, f"pm disable-user --user 0 {p}")
            if p in packages(serial, "-d"):
                print("[APPLIED]", p)
            else:
                s["packages"].remove(p); save(a.dir, s); print("[SKIPPED]", p, "(the phone refused)")
        _, bad = steady(serial, before)
        if bad:
            for p in group:
                if p in s["packages"]:
                    sh(serial, f"pm enable --user 0 {p}"); s["packages"].remove(p)
            save(a.dir, s)
            die(f"after this group: {', '.join(bad)}. The group is enabled again: {' '.join(group)}")
        print("  phone still healthy")
    for ns, k, v in sets:
        old = sh(serial, f"settings get {ns} {k}").strip()
        old = None if old == "null" else old
        if old == v:
            print(f"[ALREADY SET] {ns} {k}"); continue
        if not any(x[0] == ns and x[1] == k for x in s["settings"]):   # keep the very first value
            s["settings"].append([ns, k, old, v])
        else:
            s["settings"] = [[x[0], x[1], x[2], v] if x[:2] == [ns, k] else x for x in s["settings"]]
        save(a.dir, s)
        sh(serial, f"settings put {ns} {k} {shlex.quote(v)}")
        now = sh(serial, f"settings get {ns} {k}").strip()
        print(f"[{'APPLIED' if now == v else 'NOT KEPT'}] {ns} {k}: {old} -> {now}")
    print("undo:", path(a.dir, "restore.sh"))


def cmd_verify(a):
    s = load(a.dir); serial = s["serial"]
    if "RUNNING_LOCKED" in sh(serial, "dumpsys user"):
        print("NOTE: not unlocked since the restart. NFC, some apps and a SIM with a PIN start only after the unlock.")
    off, bad = set(packages(serial, "-d")), []
    bad += [f"{p} is enabled again" for p in s["packages"] if p not in off]
    for p in s["packages"]:
        if sh(serial, f"pidof {p}").strip():
            print(f"NOTE: {p} is disabled but still runs (the system marks it persistent)")
    for ns, k, _, new in s["settings"]:
        now = sh(serial, f"settings get {ns} {k}").strip()
        if now != new: bad.append(f"{ns} {k} is {now}, expected {new}")
    now, worse_now = steady(serial, dict(s["health"], crashes=10 ** 6))
    bad += worse_now
    print("health:", json.dumps(now))
    if now["crashes"]: print(f"NOTE: {now['crashes']} crashes in the log; check that they are not new")
    print("PROBLEMS:\n  " + "\n  ".join(bad) if bad else "ALL CHECKS PASSED")
    return 1 if bad else 0


def cmd_restore(a):
    s = load(a.dir); serial = s["serial"]
    if not a.yes:
        return print("\n".join(lines(path(a.dir, "restore.sh"))) + "\nNothing changed. Add --yes to run it.")
    for p in s["packages"]:
        sh(serial, f"pm enable --user 0 {p}")
    for ns, k, old, _ in s["settings"]:
        sh(serial, f"settings delete {ns} {k}" if old is None else f"settings put {ns} {k} {shlex.quote(old)}")
    off = set(packages(serial, "-d"))
    bad = [p for p in s["packages"] if p in off]
    bad += [f"{ns} {k}" for ns, k, old, _ in s["settings"] if sh(serial, f"settings get {ns} {k}").strip() != (old if old is not None else "null")]
    print("NOT RESTORED: " + ", ".join(bad) if bad else "Restored. Restart the phone.")
    return 1 if bad else 0


def listing(serial):
    """Folder by folder: one big find over /sdcard can end early without an error."""
    files, problems = {}, []
    tops = [t for t in sh(serial, "ls -A1 /sdcard/").splitlines() if t and t != "Android"]
    for t in tops:
        root = shlex.quote("/sdcard/" + t)
        out = sh(serial, f"find {root} -type f -exec stat -c '%s %n' {{}} + 2>/dev/null", timeout=300)
        got = 0
        for l in out.splitlines():
            m = re.match(r"(\d+) (/sdcard/.*)", l)
            if m: files[m[2]] = int(m[1]); got += 1
        count = sh(serial, f"find {root} -type f 2>/dev/null | wc -l", timeout=300).strip()
        if count.isdigit() and int(count) != got: problems.append(f"{t}: listed {got} of {count}")
    return files, problems


def phone_hash(serial, p):
    m = re.match(r"\\?([0-9a-f]{64})", sh(serial, "sha256sum " + shlex.quote(p), timeout=600))
    return m[1] if m else None


def cmd_dupes(a):
    s = load(a.dir); serial = s["serial"]
    files, problems = listing(serial)
    for p in problems: print("INCOMPLETE LIST:", p)
    by_size = collections.defaultdict(list)
    for p, n in files.items():
        if n >= 100_000: by_size[n].append(p)
    groups = collections.defaultdict(list)
    for same in by_size.values():
        if len(same) > 1:
            for p in same:
                h = phone_hash(serial, p)
                if h: groups[h].append(p)
    rows, total = ["# remove<TAB>identical copy that stays (empty for an installer). Delete any line the owner wants to keep."], 0
    for h, same in groups.items():
        for p in [x for x in same if len(same) > 1 and SENSITIVE.search(os.path.basename(x))]:
            print("LEFT ALONE (looks like a personal document):", p)
        same = [x for x in same if not SENSITIVE.search(os.path.basename(x))]    # it never stands in for another file either
        if len(same) < 2: continue
        best = sorted(same, key=lambda p: (".trashed-" in p, bool(re.search(r" ?\(\d+\)\.\w+$", p)), len(p), p))
        for p in best[1:]:
            rows.append(f"{p}\t{best[0]}"); total += files[p]
    for p, n in files.items():
        if p.lower().endswith((".apk", ".xapk", ".apks", ".apkm")): rows.append(f"{p}\t"); total += n
    write(path(a.dir, "remove-list.tsv"), "\n".join(rows) + "\n")
    print(f"{len(rows) - 1} files, {total / 1e9:.2f} GB, listed for review in {path(a.dir, 'remove-list.tsv')}. Nothing removed.")


def cmd_remove(a):
    s = load(a.dir); serial = s["serial"]; freed = 0
    with open(a.list, encoding="utf-8") as f:
        rows = [l.rstrip("\n").split("\t") for l in f if l.strip() and not l.startswith("#")]
    going = {r[0] for r in rows}
    for r in rows:
        p, stays = r[0], (r[1] if len(r) > 1 else "")
        installer = p.lower().endswith((".apk", ".xapk", ".apks", ".apkm"))
        if not p.startswith("/sdcard/") or p.startswith("/sdcard/Android/") or ".." in p.split("/"):
            print("[REFUSED] outside the shared folders:", p); continue
        if not stays and not installer: print("[REFUSED] no copy that stays is named:", p); continue
        if stays and (stays == p or stays in going): print("[REFUSED] its copy is on the list too:", p); continue
        if not a.yes: print("[WOULD REMOVE]", p, "| stays:", stays or "-"); continue
        want = phone_hash(serial, p)
        if not want: print("[SKIPPED] cannot read:", p); continue
        if stays and phone_hash(serial, stays) != want: print("[SKIPPED] the copies differ:", p); continue
        local = path(a.dir, "removed-files" + p[len("/sdcard"):]); os.makedirs(os.path.dirname(local), exist_ok=True)
        adb(serial, "pull", "-a", p, local, timeout=1800)
        h = hashlib.sha256()
        if os.path.exists(local):
            with open(local, "rb") as f:
                for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
        if h.hexdigest() != want: print("[SKIPPED] the backup does not match:", p); continue
        s["files"].append([p, stays]); save(a.dir, s)
        sh(serial, "rm " + shlex.quote(p)); freed += os.path.getsize(local)
        print("[REMOVED]" if phone_hash(serial, p) is None else "[STILL THERE]", p)
    print(f"{freed / 1e9:.2f} GB moved to {path(a.dir, 'removed-files')}" if a.yes else "\nNothing removed. Add --yes after the owner agrees.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("audit"); c.add_argument("--out", required=True); c.add_argument("--serial"); c.set_defaults(f=cmd_audit)
    for name, f in (("rate", cmd_rate), ("apply", cmd_apply), ("verify", cmd_verify), ("restore", cmd_restore), ("dupes", cmd_dupes), ("remove", cmd_remove)):
        c = sub.add_parser(name); c.add_argument("dir"); c.set_defaults(f=f)
        if name == "rate": c.add_argument("--uad")
        if name == "apply": c.add_argument("--packages"); c.add_argument("--settings")
        if name == "remove": c.add_argument("--list", required=True)
        if name in ("apply", "restore", "remove"): c.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    sys.exit(a.f(a) or 0)


if __name__ == "__main__":
    main()
