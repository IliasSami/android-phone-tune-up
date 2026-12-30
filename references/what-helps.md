# What helps, and what does not

Work from the top. Numbers are from two tune-ups in December 2026; expect others on your phone.

| Change | Effect seen | Notes |
|---|---|---|
| Clear app caches: `pm trim-caches 999G` | 8.7 GB back on a phone that was 84% full | Keeps logins, chats and photos. Apps rebuild caches, so it is no weekly ritual |
| Old installers and exact duplicates | 1.6 GB | Duplicates are exact only if the hash matches; equal size is not enough |
| Screen timeout from 30 to 2 minutes | Battery and safety | Check it first: it is often forgotten at 30 minutes |
| Disable loggers, factory-test and telemetry apps | A few hundred MB of memory at most | Some return because the system marks them persistent. Say so |
| Animation scales at 0.5 | Feels faster | It is a feeling, not speed |
| Wi-Fi and Bluetooth scanning off | Small battery gain | Indoor location gets less exact |
| `cmd package compile -m speed-profile -a` | Smoother app starts | 5 to 30 minutes, warms the phone. Run it in the background while charging |
| A restart | Swap 1.7 GB to 0.2 GB | Partly temporary; do not sell it as a saving |

## Leave these alone

- **Task killers and "RAM cleaners".** Android fills memory on purpose. Killing apps makes them start again and costs battery.
- **Swap.** Its size is set by the maker. Some phones offer a "RAM boost" in Settings; more is not always faster, and a change needs a restart. Without root nothing else can be tuned.
- **Forced high refresh rate, GPU rendering or disabled HW overlays.** They cost battery and can break video.
- **`compile -m speed -a`.** Everything compiled in full uses much more storage. Keep it for two to four daily apps. One very large messenger took over four minutes alone.
- **Battery "calibration", kernel tweaks, build.prop edits.** Myths, or impossible on a locked phone.

## Camera ports (GCam)

Only if asked. A port suits a chip and Android version, not a brand. Keep the old APK, compare the signing certificate before updating, and judge by same-scene photos taken with both. Do not use the front camera in tests: the owner may be in view. Other camera apps often lose video stabilisation, so keep the maker's camera for video.

## Third-party apps

Never disable them yourself. Point out, for the owner to decide: apps installed from outside the store that may install others, free "unblock" VPNs, several apps for one job. `dumpsys usagestats` may have been reset, so "never used" is not proof.
