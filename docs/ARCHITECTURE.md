# Architecture

```
WebView UI (assets/web)  ── JSON bridge ──  MainActivity (main process)
                                              │ intents, private files
                  ┌───────────────┬───────────┴───┬──────────────────┐
              Bot0 :bot0      Bot1 :bot1      Bot2 :bot2      TermService :term
              CPython + discord.py, one foreground service each    console commands
```

* **Python**: Chaquopy (CPython 3.11 inside the APK). No Termux, server or PC.
* **One process per bot**: Stop ends the whole interpreter, a crash stays contained,
  and CPU/memory are measured per bot. Limit: 3 bots (add a `Bot3` to raise it).
* **State**: each bot writes `run/slotN/state.json`; logs go to `logs/<project>.log`.
* **Runner** (`python/studio/runner.py`): runs your `main.py`, hooks `discord.Client.start`
  to stop, reload and change presence from the UI, and masks secrets in logs.
* **UI**: HTML in a locked-down WebView with CodeMirror 6, instead of Jetpack Compose,
  so the screens could be tested before delivery. Native code is plain Kotlin.
* **Extending**: add a cog to `assets/modules/` and an entry in `catalog.json`.

## Android limits
* Android and phone makers may kill background apps. A foreground service, wake lock and
  unrestricted battery make it much more reliable, but nothing guarantees 24/7 uptime.
* The phone must stay powered and online. Bots do not start by themselves after a reboot.
* Packages with compiled code can't be installed on the phone. Add them to the `pip`
  block in `app/build.gradle.kts` and rebuild (only if Chaquopy has a build of them).
* Voice features are not included.
* `specialUse` foreground services are fine for sideloading; Google Play would review them.
* Project code is not sandboxed: it can read this app's data, including other secrets.

## Presence
Bots can set online status, activity type and text. Images, buttons and timers belong to
Rich Presence on a user account, which a bot token cannot control.
