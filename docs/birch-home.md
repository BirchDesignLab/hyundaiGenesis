# Birch Home on the E543 virtual board

Birch is a new Home app for the [PC workbench](head-unit-vm.md). It runs inside Android 2.3.4. The owner uses navigation, radio and climate most often, so these are directly accessible on Home. The original apps still handle the full screens. The fourth requirement, rear camera operation, remains untested.

**Scope.** The car runs E483. This experiment uses a disposable copy of the E543 environment, with a virtual tuner, panel and GPS. No vehicle installation path, hardware speedup or safety conclusion follows from these results.

## Results on one PC · 2027-01-01

**Warm All Menus took 370 ms with Birch and 971 ms with factory Home.** The Home shortcuts reappeared in 331 ms and 553 ms respectively. These are medians of 20 taps in each direction per launcher on the [parked test](#measure-a-round-trip) below. The shorter waits were 62% and 40%. First launch still took several seconds. [V]

| Boot in test order | First All Menus | First return | Warm All Menus median | Warm return median |
|---|---:|---:|---:|---:|
| Birch | 2,559 ms | 382 ms | 372 ms | 332 ms |
| Factory | 3,080 ms | 431 ms | 974 ms | 540 ms |
| Factory | 2,574 ms | 445 ms | 960 ms | 558 ms |
| Birch | 2,258 ms | 337 ms | 361 ms | 329 ms |

All four boots used stock maps, factory Dalvik, AV off and the same simulated position. Each had one system server, one navigation start and the same 3,220 virtual card reads. The last run differed in read order. Every round reached both targets. Birch requests a transition without animation and avoids requesting navigation startup when a preview is already present. This comparison measures the combined effect of the launcher changes. It does not isolate the cause or establish faster app execution. Earlier December trials used a different workbench and timing procedure. [V]

**Driving with FM.** In a separate run on edited roads, G45 reached all three checkpoints on the 495 m simulated trip from Geddes Road to Leforge Road. The VM supplied 64 fixes in Drive, peaked at 46.8 km/h and returned to Park. The panel went from day to night and back. The guest read all 54 edited bytes in both Milk and Night. Among 85 roughly one-second samples, the G45 rectangle had 53 distinct images, the clock header had two, and the entire FM 98.7 panel stayed identical. This is a content check. It does not measure frame rate. [V]

The same session showed FM 98.7, a seek to 100.1, AM 1010, AUX, AV off, all three finishes and the original apps. This recording preceded the change that avoids duplicate navigation startup requests. In a second edited run with that change, the preview kept moving after visits to All Menus and full-screen G45. The map turned onto Leforge Road, changed from night back to day in Park and reached all three checkpoints. Jade and FM 100.1 persisted through visits to Climate and Setup. [V]

These short trials cannot establish endurance. The [intermittent stock Android crash](head-unit-vm.md#traced-stock-failure) remains open. The simulated tuner supplies no sound and the Climate screen has no live cabin data. [V]

## Try it

The [existing VM lab](head-unit-vm.md#repeat-locally) needs its verified virtual card and the complete stock update directory. The additional build uses a local JDK and Ghidra distribution. The Windows test used JDK 25 and Ghidra 12.2 with their bundled libraries. Replace the three paths below. The commands run offline.

```text
python -I scripts/gen4lab/vm/home/build.py --jdk "JDK_DIRECTORY" --ghidra "GHIDRA_DIRECTORY"
python -I scripts/gen4_live.py "UPDATE" --stock --birch --drive
```

The first command creates the app declarations and copies the portable JNI header under `private/gen4/arm-lab/home/`. Run it again after changing the manifest or Java bridge. The VM compiles the ARM code on every boot. Omit `--birch` for factory Home. The choice of launcher is independent of the virtual map card. For edited roads, replace `--stock` with `--recipe private/gen4/experiments/EXPERIMENT/recipe.json`.

1. Wait for the G45 preview on the left. Press **AV** on the virtual front panel to bring up FM without leaving Home. Use **Seek +** and watch the marker move along the dial.
2. Tap **Copper** to switch to **Jade**, then **Glacier**, then Copper again. This changes Home only. The finish lasts for the session.
3. Tap the dial to open the tuner, or choose **FM** or **AM** directly. Tap the house in the upper left of the factory app to return. **Media** on the virtual panel opens AUX.
4. The map opens full-screen G45. **All Menus**, **Climate** and **Setup** open their original apps. The Climate screen shows the cabin with the system off. The VM supplies no temperatures or fan state.
5. With the map on Home, use **Start drive** for the [short trip](head-unit-vm.md#drive-on-factory-home). Use **Lights** to see G45 change its palette in Automatic mode. The longer `--tour` checks are specific to the factory radio tile.

## What runs in Android

G45 binds to a specific launcher component and delivers a bitmap through Android Binder. Its foreground checks also name the launcher activity. [R] The [new app](../scripts/gen4lab/vm/home/) implements those interfaces with original code. The bound service checks the navigation app UID, hands the latest bitmap to the UI thread and asks Android to redraw. A single Android View draws the preview at its native **396 × 395** size, the clock, radio dial and touch targets on an 800 × 480 Canvas. The desktop displays the ordinary VM framebuffer. [V]

The app listens for radio, AUX and AV power events. An FM widget value can be a formatted string. A cached station alone does not establish that AV is on. The knob, seek keys, presets and simulated signals still belong to the [virtual front panel and tuner](head-unit-vm.md#radio-and-media-on-home). No audio is produced.

The [boot archive](../scripts/gen4lab/vm/board.py) gives Android a temporary app directory. It links the other packages to the original read-only mount and supplies Birch in place of the launcher APK and its precompiled code. Android starts with empty data. Birch has no shared UID or requested permissions. Its two generated entries use an ephemeral development identity and the legacy v1 JAR format for this guest. The native library lives only in the virtual boot archive. The original app, system disk, map download and Android package checks are unchanged. The next ordinary boot uses the original launcher.

## Measure a round trip

For each launcher, use **Save frame** to capture Home after the map appears, with AV off and the default finish. Capture **All Menus** at the top of the grid after every icon has appeared. Keep the private RGB565 files. Use the same grid reference for both launchers on the same board. Older grids with inactive Music or AUX icons will fail the match.

```text
python -I scripts/gen4_live.py "UPDATE" --stock --measure-home "FACTORY_HOME.rgb565" "GRID.rgb565"
python -I scripts/gen4_live.py "UPDATE" --stock --birch --measure-home "BIRCH_HOME.rgb565" "GRID.rgb565"
```

The [timer](../scripts/gen4lab/vm/response.py) runs on the desktop. Each boot stays parked, waits for the first navigation preview and allows ten more seconds for startup. It taps All Menus at (465, 409) and the house at (34, 30). The interval includes a 70 ms press, VM scheduling, rendering, framebuffer publication and sampling. It ends at the first exact RGB565 match in the target region. The grid check covers both rows of icons. The Home check covers the three shortcuts, excluding the variable map and clock. It measures when those controls are visible. It cannot tell when the map was refreshed, when the next tap would be accepted or when a desktop window finished repainting.

Each private session contains `response.json` with all 22 timings and the medians for rounds 1–10. Round 0 measures first use separately. Check `complete`, the two matched raw frames and the separate VM `report.json`. A timeout or early guest exit fails the timing test. A VM failure can still fail a complete timing run.
