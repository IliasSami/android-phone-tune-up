---
name: android-home-widgets
description: Build, sign, install and test a custom native Android home screen widget from the command line, without Android Studio, Gradle or an internet permission. Use when someone wants their own Android widget (clock, tasks, calendar, countdown, streak, rotating or stacked views), or wants to fix one that is blank, frozen, cut off or gone.
---

# Android home screen widgets

Optional part of `android-phone-tune-up`; it also works alone. `starter/` is a small working widget app: two views in one widget that turn by themselves, and a tap on the right edge turns at once.

## Workflow

1. **Agree on the one question it answers**, for example "what is next?". Two or three views at most, each readable in two seconds.
2. **Copy the starter** out of this folder. Change the package name in the manifest, the Java folder and the `package` line. The name is permanent: another name is another app.
3. **Get the tools once:** `./get-tools.sh ~/android-widget-tools`. It downloads from Google and Maven Central and checks each checksum. Needs Java 11+, macOS or Linux.
4. **Build:** `./build.sh ~/android-widget-tools`. The first build makes a signing key in `signing/`. **Back up that folder and never publish it.** Without it the phone refuses updates, and a reinstall erases the widget's data.
5. **Test the logic off the phone.** Keep dates, sorting and text in plain Java with no Android imports, and test midnight, month ends, empty and very long text.
6. **Install, with the owner's yes:** `adb install -r widgets.apk`. Then they hold the home screen, choose Widgets, and drag it out. An app cannot place it silently.
7. **Test on the phone:** each tap, a resize, light and dark wallpaper, 12 and 24 hour time, a restart, and a screenshot of each view.

## What a widget can do

The launcher draws it from `RemoteViews`, so only some views exist and no code of yours runs while it is shown.

| Need | Use |
|---|---|
| A ticking time | `TextClock` or `Chronometer`. Never an alarm each minute |
| Views that turn alone | `ViewFlipper` with `autoStart`. Build a new one on each update so its timer restarts after a tap |
| "Next view" on tap | A broadcast carrying the next index in each view. The launcher never tells the app which view is showing |
| Free drawing, own fonts | Draw a `Bitmap` at the widget's size and set it on an `ImageView`, with a `contentDescription` for TalkBack |
| Fresh data | Redraw on an event: a job that watches the calendar, one alarm for the next change, time and time zone broadcasts |
| Typing | Not possible inside. A tap opens a small dialog activity |

## Traps

- **Each `PendingIntent` needs its own request code.** Extras do not make two intents different, so buttons end up doing the same thing. Use `FLAG_IMMUTABLE | FLAG_UPDATE_CURRENT`.
- **Size:** in portrait it is `OPTION_APPWIDGET_MIN_WIDTH` by `OPTION_APPWIDGET_MAX_HEIGHT`. Some launchers report 0 at first; have a default. Redraw in `onAppWidgetOptionsChanged`.
- **Bitmaps share one memory limit** (about 1.5 screens for the whole widget). Several large pictures make it blank with no crash in your app.
- **`updatePeriodMillis` is at least 30 minutes** and only a safety net.
- **An alarm is lost on restart.** `APPWIDGET_UPDATE` arrives after the unlock: set the next alarm there.
- **Exact alarms** need a permission and are for reminders. For "redraw at midnight" an ordinary alarm is enough.
- **Hiding the app in the launcher can remove its widgets from the home screen**, and a force stop can freeze them. If they vanish, check the hidden apps first, unhide, and add them again. Do not uninstall: the saved data is still there.
- **Give each widget its own `previewLayout`**, or the picker shows an empty box.

## Good manners

- Ask for the fewest permissions. With no `INTERNET` permission the owner can trust that calendar and tasks stay on the phone.
- No `allowBackup` for private data unless the owner wants it, and `VISIBILITY_PRIVATE` on notifications.
- Use the system corner radius, 48 dp for each tap area, and real contrast. Never show state by color alone.
- Holidays and other yearly data run out. Write the last covered date in the code and say it to the owner.
- Only bundle fonts whose licence allows it, and keep the licence file.
