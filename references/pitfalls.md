# Pitfalls that cost real time

## ADB and the shell
- **`adb shell` inside a loop eats the loop's input.** Add `< /dev/null`, or only the first line runs.
- **zsh does not split `$A` in `A="adb shell"; $A ls`.** Use a function: `A(){ adb -s SERIAL shell "$@" < /dev/null; }`. The first backup made this way was a set of empty files, so check that a backup has content.
- **Output ends in `\r\n`.** Strip `\r` before comparing.
- **A setting that prints `null` is not set.** Undo it with `settings delete`.

## Reading reports
- **Never cut `dumpsys media.camera` short** with `head` or `grep -m1`. On one phone the broken pipe crashed the camera service, which then reported 0 cameras. It came back alone in seconds, but looked like damage from the last change. Read the whole report, then search it.
- **One bad reading is not a failure.** Services restart. Look three times before undoing.
- **`dumpsys telephony.registry` lists old states too.** Read only the first `mServiceState` of each `Phone Id`.
- **Android 11 lacks some commands**, such as `cmd role`. Use `dumpsys role`.

## Files
- **`/sdcard` is a link.** `find /sdcard` finds nothing; `find /sdcard/` works. `find -printf` may not exist.
- **One big `find` can stop early without an error.** It listed 1,666 files of 19,706. Go folder by folder and compare the count.
- **Messaging apps keep their own copies.** Leave everything under `/sdcard/Android/` alone, and keep a photo whose only twin is inside a chat app: the chat may be cleaned later.
- **Check names, not only hashes.** A passport scan can be a byte-for-byte duplicate and still be in the right place.

## Restarts
- **After a restart the phone is locked and its data encrypted.** NFC, many apps and a SIM with a PIN wait for the owner. A missing NFC service at that point is normal.
- **Do not restart while a compile runs.** `cmd package compile -a` prints nothing until the end. Follow it with `dumpsys package dexopt`, and look for a `dex2oat` process before calling it stuck.

## Controlling the screen
- Read the screen with `uiautomator dump`, find a control by its text or id, then tap. Stop at the first screen you did not expect.
- Times on screen may hold a narrow no-break space (U+202F), so "9:41 AM" does not match a normal space.
- Record brightness, NFC and mobile data before you start, or you cannot say who changed them.
