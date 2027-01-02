# Birch Home · Scenic

The eight-inch screen has room for a landscape when parked and a full-size G45 preview on the road. Birch draws both inside Android 2.3.4 on the [PC workbench](head-unit-vm.md). The same bottom row stays under your fingers on every Birch page. Map, Radio, CarPlay and Climate are one tap from Home.

**Scope.** The car runs E483. This experiment uses a disposable copy of the E543 environment, with a virtual tuner, panel and GPS. No vehicle installation path, hardware speedup or safety conclusion follows from these results.

## Try it

Use the [existing VM lab](head-unit-vm.md#repeat-locally) with its verified virtual card and complete stock update directory. The Windows test used JDK 25 and Ghidra 12.2 with their bundled libraries. Replace the three paths below. The commands run offline.

```text
python -I scripts/gen4lab/vm/home/build.py --jdk "JDK_DIRECTORY" --ghidra "GHIDRA_DIRECTORY"
python -I scripts/gen4_live.py "UPDATE" --stock --birch --drive
```

Rebuild after changing the manifest, Java bridge or artwork, including when coming from the first Birch build. The first command puts the APK, JNI header and seven generated images in `private/gen4/arm-lab/home/`. The VM compiles the ARM code every boot. Omit `--birch` for factory Home. To use edited roads, replace `--stock` with `--recipe private/gen4/experiments/EXPERIMENT/recipe.json`.

| On the panel | What to try |
|---|---|
| **Home** | Tap a swatch for Forest at sunrise, Walnut at sunset or Emerald under the aurora. Tap the clock to swap analog and digital. The leaf and finish name cycle the scene on any Birch page. |
| **Radio** | Tap FM or AM to power on the virtual receiver. Drag the scale and release to tune, or use the arrows to step one channel. **Tuner** opens the original radio app. |
| **Radio → Favorites** | Tap an empty slot to save the current frequency. Tap a saved station to recall it across bands. Hold for at least 700 ms to replace it. The six slots, finish and clock choice last for the session. Factory presets are separate. |
| **Map** | Wait for G45, then use **Start drive** on the desktop. The map follows the [turn onto Leforge Road](head-unit-vm.md#drive-on-factory-home). Tap the map itself for full-screen navigation. **Lights** changes G45 in Automatic mode independently of the Birch finish. |
| **CarPlay** | The disconnected page illustrates a wired connection. **CarPlay settings** opens the factory Phone Projection Settings page. The VM showed the enable switch on. We left it unchanged. |
| **Climate** | Opens the original cabin display. The simulated car supplies no live temperatures or fan speed. The screen shows OFF. |
| **Menu** | **Appearance** previews all finishes and sets the clock. Sound, Display, Connections, Setup and All Menus open the corresponding factory screens. Use the house on those screens to return. |

To exercise the map without a window, add `--unattended --seconds 195` to the drive command. The guest then starts on the split map. The runner checks both receipt and drawing of the preview. Interactive sessions can receive it while the clock is visible. The long `--tour` radio checks still require factory Home.

## What we verified on 2027-01-01

**Menu.** A parked stock-card boot with factory Dalvik, Forest and AV off took 159 ms to show all six Menu actions on the first tap and 126 ms to return Home. The next ten round trips had medians of **120 ms in and 125 ms back**. Each includes a 70 ms press. This is a new page inside Birch. Opening the factory All Menus app is a separate action, so the [earlier comparison](#first-birch-build) answers a different question. [V]

**Tuner and apps.** We changed bands while staying in Birch, saved FM 98.7 and AM 1010, and replaced 100.1 with 104.3 by holding a slot. The virtual receiver confirmed the changes. We opened the factory tuner, settings pages and full map. The CarPlay page reached projection settings with no phone attached. Its shared phone projection signal cannot identify an iPhone by itself. The path into a live CarPlay session remains untested. [V]

**Driving.** Two 495 m trips on edited roads each reached all three checkpoints, sent 64 fixes in Drive with none skipped, reached 46.8 km/h and returned to Park. Both changed from day to night and back. Each had one Android system server and no launcher exits. The unattended run saved all eight expected captures with AV off. The interactive run kept FM 98.7 beside G45 in Emerald. Across 76 one-second samples the map had 53 distinct images while the station area and dock each stayed pixel-identical. Frame rate was unmeasured. [V]

The tuner is silent. Live phone projection, cabin signals, rear camera operation and endurance remain open. The [intermittent stock Android crash](head-unit-vm.md#traced-stock-failure) has no established cause. No factory applications were removed from the system disk.

## First Birch build

These results belong to commit `591f04b`, which had a direct All Menus shortcut and a different layout. Both launchers opened the same factory grid in this experiment.

**Warm All Menus took 370 ms with Birch and 971 ms with factory Home.** The Home shortcuts reappeared in 331 ms and 553 ms respectively. These are medians of 20 taps in each direction per launcher using the [original parked test](https://github.com/BirchDesignLab/hyundaiGenesis/blob/591f04b/docs/birch-home.md#measure-a-round-trip). The shorter waits were 62% and 40%. First launch still took several seconds. [V]

| Boot in test order | First All Menus | First return | Warm All Menus median | Warm return median |
|---|---:|---:|---:|---:|
| Birch | 2,559 ms | 382 ms | 372 ms | 332 ms |
| Factory | 3,080 ms | 431 ms | 974 ms | 540 ms |
| Factory | 2,574 ms | 445 ms | 960 ms | 558 ms |
| Birch | 2,258 ms | 337 ms | 361 ms | 329 ms |

All four boots used stock maps, factory Dalvik, AV off and the same simulated position. Each had one system server, one navigation start and the same 3,220 virtual card reads. The last run differed in read order. Every round reached both targets. Birch requests a transition without animation and avoids requesting navigation startup when a preview is already present. This comparison measures the combined effect of the launcher changes. It does not isolate the cause or establish faster app execution. Earlier December trials used a different workbench and timing procedure. [V]

**Driving with FM.** In a separate run on edited roads, G45 reached all three checkpoints on the 495 m simulated trip from Geddes Road to Leforge Road. The VM supplied 64 fixes in Drive, peaked at 46.8 km/h and returned to Park. The panel went from day to night and back. The guest read all 54 edited bytes in both Milk and Night. Among 85 roughly one-second samples, the G45 rectangle had 53 distinct images, the clock header had two, and the entire FM 98.7 panel stayed identical. This is a content check. It does not measure frame rate. [V]

The same session showed FM 98.7, a seek to 100.1, AM 1010, AUX, AV off, all three finishes and the original apps. This recording preceded the change that avoids duplicate navigation startup requests. In a second edited run with that change, the preview kept moving after visits to All Menus and full-screen G45. The map turned onto Leforge Road, changed from night back to day in Park and reached all three checkpoints. Jade and FM 100.1 persisted through visits to Climate and Setup. [V]

## What runs in Android

G45 binds to a specific launcher component and delivers a bitmap through Android Binder. Its foreground checks also name the launcher activity. [R] The [new app](../scripts/gen4lab/vm/home/) checks the navigation app UID, retains the latest bitmap and requests a redraw for new maps only when the split view is selected. A single Android View draws the preview at its native **396 × 395** size, the clock, radio dial and controls on an 800 × 480 Canvas. The desktop displays the ordinary VM framebuffer. [V]

[Scenery.java](../scripts/gen4lab/vm/home/Scenery.java) draws the mountains, trees, reflections, dial, phone and line icons at build time. The guest loads the current landscape, its matching artwork and a small sheet of previews. It draws hands, date, text, tuning scale and touch feedback from live state. The clock updates on Android's minute tick. There is no continuous animation loop.

To inspect the artwork with just a JDK, create an empty directory for the output. Run the command below from the repository root, replacing `OUTPUT_DIRECTORY` with that directory. Open `Gallery.png` to compare the three landscapes or a file such as `EmeraldTrim.png` to inspect the instruments. This step needs no firmware.

```text
java -Djava.awt.headless=true scripts/gen4lab/vm/home/Scenery.java "OUTPUT_DIRECTORY"
```

The app listens for radio, AUX and AV power events. An FM widget value can be a formatted string. A cached station alone does not establish that AV is on. During a drag the scale shows a tentative frequency. Release sends one channel request to the radio app. After release the readout follows widget updates from the receiver. Knob, seek keys, factory presets and simulated signals still belong to the [virtual front panel and tuner](head-unit-vm.md#radio-and-media-on-home).

The [boot archive](../scripts/gen4lab/vm/board.py) gives Android a temporary app directory. It links the other packages to the original read-only mount and supplies Birch in place of the launcher APK and its precompiled code. Android starts with empty data. Birch has no shared UID or requested permissions. Its two generated entries use an ephemeral development identity and the legacy v1 JAR format for this guest. The native library lives only in the virtual boot archive. The original app, system disk, map download and Android package checks are unchanged. The next ordinary boot uses the original launcher.

## Measure a round trip

Use **Save frame** with AV off after navigation is ready. Keep both RGB565 files for each launcher in its private run directory. On factory Home capture the shortcuts and then **All Menus** at the top of the grid with every icon present. In Birch capture the default Forest clock page and then **Menu**. The earlier Birch references are incompatible with Scenic.

```text
python -I scripts/gen4_live.py "UPDATE" --stock --measure-home "FACTORY_HOME.rgb565" "GRID.rgb565"
python -I scripts/gen4_live.py "UPDATE" --stock --birch --measure-home "FOREST_HOME.rgb565" "BIRCH_MENU.rgb565"
```

The [timer](../scripts/gen4lab/vm/response.py) runs on the desktop. Each boot stays parked, waits for the first navigation preview and allows ten more seconds for startup. Factory taps target All Menus at (465, 409) and the house at (34, 30). Birch taps target Menu at (733, 438) and Home at (66, 438). The timer checks the factory grid and shortcuts or the six Birch actions and selected Home dock. It excludes the clock and map.

The interval includes a 70 ms press, VM scheduling, rendering, framebuffer publication and sampling. It ends at the first exact RGB565 match in the target region. This measures when those controls are visible. It cannot tell when the map was refreshed, when the next tap would be accepted or when a desktop window finished repainting.

Each private session contains `response.json` with all 22 timings and the medians for rounds 1–10. Round 0 measures first use separately. Check `complete`, the two matched raw frames and the separate VM `report.json`. A timeout or early guest exit fails the timing test. A VM failure can still fail a complete timing run.
