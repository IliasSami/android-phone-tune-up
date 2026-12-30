---
name: android-phone-tune-up
description: Safely audit, debloat, speed up and clean an Android phone over USB (ADB), without root, with a backup and one-step undo for every change. Use this whenever someone wants to connect, optimize, clean, debloat, organize or speed up an Android phone or tablet, asks why it is slow, hot, full or draining, wants bloatware or duplicate files removed, or mentions ADB tweaks, RAM, swap, storage or developer settings, even if they never say "debloat". Also has an optional guide for building custom Android home screen widgets without Android Studio; use it when they ask for a widget.
---

# Android phone tune-up

A phone holds someone's money, photos and only way to be reached. A tune-up is worth a little speed, and a broken phone costs far more, so this skill trades cleverness for being reversible: look first, ask, change a little, check, and always keep the way back.

`scripts/tuneup.py` (Python 3, standard library, needs `adb`) does the risky parts and enforces the rules below. Prefer it to hand-typed commands. Without `--yes` it only prints what it would do.

## Workflow

1. **Connect.** The owner turns on Developer options and USB debugging, then taps Allow on the phone. Check `adb devices`. With two phones connected, name one with `--serial`.
2. **Audit, read-only.** `tuneup.py audit --out DIR`. This is also the backup, so make a new folder for each phone and session.
3. **Rate.** Get the community list, then sort this phone's own packages:
   ```bash
   curl -sLo uad.json https://raw.githubusercontent.com/Universal-Debloater-Alliance/universal-android-debloater-next-generation/main/resources/assets/uad_lists.json
   python3 scripts/tuneup.py rate DIR --uad uad.json
   ```
   Lists describe other phones. Read each description and compare with `packs/`, which holds packages disabled and checked on real devices.
4. **Look for the real cause.** Usually it is storage above 80%, a few heavy apps, or a long screen timeout, not bloatware. See `references/what-helps.md`.
5. **Ask once, clearly.** Show one table: change, benefit, risk, tag. `[SAFE]` for what you recommend, `[REVIEW]` for apps some people use, `[DO NOT TOUCH]` for the core. Put personal files and installed apps in a separate list that only the owner decides on. Wait for a clear yes.
6. **Apply only what was approved.** `tuneup.py apply DIR --packages list.txt --settings settings.txt --yes`. It works in groups of seven, checks SIMs, Wi-Fi, cameras, NFC, sound and crashes after each, and turns a group back on if something broke.
7. **Files, if approved.** `dupes` writes `remove-list.tsv`. Read it, delete lines you doubt, show the owner, then `remove`. Each file is copied to the computer and compared before it is deleted.
8. **Restart, then verify.** Ask before restarting. The owner unlocks the phone and enters any SIM PIN; only then run `tuneup.py verify DIR`.
9. **Report.** Before and after numbers, what was skipped, what you could not test, and how to undo. Say plainly that memory looks best right after a restart.

## Rules, and why

- **Approval before every kind of change.** A yes for packages is not a yes for deleting files.
- **`pm disable-user`, never uninstall.** Disabling is undone with one command; a removed system app may need a factory reset.
- **The undo is written before the change.** If the cable drops halfway, `restore.sh` is already correct. A setting that was "null" is deleted on undo, not set to the word null.
- **Never disable** the launcher, SystemUI, Settings, phone, IMS, modem or carrier packages, any keyboard in use (keep Gboard as a spare), camera, biometrics, Play Services, Play Store, WebView, updates, or app locks. The script refuses these.
- **Personal files are the owner's.** Report sizes, not contents. Never touch identity papers, recovery codes, banking or wallet apps.
- **Stop for a call, and do not fight the owner for the screen.** Check both before sending taps.
- **Never type a PIN or password, and do not work around a lock screen.**
- **No root, no bootloader unlock, no kernel promises.** Unlocking wipes the phone and can break banking apps. Say what cannot be changed.
- **Say when a phone no longer gets security updates.** That matters more than speed, above all if it holds banking apps.

## Read when needed

| File | When |
|---|---|
| `references/what-helps.md` | Choosing changes: what makes a difference, what is a myth |
| `references/pitfalls.md` | Before writing your own ADB commands, or when a result looks odd |
| `packs/*.txt` | The phone is a OnePlus on OxygenOS 11 or a Nothing/CMF phone, or you need starter settings |
| `widgets/SKILL.md` | **Optional.** Only if the owner asks for a home screen widget |
