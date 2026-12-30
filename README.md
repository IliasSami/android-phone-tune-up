# Android phone tune-up

A [Claude Code](https://claude.com/claude-code) skill that audits, debloats and cleans an Android phone over USB. No root. Every change is backed up first and can be undone with one command.

It grew out of real tune-ups of two phones, a CMF Phone 1 and a OnePlus Nord N10 5G, including the mistakes: see [pitfalls](references/pitfalls.md).

## What it does

- **Audits first, read-only:** storage, memory, battery, apps and settings.
- **Disables, never uninstalls:** it refuses to touch the core, such as the launcher, phone, keyboard in use, camera and Play Services.
- **Checks after every seven apps:** SIMs, Wi-Fi, cameras, NFC, sound, crashes. If something breaks, it turns that group back on.
- **Removes only exact duplicates and old installers you approve,** after copying them to your computer and comparing them.
- **Writes `restore.sh` and `changelog.md` before each change.**
- **Optional:** [build your own home screen widgets](widgets/SKILL.md) without Android Studio.

## Install

```bash
git clone https://github.com/IliasSami/android-phone-tune-up ~/.claude/skills/android-phone-tune-up
```

Then connect your phone and ask Claude Code to "tune up my Android phone". You need Python 3 and [`adb`](https://developer.android.com/tools/releases/platform-tools), with USB debugging allowed on the phone.

To let the widget guide start by itself too:

```bash
ln -s ~/.claude/skills/android-phone-tune-up/widgets ~/.claude/skills/android-home-widgets
```

## Use the tool without Claude

```bash
python3 scripts/tuneup.py audit --out my-phone
python3 scripts/tuneup.py apply my-phone --settings packs/settings-balanced.txt
python3 scripts/tuneup.py apply my-phone --settings packs/settings-balanced.txt --yes
python3 scripts/tuneup.py verify my-phone
python3 scripts/tuneup.py restore my-phone --yes
```

Without `--yes`, nothing is changed. The snapshot folder describes your phone, so do not publish it.

## Tests

```bash
python3 -m unittest discover tests
```

They run against a pretend phone, so no device is needed.

## Limits

The package lists were each checked on one phone and one software version. Makers change things, so read before you approve. No warranty: you are responsible for your own device.

Package ratings come from the separate [Universal Android Debloater list](https://github.com/Universal-Debloater-Alliance/universal-android-debloater-next-generation) (GPL-3.0), which is downloaded when needed and not included here.

## License

[MIT](LICENSE)
