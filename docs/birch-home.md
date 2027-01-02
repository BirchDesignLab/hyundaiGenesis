# Birch Home · Forest and Walnut

Birch runs inside Android 2.3.4 on the [PC workbench](head-unit-vm.md). Put Media or CarPlay beside Map, Radio and Climate. Choose a finish, clock and six favorite stations. Start the VM again and those choices come back, even if you switch between stock and edited roads.

**Scope.** The car runs E483. This experiment uses a disposable copy of the E543 environment, with a virtual tuner, panel and GPS. No vehicle installation path, hardware speedup or safety conclusion follows from these results.

## Try it

Use the [existing VM lab](head-unit-vm.md#repeat-locally) with its verified virtual card and complete stock update directory. The Windows test used JDK 25 and Ghidra 12.2 with their bundled libraries. Replace the three paths below. The commands run offline.

```text
python -I scripts/gen4lab/vm/home/build.py --jdk "JDK_DIRECTORY" --ghidra "GHIDRA_DIRECTORY"
python -I scripts/gen4_live.py "UPDATE" --stock --birch --drive
```

**Rebuild once after updating.** The APK now includes a listener for the factory display service. The first command generates the APK, compressed artwork, clock glyphs and JNI header in `private/gen4/arm-lab/home/`. Repeat after changing the manifest, Java bridge or artwork. The VM compiles the ARM code every boot. Omit `--birch` for factory Home. To use edited roads, replace `--stock` with `--recipe private/gen4/experiments/EXPERIMENT/recipe.json`.

| On the panel | What to try |
|---|---|
| **Home** | Choose Forest or Walnut. Tap the clock to swap analog and digital. Tap the leaf or name on any Birch page to switch finishes in the current light. |
| **Media** | Opens on the current music input or Bluetooth audio by default. Tap Bluetooth, USB or AUX once to request a change. Tap the record or center control to toggle playback on a supported source. CarPlay has its own connection screen. |
| **Change the fourth button** | Hold **Media** or **CarPlay** for 700 ms and release. Choose **Dock shortcut**. The same choice lives under **Menu → Personalize**. Both destinations remain in **Menu → Apps**. |
| **Radio** | Tap FM or AM to power on the virtual receiver. Drag the scale and release to tune, or use the arrows to step one channel. **Tuner** opens the original radio app. |
| **Radio → Favorites** | Tap an empty slot to save the current frequency. Tap a station to recall it across bands. Hold a slot for 700 ms to replace it. The six slots are separate from factory presets. |
| **Favorites → Edit** | Tap a station, then a destination to move or swap it. **Remove** clears the selected station. Choose **Done** to keep the changes or **Cancel** to discard them. |
| **Map** | Wait for G45, then use **Start drive** on the desktop. The map follows the [turn onto Leforge Road](head-unit-vm.md#drive-on-factory-home). Use the controls on the right to seek or play. Tap the map for full-screen navigation. Toggle **Lights** in Automatic mode. |
| **CarPlay** | Follow the USB instructions or choose **Bluetooth audio**. **CarPlay settings** opens the original Phone Projection Settings screen. |
| **Climate** | Check the driver and passenger temperatures, fan, AUTO and A/C when data is available. **Factory view** opens the original climate display. Birch only reads status. |
| **Menu** | Personalize, Sound, Display, Connections, System and Apps share the same controls. Go to **Apps → All Menus** for the original grid. The factory apps handle deeper settings. Use the house on those screens to return. |

**Profiles.** A new profile starts with Forest, the analog clock, Media and six blank slots. The default is `driver`. Add `--birch-profile evening` to keep separate choices. Names start with a lowercase letter and take up to 24 lowercase letters, digits and hyphens. Each change replaces a validated 12-byte record in `private/gen4/arm-lab/profiles/birch-NAME.bin`. The [VM host](../scripts/gen4lab/vm/preferences.py) supplies the record in the boot archive and listens for changes on a separate virtual serial port. The guest has no writable host folder. The record excludes device names, songs, active sources and climate readings. A malformed file stops startup and stays intact.

An older Emerald profile opens as Forest with the same clock, shortcut and stations. [Profile loading](../scripts/gen4lab/vm/preferences.py) converts the selection in memory. The original file stays intact until a choice changes.

**Preview.** Add `--birch-demo` for a silent player with sample titles and a cabin set to 72°F and 69°F. Tap **Preview** at the top of Media, Radio or Apple CarPlay to [try an interruption](#try-an-interruption). This mode uses the separate `preview` profile unless you name one explicitly. Ordinary boots wait for real messages from the guest services.

To exercise the map without a window, add `--unattended --seconds 195` to the drive command. The guest then starts on the split map. The runner checks both receipt and drawing of the preview. Interactive sessions can receive it while the clock is visible. The long `--tour` radio checks still require factory Home.

## Day and night

**Forest** pairs a green dial and textured leather with morning light over a lake. At night a crescent reflects below the pines and the lodge lights come on. **Walnut** pairs a Roman dial and figured wood with a sunset behind the viaduct. The lamps along the crossing throw separate reflections at night.

Choose **Menu → Personalize** to compare both scenes in the current light. **Menu → Display → Display settings** opens E543's illumination controls.

| E543 setting | Lamps off | Lamps on |
|---|---|---|
| Automatic | Day | Night |
| Daylight | Day | Day |
| Night | Night | Night |

The [listener](../scripts/gen4lab/vm/home/lighting.h) reads mode and illumination separately. Returning to Automatic uses the latest lamp state. Birch changes the scenery, instrument brightness, text, accents and dock across its pages. The phone illustration and display icons reuse the active landscape. G45 renders its own map. Birch issues no lighting or brightness commands. Before Android supplies a reading, the welcome screen and styled notice use the chosen daytime finish. [V]

## Map and audio

The navigation app supplies a **396 × 395** preview. The [audio panel](../scripts/gen4lab/vm/home/map_audio.h) uses the remaining width. Try **FM → seek forward → AM → FM**. The pointer follows the requested channel while tuning and settles on the receiver's report. Tap the frequency to open Radio. With Bluetooth audio or USB active, tap the title to open Media or use previous, play/pause and next directly on Map. A call or projection session puts the controls on hold. A source change between touch and release cancels a stale action.

The [map callback](../scripts/gen4lab/vm/home/home.c) retains the latest preview off screen. On Map it invalidates the preview rectangle. The [renderer](../scripts/gen4lab/vm/home/panel.h) checks the actual Canvas clip before taking a shortcut, since Android may combine a map update with a button press or a lighting change. A preview-only redraw covers 156,420 of 384,000 pixels, **59% less area**. This measures requested drawing area. Frame rate and CPU savings remain unmeasured.

### Opening the full map

Tap the preview or choose **Menu → Apps → Navigation**. Birch centers the last full-resolution G45 preview with the vehicle arrow at (400, 319). The [launcher](../scripts/gen4lab/vm/home/panel.h) queues the Android launch on the UI thread. The [virtual display](../scripts/gen4lab/vm/gralloc.c) keeps that frame on the panel during the initial clears and loading ring. The first real window goes straight through. Back restores the page you came from.

This works only on the Birch virtual board. The [display checks](../scripts/gen4lab/vm/navigation.h) require an intact outgoing border and dark inset. An incoming surface must be empty or contain only the small neutral ring at the center. Even a pixel outside the ring passes the frame through. A failed read or a post at least 1.1 seconds after the first skipped buffer also passes through. The compositor keeps running. There is no extra screenshot buffer or filter in the desktop viewer.

Four launches at `5f006dc` went black for 543, 423, 277 and 364 ms. With the change we opened G45 twice by day, twice by night and once through Apps on each of two boots. All ten returned to Birch with zero recorded blackouts. On the eight launches from Map, all 156,420 preview pixels matched the preceding split view. Median time to center the map was **28 ms** after release. The first G45 controls took **442–759 ms**. This preserves the picture while the Android activity starts. [V]

The [parked test](#repeat-the-comparison) now ends with a full-map round trip. In `interaction.json`, `mapLaunch.previewMs` measures release to an exact match of all 396 × 395 parked map pixels in their new position. `controlsMs` measures release to the first G45 house and zoom buttons, including a dim first frame. `blackouts` counts transitions to black in `display.tsv`. Back must restore the split Map reference. The optional `observed.birchMapHandoffs` in `report.json` records guest hold times and buffer counts from the serial log. Those times exclude the work before the first empty frame.

### Faster band changes

The [initial control tests](#control-timings) differed by 17 ms. Both builds dispatched the same tuning broadcast and logged 39 state updates for 13 requests. The E543 receiver updated its last mode twice around service startup. Then the service saved state again. A test of [both paths](../scripts/gen4lab/vm/home/panel.h) on one boot showed three updates per broadcast and one per direct request. The original pair alone cannot attribute its difference to a design change.

For a confirmed, active FM or AM station, switching to the other band now asks the factory radio service for its last station directly. The service still handles audio focus, routing and confirmation. Startup, source changes, specific frequencies and a failed service start use the original receiver. [Eligibility checks](../scripts/gen4lab/vm/home/signals.h) exclude pending requests, faults and interruptions. Both dials show a tentative value in amber until the widget reports a valid station. The split map keeps its controls in place while tuning.

| Median from release, same E543 boot | Broadcast | Direct service |
|---|---:|---:|
| Radio → service callback | 49.4 ms | 10.7 ms |
| Radio → matching station report | 171.8 ms | 126.9 ms |
| **Radio → confirmed pixels** | **204.9 ms** | **152.5 ms** |
| Map → service callback | 45.1 ms | 10.1 ms |
| Map → matching station report | 167.8 ms | 127.7 ms |
| **Map → confirmed pixels** | **189.7 ms** | **154.1 ms** |

One temporary instrumented build alternated AM → FM pairs in broadcast, direct, direct, broadcast order. Each path had 16 switches in Radio and eight in Map. All 48 reached the requested station. Times start at the virtual touch port and end at serial receipt or the first matching scanout. The regular Windows control test below also includes transfer to the viewer. The board simulates the tuner and has no audio output. [V]

Two follow-up runs kept the direct path and clipped redraws. Each confirmed all 24 switches. A station update on Map can now redraw just the right pane. Repeated reports of the same station leave the display alone. [V]

| Release to display | Forest, stock roads | Walnut, edited roads |
|---|---:|---:|
| Radio dial response, median | 34 ms | 33 ms |
| Radio confirmed, median | 144 ms | 153 ms |
| Map dial response, median | 35 ms | 38 ms |
| Map confirmed, median | 135 ms | 143 ms |
| Slowest confirmed switch | 279 ms | 270 ms |

### Drive checks

Stock and edited 495 m trips each reached three checkpoints in order, delivered 64 fixes in Drive with none missed, peaked at 46.8 km/h and returned to Park. Each kept one Android system server and one navigation start. Neither recorded a launcher exit or volume exception. The unattended stock run used ordinary Birch with AV off. It saved all eight scheduled frames and confirmed a day → night → day cycle in both G45 and Birch. The report records `birchLightListener`, `birchLightDraws` and `birchMapClipped`. [V]

On the edited trip the tuner reported FM 98.7 → 100.1 → AM 1010 → FM 100.1 on Map, then 100.3 by knob and 104.1 by wheel. Across 29 one-second samples, the left pane had 20 distinct frames. The right side below the header including its dock stayed pixel-identical. In the silent player we changed track, paused and returned to the previous track. A simulated call blocked the next press. The track returned when the call ended. Full G45 opened at night with a 0.47 s blank and a second 0.045 s blank. Back returned to Map. In factory settings, forcing Night with lamps off and Daylight with lamps on both worked. Returning to Automatic with lamps on restored night immediately. [V]

All 90 captured PNGs matched the raw edited-trip frames. A local walkthrough checked 11 pages in four finish and lighting combinations at two widths. Reusing the viewer's [RGB565 conversion](../scripts/gen4lab/vm/panel.py) for PNG export cut median encoding time on the PC from 162 to 46 ms over the same 44 views, alternating encoder order. The outputs matched byte for byte. This timing covers offline capture work only. [V]

### Control timings

Two [standard runs](#repeat-the-comparison) with the faster radio path matched all 90 destinations each, then launched G45 and returned to Map. The first missed one Media and one Walnut press highlight inside the 70 ms sampling window. The repeat captured all 60. The full-map checks are separate from the ten recorded launches above. The table uses Windows wall time from the request to the first matching frame, measured before PNG export. [V]

| Stock maps and temporary profiles | First | Repeat |
|---|---:|---:|
| Median of 40 page changes | 39.9 ms | 39.6 ms |
| Median of 10 finish changes | 40.3 ms | 38.7 ms |
| Median of 30 button presses | 39.8 ms | 40.6 ms |
| Median of 10 confirmed band changes | 170.8 ms | 157.6 ms |
| Centered preview after release | 42.7 ms | 50.4 ms |
| G45 controls after release | 694.5 ms | 679.9 ms |
| Blackouts during launch | 0 | 0 |
| Back to split Map | 335.6 ms | 343.5 ms |

#### Before the radio change

Two parked boots on the same PC used stock maps, factory Dalvik, the parallel boot schedule and temporary profiles. Both recognized Menu from the early knob turn, all 60 press highlights, all 60 touch destinations and all 30 button destinations. Startup times begin at QEMU launch. Touch timings begin on release and key timings begin at the button request. Each stops on a matching screen region. [V]

| E543 workbench | Merged `23132d7` | Forest and Walnut `5f006dc` |
|---|---:|---:|
| First visible dock | 3.425 s | 3.265 s |
| First outgoing clock packet | 26.127 s | 25.696 s |
| Home focus | 40.547 s | 40.485 s |
| First G45 preview received | 46.339 s | 46.091 s |
| Median of 40 page changes | 40.15 ms | 40.60 ms |
| Median of 10 finish changes | 38.85 ms | 40.65 ms |
| Median of 30 button presses | 41.10 ms | 40.35 ms |
| Median of 10 confirmed band changes | 191.15 ms | 207.85 ms |

Page timing was close. Radio confirmation took about 17 ms longer in this pair. The original test alternated Emerald and Forest. The new one alternates Walnut and Forest. A run before the last wallpaper and contrast changes measured 39.0 ms for pages and 204.45 ms for bands. These are individual runs with scheduling variation. They provide no evidence of a general input speedup. To repeat, rebuild each revision and run the [control test](#repeat-the-comparison) with the default schedule on both.

## Cold start

The earlier schedule comparison at `7d0fa68` measured two changes. Birch prepares the satellite radio files while Android loads and asks the factory Bluetooth manager to start alongside the other boot receivers. The clock and G45 already run independently of the launcher taking focus. We kept the original notice, its controls and its timeout. [V]

**Timing.** Compare the same Birch build, stock maps, factory Dalvik, Forest, temporary profile and opening Menu on one PC. Times start at QEMU launch, after host verification and build. The early page lets you choose a destination. Full touch and key control starts when Home gains focus.

| What happened | Previous schedule | Parallel | Difference |
|---|---:|---:|---:|
| First visible clock and dock | 3.110 s | 3.176 s | 0.066 s later |
| First valid outgoing clock packet | 29.334 s | 25.708 s | 3.626 s earlier |
| G45 service started | 31.265 s | 28.160 s | 3.105 s earlier |
| Notice buttons ready | 31.492 s | 28.916 s | 2.576 s earlier |
| Bluetooth auto-connect check, radio off | 42.040 s | 32.855 s | 9.185 s earlier |
| **Home gained focus** | **41.768 s** | **39.107 s** | **2.661 s earlier** |
| Birch received the first map | 47.080 s | 45.003 s | 2.077 s earlier |

Both runs opened the Menu chosen during startup and reached all 60 tap and 30 key destinations. Median local page changes went from 40.1 to 39.0 ms after release, finishes from 41.4 to 38.7 ms and button shortcuts from 37.5 to 37.3 ms. FM/AM confirmation took longer, 199.7 to 210.8 ms. We saw 60 then 59 highlights during the 70 ms hold. The second Climate press reached the right page despite a missed highlight sample. [V]

An earlier pair in reverse order, before adding the Bluetooth permission and startup link check, put Home 2.36 s earlier, the Bluetooth check 7.52 s earlier and the map 2.12 s earlier. That pair had faster band changes and slightly slower buttons. Treat small differences as run-to-run variation. These are individual **E543 VM runs**. The [owner’s 15–30 s warmup](what-we-know.md#owner-update-2027-01-02) on E483 remains unmeasured here.

### What moved earlier

- **Satellite radio.** The virtual board gets an empty data partition every time. In one trace the factory service spent 4.09 s extracting resources and 0.75 s extracting channel art inside server startup. A [one-shot worker](../scripts/gen4lab/vm/labcache.sh) now unpacks the same two archives from read-only E543 during Android preload. It stages both sets, checks the database files and publishes them together only if the service has yet to create its directory. The original service then saw zero archives left to unpack. The server’s readiness step fell from 5.555 s to 0.669 s in this pair. A car with persistent data may already have this cache.
- **Bluetooth.** The [virtual board](../scripts/gen4lab/vm/birch.rc) waits for Android’s own `sys.boot_completed` signal, then starts the Settings Bluetooth manager. The normal receiver also runs. We observed two start requests to one manager and one accessory-power check. The check reported **Bluetooth off**. The VM lacks the radio service that expects the physical serial link. The separate cellular service and an idle hands-free handler tell us nothing about music readiness.
- **Clock and navigation.** We left controller startup and the normal G45 launch in place. Forcing navigation to start earlier in a trial got its service running by 26.35 s, but Home took 43.12 s and the first preview took 48.36 s. We dropped that change. An attempted clock update can also precede the controller connection. In one run the first two attempts failed. The timer now checks an outgoing time packet for valid fields and a matching check byte. The hands are outside the simulation.

### A phone that connects before Home

E543 requires `android.permission.BLUETOOTH` to receive the stereo status broadcast. Birch now requests that permission, checks the grant at startup and listens before loading artwork. The existing background worker checks the factory A2DP sink once for an already connected device. A later live report takes precedence, including a disconnect. A manual source choice takes priority, calls and projection defer recovery, and Birch never sends Play on reconnect. The app keeps no device identifier. [R, V]

**The phone-by-Drive target is still open.** The VM reported permission granted and no connected sink. Simulated events are excluded from connection timings. The unattended trip shifts to Drive on a schedule tied to map readiness. That provides no measurement of a driver’s shift time or an actual phone link.

### Smaller artwork

The Forest and Media boot carries **1,964,702 bytes** of artwork, down **74.3%** from 7,640,469 at `23132d7`. The four finish and shortcut combinations range from 1,964,543 to 1,964,969 bytes. This counts the four landscapes, two sets of instruments, the selected welcome and notice screens and clock glyphs before archive headers. It excludes the app, firmware and maps. [V]

The [build](../scripts/gen4lab/vm/home/build.py) checks all four boot selections before replacing the previous art and prints each size. The [host](../scripts/gen4lab/vm/board.py) checks lengths and gzip checksums before packing. E543's own zlib [inflates each sheet](../scripts/gen4lab/vm/home/sheet.h) directly into its final buffer. Each finish has two 800 × 480 RGB565 landscapes and shares one 512 × 344 trim sheet and one 720 × 480 cabin sheet between lighting states. The eight decoded Android bitmaps hold **6.91 MiB** of pixels. This excludes object overhead, early screens and navigation. Total process memory remains unmeasured.

The earlier change from `be23222` to `23132d7` reduced Forest from 9,360,192 to 7,640,469 bytes. All 12 checked screen regions matched across that earlier conversion. This revision deliberately changes the artwork.

### Repeat the comparison

[Rebuild Birch](#try-it) once. Run each command separately and reverse the order on the next pair.

```text
python -I scripts/gen4_live.py "UPDATE" --stock --birch --measure-controls --seconds 260 --birch-baseline
python -I scripts/gen4_live.py "UPDATE" --stock --birch --measure-controls --seconds 260
```

Each private session has `display.tsv` for first visible pixels, `interaction.json` for the [control checks](#touch-and-key-results) and `report.json` for startup. In `observed.birchStartup`, `schedule` identifies the run. The [host timer](../scripts/gen4lab/vm/startup.py) records first serial receipts in `hostMs` for up to 120 seconds, stopping at an Android server restart. `clockAttempt` can precede `clockPacket`. `stereoSnapshot` records when Birch learned of an existing link and `stereoEvent` records a live notification. `mapReceived` can precede drawing a map on screen. Android uptime is reported separately in `guestMs`. Missing markers stay unknown.

## First touch

See the [paired cold starts](#cold-start) for the latest timings. The following tests established how page selection and the notice behave.

Choose a dock tile during startup with a tap, a turn of the knob or a steering wheel track button. A gold line marks the choice. Change it freely until Android takes the panel. The last selection opens for **this boot only**. Without a choice Birch opens Home. The unattended map test still opens Map.

The guest's [front panel](../scripts/gen4lab/vm/touch.c) draws the saved finish and the local time on the blank virtual framebuffer before Android Home is available. The [clock](../scripts/gen4lab/vm/arrival.h) reads local time on this board and updates on a minute change. It sends no commands to the physical clock. An early choice is one column number. A touch held across the display handoff cannot press a button in the next window.

The [virtual display module](../scripts/gen4lab/vm/gralloc.c) styles two observed English states of the E543 safety and privacy notice. It checks the complete 800 × 480 frame and keeps the original text, button faces, positions, enabled state and timing. Other languages, popups and pressed states fall back to their original appearance. The system owns confirmation. Neither the welcome screen nor the timing test presses Confirm. Omitting `--birch` uses the original virtual display path.

### First touch at be23222

The [owner reports a 15–30 second warmup](what-we-know.md#owner-update-2027-01-02) in the E483 car. The following measurements are from an edited-map **E543 PC boot** after host file verification and build. [V]

| Elapsed | Observed event |
|---|---|
| 3.21 s | The viewer received a clock and a selectable dock. A tap on Menu showed feedback 31 ms after release. Turning the knob to Climate and back took 31 and 22 ms. |
| About 27 s | Android displayed the factory notice with the saved finish. |
| About 30 s | The first readable time message from the factory clock service appeared. This records an attempt. The VM has no clock motor. |
| About 32 s | Birch registered its receiver before loading the chosen artwork. |
| About 33 s | The launcher drew its first page behind the notice. |
| About 34 s | The factory service enabled Confirm and Language. |
| About 43–44 s | The factory timeout expired, the selected Menu appeared and the launcher gained focus. |

The first screen is useful earlier. The normal timeout and the path to full Android control remain. An earlier unmodified Cabin boot showed its first pixels around 26.7 seconds and Home at 43.8 seconds. The runs used different inputs. They do not establish a shorter full boot. In the stock timing run, the phone service reported idle without a stereo connection event. A physical Bluetooth connection still depends on the factory stack and phone.

Review `display.tsv` and `report.json` together. The former uses host time since QEMU launch. The latter includes guest uptime in `observed.birchStartup.guestMs`. The first clock message uses the RTC and Android zone in `observed.stability.clock.firstClockMessageSecond`. In Preview, a stereo event is simulated. Missing readings stay unknown.

## Keys and motion

| In the viewer | In Birch |
|---|---|
| Scroll over the panel or press Left / Right | Turn the knob. Highlight a menu item, change the media input selection or step a station. |
| Enter | Open the highlighted item, select the focused input or open Favorites from the dial. With an active track and no input highlighted, toggle playback. |
| Escape or Backspace | Return to the previous page. Back while editing cancels the edit. |
| Home, R or A | Open Home, Radio or Media. The physical Media shortcut remains available with CarPlay in the dock. |
| Brackets or wheel Previous / Next | Seek the next simulated signal or change track. |
| M or wheel Mode | Cycle available sources without leaving the current view. Bluetooth needs a stereo link. USB participates in Preview with a simulated drive inserted. |
| Up / Down, Ctrl + scroll or S | Send volume up, down or mute. In the normal VM the readout acknowledges the key. The original system receives the press. Only the silent Preview displays a modeled level. |

Try **Menu → Sound → Media → Map**, then press Back three times. The player, Sound and Menu return in order. Revisit Map during a favorite move and press Back to continue the pending edit. Tap Done to save. A return from full G45 uses Android's own Back handling. The edited trip had a 0.56 s all-black interval during the first full-screen map launch. Back returned to the split view with FM 98.7. [V]

The active dock tile changes immediately. A thin highlight travels for up to 135 ms, using elapsed time. New input can redirect it. The guest clips redraws for a single pressed tile or the narrow moving highlight. The short wheel readout stays to the right of the map. Controls stay live during motion.

In an earlier stock-map drive with a separate Emerald, digital clock and CarPlay profile, the first visible panel arrived at 2.95 seconds and the selected CarPlay page got focus at 42.63 seconds. Both disabled and enabled notices in Forest and Emerald matched all 68,990 checked text and button pixels per state against unstyled E543. While dragging the dial we pressed wheel volume up, kept dragging and released at 101.9. Android logged a native wheel press and the receiver confirmed FM 101.9. Three rapid tune steps later moved 100.1 to 100.7. This trip also reached all three checkpoints with 64 GPS fixes in Drive and none missed. The first full G45 launch included a 0.49 s blank. [V]

### Touch and key results

The table below covers the first control tests at `be23222`. The [startup comparison](#cold-start) used the same test with a smaller artwork package and two service schedules.

The expanded `--measure-controls` test uses temporary defaults. It first recognizes the prepared Forest dock, turns the knob from Home to Menu, checks the gold marker and later compares that opening page with a settled touchscreen Menu. It then runs the original 60 taps and five rounds of Map, Radio, Back to Map, Menu, Media and Home using the physical shortcuts. Each key must reach its touchscreen reference. Key latency starts at the button request. Touch latency starts at release and excludes the 70 ms hold. Both stop at matching pixels. [V]

| Median | First pass | With clipped redrawing and an opaque RGB565 scene |
|---|---:|---:|
| 40 page changes | 45.8 ms | 41.1 ms |
| 10 finish changes | 43.4 ms | 40.3 ms |
| 10 confirmed FM / AM changes | 233.1 ms | 227.9 ms |
| 30 physical shortcuts | 48.1 ms | 40.6 ms |

Both boots matched the early selection and all 90 destinations. Both observed 59 press highlights before release. The later run missed the first Forest highlight. It observed the first local minute change, the factory clock message at second 29, Home focus at 42.8 s and the first G45 preview around 48–49 s. No stereo link event arrived. The earlier build at `aeb545f` measured 39 ms for page and finish changes on a separate run. These are individual VM runs with scheduling variation. They do not demonstrate faster warm taps than that build.

Both 495 m preview trips reached all three checkpoints and Park. The stock-map preview uncovered a Back-history bug when revisiting Map mid-edit. On the edited-map repeat, Back restored the pending favorite move, which was saved to slot four. The first knob-only test also uncovered a launcher crash on entry to Media. The activity now creates its timeout object before any physical event, and a key enters through a Panel method. The repeated cold sequence opened Sound and Media using the knob without a touchscreen launch or launcher exit. [V]

## Try an interruption

Start with `--birch --birch-demo`. The **Audio preview** controls feed the same [source selection logic](../scripts/gen4lab/vm/home/signals.h) as the Android callbacks. They simulate link and player events inside Birch. They do not pair a device, capture audio or place calls.

1. Open **Media**, pause the track, then tap **Preview**. Turn on **Hands-free**, disconnect **Bluetooth**, then choose **Return**. Playback controls should be on hold.
2. Open **Preview** again. Turn on **CarPlay**, reconnect **Bluetooth** and turn off **Hands-free**. The status should still show projection. Turn off **CarPlay** and return. Bluetooth should be selected again with the track still paused.
3. Choose **USB**. In **Preview**, disconnect Bluetooth, reconnect it and tap **Late play event**. Check that USB remains active. Remove the drive and request USB again. After 2.7 seconds without confirmation Birch offers a retry. Reinsert the drive and try again.
4. Select Bluetooth, disconnect it, then tune **Radio → FM**. Reconnect from **Preview** and send the late event again. FM should stay selected. Try several quick steps on the right arrow. Each step advances from the latest request until the receiver catches up.

**What owns the audio.** The factory stack manages pairing, reconnecting the physical link, audio focus, call routing and navigation prompts. Birch listens for stereo Bluetooth (A2DP), hands-free audio, Apple projection, AV power, receiver mode and widget messages. When a previously selected stereo link returns, Birch requests the source once. It defers that request while hands-free audio or projection is active. Choosing another source or turning AV off cancels recovery. It never sends a play command on reconnection. A remote playback notification alone cannot take the screen away from FM, AM, USB or AUX. Actual phone behavior and audible resumption remain unverified.

**One tap.** Opening Media preserves the active source. Its input buttons send a background request to the original receiver. In a normal E543 boot the AUX service confirmed the switch without leaving Birch, even after a USB request. **Factory AUX** is still available. With no music drive the USB request timed out and the previous source was retained. A pending dial uses the last reported station for that band if available, marked **Tuning** until the tuner responds. Only confirmed stations can be saved. [V]

## Response on 2027-01-02

This earlier comparison covers `9b1176e` and `aeb545f`, before the opening choice and physical shortcuts joined the test.

We compared two parked, stock-card sessions on the same PC with the desktop viewer open. Each used the default Forest layout, a separate test profile, a settled reference pass and five rounds of twelve 70 ms taps. The table shows the time **after release** through the first matching panel pixels. [V]

| Action | Samples per build | Cabin at `9b1176e` | Revised build |
|---|---:|---:|---:|
| Change between Forest and Emerald | 10 | 298 ms | 38 ms |
| Navigate within Birch | 40 | 49 ms | 39 ms |
| Confirm a change between FM and AM | 10 | 220 ms | 219 ms |

The first visible press came at a median of 42 ms for Cabin and 43 ms for the revised build, measured from touch down among the 58 and 60 presses respectively that we saw before release. The revised launcher preloads the other two finishes after loading the chosen one, using up to 8.8 MiB more bitmap memory. A tap now selects cached images. Android can clip the initial dock highlight to one button. The desktop reader checks more frequently during input. These figures measure the combined changes on this VM. They exclude the desktop window's final repaint, audio output and real vehicle hardware.

To repeat the sequence headlessly with temporary settings, run the following after the build. No saved profile or hand-selected reference frames are needed.

```text
python -I scripts/gen4_live.py "UPDATE" --stock --birch --measure-controls --seconds 275
```

Inspect the private session's `check-*.png`, `interaction.json` and `report.json`. The [test](../scripts/gen4lab/vm/interaction.py) checks Menu, Apps, Media, Climate, Home, Map, Radio, AM, FM, Home again, Walnut and Forest. It compares the selected dock and a fixed screen region, including the frequency digits for the two band changes. Map measures the layout only. A missing press sample stays null. The release and total times still include that trial. The [current test](#touch-and-key-results) also requires the opening choice and 30 key matches.

A separate headless rerun matched all 60 targets and saw 59 highlights before release. The medians after release were 39 ms for local navigation, 39 ms for finishes and 205 ms for band changes. Its startup, graphics and audio checks passed. The first attempt had flagged an incomplete startup check because a climate message split a serial log line. The parser now requires a nearby Birch tag and an ordered driver load and Home resume to recognize a split attachment message. [V]

## Cabin at 9b1176e

The following results predate the reconnection logic and new timing test.

**Cold starts.** We saved Emerald, the digital clock, CarPlay, FM 98.7 and AM 1010 on edited roads. On a fresh stock-card boot we saw those choices and recalled both stations. We switched back to Forest, analog and Media, then opened that layout on another fresh boot. We tested moving, swapping, removing and canceling edits. On the fourth boot we recalled FM 104.3 from its new position in slot four. These sessions used a named test profile. [V]

**Phone and media.** Hyundai covers CarPlay activation for the Genesis in [bulletin 16-BE-005, page 11](https://static.nhtsa.gov/odi/tsbs/2016/SB-10081106-0699.pdf#page=11). The E543 projection settings page specifically calls for a USB cable. Birch checks the CarPlay service's own connection and error reports before offering **Open CarPlay**. The shared projection button can also represent Android Auto. [R, V]

Cabin requested Bluetooth audio once on the first stereo connection (A2DP) if AV and projection are idle and the driver has not already picked a source. A calls-only link does not qualify. There is no automatic pairing or play command. The player listens for track and artist updates and sends previous, next and play/pause requests to the factory music service. We reached Bluetooth settings, AUX and projection settings. The USB service received our request with no music drive attached. Bluetooth playback, remote controls with a phone and an active iPhone projection session remain untested.

**Climate.** The factory service accepted the status listener. The VM supplied no valid temperature pair or blower level. Birch showed dashes and the factory view showed OFF. We checked the populated panel and transport transitions with simulated inputs. [V]

**Display and drive.** Across four boots, all 268 captured PNGs matched their raw panel frames. A local walkthrough passed 188 views at two widths. The stock and edited 495 m trips each reached three checkpoints, delivered 64 fixes in Drive without a skipped slot, peaked at 46.8 km/h and returned to Park. Neither launcher exited. The stock-card trip still failed the audio check. Before any taps the factory CarPlay service threw a null pointer exception while reading navigation volume. All four volume reports arrived after it restarted. This intermittent failure remains open. [V]

**Menu.** In a parked stock-card boot with factory Dalvik, Forest, analog, Media and AV off, the first trip took 200.6 ms to open Menu and 203.9 ms back to Home. Warm medians over ten more round trips were **124 ms in and 123 ms back**. All 22 checks matched the target pixels. The [timing method](#measure-a-round-trip) includes a 70 ms press. One run per design cannot establish a speed difference from Scenic. [V]

## Scenic at 9ac5c3b

The following tests used the previous design and session-only favorites.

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

[Scenery.java](../scripts/gen4lab/vm/home/Scenery.java) draws the mountains, trees, reflections, dial, phone, record grooves, tonearm, quilted seats and menu instruments at build time. The guest loads both lighting states and the instruments of the chosen finish first. A worker decodes the second finish in the background. Home draws hands, date, text, tuning position and touch feedback from live state. The clock updates on Android's minute tick. There is no continuous animation loop.

For a design sheet with just a JDK, run this from the repository root. The sheet uses the source drawings with fixed hands and sample icons. It needs no firmware and stays outside the boot archive.

```text
java scripts/gen4lab/vm/home/Scenery.java --preview private/Birch.png
```

The app listens for radio, AUX and AV power events. An FM widget value can be a formatted string. A cached station alone does not establish that AV is on. During a drag the scale shows a tentative frequency. Release sends one channel request to the radio app. After release the readout follows widget updates from the receiver. With Birch in focus, [key events](../scripts/gen4lab/vm/home/panel_keys.h) use the same source requests as touch. The knob and seek buttons use the same channel centers and [simulated signals](../scripts/gen4lab/vm/stations.h) as the [virtual tuner](head-unit-vm.md#radio-and-media-on-home).

The [boot archive](../scripts/gen4lab/vm/board.py) gives Android a temporary app directory. It links the other packages to the original read-only mount and supplies Birch in place of the launcher APK and its precompiled code. Android starts with empty data. Birch has no shared UID. It requests `com.hkmc.permission.AUTOMOTIVE_STATE` for the status listener and `android.permission.BLUETOOTH` for Bluetooth events. It uses the guest’s `com.windriver` library. Its two generated entries use an ephemeral development identity and the legacy v1 JAR format for this guest. The native library lives only in the virtual boot archive. The original app, system disk, map download and Android package checks are unchanged. The next ordinary boot uses the original launcher.

## Measure a round trip

Use **Save frame** with AV off after navigation is ready. Keep both RGB565 files for each launcher in its private run directory. On factory Home capture the shortcuts and then **All Menus** at the top of the grid with every icon present. In Birch capture the default Forest analog clock page with **Media** in the dock and then **Menu**. Use a fresh named profile for these references. Timing always starts with temporary defaults and leaves saved profiles alone. Retake the two reference captures after a layout, artwork or pixel format change.

```text
python -I scripts/gen4_live.py "UPDATE" --stock --measure-home "FACTORY_HOME.rgb565" "GRID.rgb565"
python -I scripts/gen4_live.py "UPDATE" --stock --birch --measure-home "FOREST_HOME.rgb565" "BIRCH_MENU.rgb565"
```

The [timer](../scripts/gen4lab/vm/response.py) runs on the desktop. Each boot stays parked, waits for the first navigation preview and allows ten more seconds for startup. Factory taps target All Menus at (465, 409) and the house at (34, 30). Birch taps target Menu at (733, 438) and Home at (66, 438). The timer checks the factory grid and shortcuts or the six Birch actions and selected Home dock. It excludes the clock and map.

The interval includes a 70 ms press, VM scheduling, rendering, framebuffer publication and sampling. It ends at the first exact RGB565 match in the target region. This measures when those controls are visible. It cannot tell when the map was refreshed, when the next tap would be accepted or when a desktop window finished repainting.

Each private session contains `response.json` with all 22 timings and the medians for rounds 1–10. Round 0 measures first use separately. Check `complete`, the two matched raw frames and the separate VM `report.json`. A timeout or early guest exit fails the timing test. A VM failure can still fail a complete timing run.
