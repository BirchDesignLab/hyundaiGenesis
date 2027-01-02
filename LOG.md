# Log

Newest first. One entry per session: what was done, what was learned, what is next.

## 2027-01-02 · Full-screen navigation and faster FM/AM

- Opened [draft PR #5](https://github.com/BirchDesignLab/hyundaiGenesis/pull/5) from `codex/gen4-birch-drive`. Continue on this PR. Leave packaging for later and the merge to the owner. All measurements use the E543 PC workbench. The car, phone and original card stayed untouched.
- Reproduced four blackouts of 277–543 ms. The guest was presenting a cleared surface and sometimes the G45 loading ring. [Birch now centers the native preview](docs/birch-home.md#opening-the-full-map) while G45 starts. Ten openings across both finishes, stock and edited roads, day, night and Apps returned to Birch with zero recorded blackouts. The preview centered in a median 28 ms. Actual full-screen controls still took 442–759 ms. [V]
- Both earlier builds made 39 radio-state updates for 13 requests. The 17 ms difference between those two runs remains unattributed. [One interleaved comparison](docs/birch-home.md#faster-band-changes) measured 48 switches. Asking the running factory service directly cut the Radio median from 205 to 152 ms and Map from 190 to 154 ms. Cold starts and frequency commands retain the broadcast path. The split dial stays in place and shows an amber pending value. Two additional 24-switch runs confirmed every request. [V]
- Both standard runs matched all 60 touch and 30 key destinations and the extra full-map round trip. The first captured 58 of 60 press highlights and the repeat captured all 60. Band confirmation medians were 171 and 158 ms. [V]
- One prototype logged a phone-service exception during provisioning. It did not recur in the follow-up tests. Keep investigating long drives, occasional slow switches and the time it takes to open G45. [V]
- Passed 198 Linux Python tests, 197 on Windows with one platform skip, 12 Node tests and five smoke tests. Replayed the display check against 979 recorded frames. The private side-by-side viewer loaded all 85 captures at both widths.

## 2027-01-02 · Forest and Walnut on the road

- [PR #4](https://github.com/BirchDesignLab/hyundaiGenesis/pull/4) merged as `23132d7`. Continued on the disposable E543 board. The owner liked Forest and Walnut, rejected Emerald and called out the factory lighting change. The car, original card and phone stayed untouched.
- Redrew both finishes with distinct instrument faces, materials and landmarks. The lodge and viaduct light up at night. [Birch follows E543](docs/birch-home.md#day-and-night) across its own pages, including the wallpaper inside the phone illustration. Verified Automatic, Daylight and Night in the original settings. The early welcome and notice still use day art. A JDK alone can [render the four scenes](README.md#see-both-finishes).
- Put a working dial, band selection, seek and playback controls beside the [moving preview](docs/birch-home.md#map-and-audio). Android reported a 396 × 395 map clip. Across 29 samples on edited roads the map produced 20 distinct frames and the right side below the header stayed identical. Tested a call interruption with the silent player. Both the ordinary stock and edited Preview drives reached three checkpoints and Park with 64 fixes in Drive, none missed and no launcher exits. [V]
- Packed both finishes and the selected early screens in 1.87 MiB, down 74.3% for Forest and Media. The [build](scripts/gen4lab/vm/home/build.py) validates all four boot choices and prints sizes. The [PC capture tool](scripts/gen4lab/vm/panel.py) now shares the viewer's RGB conversion. Median PNG encoding fell from 162 to 46 ms across 44 frames. All 90 edited-trip PNGs matched the raw captures. The private walkthrough passed all 44 views at both widths.
- The [parked comparison](docs/birch-home.md#control-timings) against `23132d7` matched all 60 press highlights and 90 destinations on each build. Page changes measured 40.15 → 40.60 ms, keys 41.10 → 40.35 ms, finishes 38.85 → 40.65 ms and confirmed band changes 191.15 → 207.85 ms. Home focus was 40.55 → 40.49 s in that pair. [V]
- Passed 196 Linux Python tests, 195 on Windows with one platform skip, all 12 Node tests and five smoke tests.
- Next, trace the 469 ms blank and the following 45 ms blank on first launch of full G45. Verify longer trips with the new controls. Physical phone readiness and E483 timing remain open.

## 2027-01-02 · PR #4 documentation and handoff

- Updated the [project overview](README.md), [documentation index](docs/README.md) and [current findings](docs/the-unit.md#current-work-2027-01-02) for [PR #4](https://github.com/BirchDesignLab/hyundaiGenesis/pull/4). The [paired measurements](docs/birch-home.md#cold-start) describe the E543 PC build at `7d0fa68`. This pass changed documentation only.
- Recorded the owner’s [success criteria](docs/what-we-know.md#success-criteria). Archived the detailed private run notes and left a short handoff for an independent project review. The owner handles the merge.

## 2027-01-02 · A lighter Birch cold start

- Continued [PR #4](https://github.com/BirchDesignLab/hyundaiGenesis/pull/4) on the disposable E543 board. The owner wants the styled interface to be at least as responsive as the original, with the phone connected by Drive. The car, phone and card stayed untouched.
- The [startup comparison](docs/birch-home.md#cold-start) uses the same Forest build, stock map and parked controls. From QEMU launch the dock appeared at 3.11 → 3.18 s, the first valid outgoing time packet at 29.33 → 25.71 s, Home focus at 41.77 → 39.11 s and the first map at 47.08 → 45.00 s. The Bluetooth auto-connect check moved from 42.04 to 32.86 s. Both checks reported the radio off. A second comparison in reverse order on an earlier build also brought Home, the check and the map forward. [V]
- Found two satellite radio archives unpacked inline on each fresh data partition. Preparing them during Android preload reduced the server readiness step from 5.56 to 0.67 s in this pair. Persistent hardware may already keep those files. Started the factory Bluetooth manager alongside the regular boot receivers. Kept original navigation startup after an earlier forced start delayed the map. The notice and timeout still belong to the framework. [V]
- Added the Bluetooth permission the E543 stereo broadcast requires. Once listening, Birch checks the current sink in the background to handle a link established before Home. A later disconnect or an explicit source selection wins. No automatic playback or pairing. The clock timer now separates attempted sends from complete packets after two early attempts hit an unconnected socket. [R, V]
- Forest artwork shrank from 8.93 to 7.29 MiB in the boot archive. All 12 screen checks matched the previous build in their test regions. The final two boots each matched Menu, 60 taps and 30 physical shortcuts. The parallel run saw 59 press highlights. Median page changes were 39 ms and buttons 37 ms. FM/AM confirmation took 211 ms, up from 200 ms. An edited 495 m trip reached all three checkpoints, with 64 GPS fixes in Drive, no misses and no launcher exits. [V]
- Passed 193 Linux Python tests and 192 Windows tests with one Linux-only skip, 12 Node tests and five smoke tests. Checked 12 local report views at two widths.
- Next, trace the first full-screen map handoff and check longer sessions. E483 warmup, clock movement and phone connection still need independent measurements. The VM cannot establish a connection deadline.

## 2027-01-02 · First touch and physical controls

- Continued [PR #4](https://github.com/BirchDesignLab/hyundaiGenesis/pull/4) on the [E543 virtual board](docs/birch-home.md#first-touch). The owner reports a 15–30 second wait on E483. The car, its clock, phone and card were untouched.
- The earlier Cabin boot first showed pixels around 26.7 s and Home around 43.8 s. Birch now shows local time and a selectable dock in the guest before Android. In one Forest run the panel lit at 3.21 s and responded to an opening tap in 31 ms after release. An Emerald run lit at 2.95 s. Both reached full launcher focus around 43 s. The factory notice still handles its text, button enablement, confirmation and timeout. Checked 68,990 original text and button pixels per state for two states and two finishes. [V]
- Fixed a black interval when the display allocator took over, a crash opening Media with the knob and an incorrect Back destination after revisiting Map while editing a favorite. The saved choice survived a knob detour during startup. A hands-free interruption blocked track changes. Returning from full navigation preserved the station. First full G45 launch still showed a black interval of 0.56 s on edited maps and 0.49 s on stock. [V]
- Added virtual wheel, knob, Back and volume controls. Android registered native front and wheel volume presses. A wheel volume press during a drag preserved the gesture and the receiver confirmed FM 101.9 after release. Three rapid detents took 100.1 to 100.7. The preview simulates track selection and volume silently. [V]
- Both expanded timing boots confirmed the selected Menu, 60 touch targets and 30 key destinations each. Each saw 59 press highlights. The later boot had medians of 41.1 ms after release for local pages, 40.3 ms for finishes, 227.9 ms for confirmed band changes and 40.6 ms from key request to page. The earlier 39 ms page result remains faster. Each of three 495 m trips reached all three checkpoints with 64 fixes in Drive, no skipped fixes and no launcher exits. [V]
- Passed 189 Linux Python tests, 188 Windows tests with one Linux-only skip, 12 Node tests, five smoke tests and all 22 desktop button bindings. Verified 70 PNGs against raw guest frames and 54 walkthrough views at two widths.
- Next, isolate the full-map opening gap and measure the startup stages separately on the actual car if authorized. An idle phone service says nothing about time to stereo connection. No real Bluetooth link, speaker output, clock motor or camera test.

## 2027-01-02 · Bluetooth recovery and tap response

- Continued [PR #4](https://github.com/BirchDesignLab/hyundaiGenesis/pull/4). Separated the phone connection, requested input, factory mode and confirmed playback in [Birch](docs/birch-home.md#try-an-interruption). Recover a lost stereo source once, defer through hands-free audio and projection, and respect the driver's source changes or AV off. The factory stack owns pairing and audio focus.
- Added one-tap background source requests, a 2.7 s timeout, visible tuning progress and fast successive channel steps. FM 98.7 reached 99.3 after three quick taps. Verified factory AUX without leaving Birch, including immediately after a USB request. The empty USB case offered a retry. [V]
- Added interactive phone and USB events to the silent preview. Dropped and restored the link during overlapping interruptions. A paused track stayed paused. A late phone event left FM selected and USB playback intact. AV off canceled recovery. No actual Bluetooth, phone calls, USB music, CarPlay or speaker output tested.
- Compared 60 taps in each desktop VM build. Warm median time after release went from 298 to 38 ms for finish changes and 49 to 39 ms for local navigation. FM/AM confirmation was about the same at 220 and 219 ms. Preloading two finishes costs up to 8.8 MiB of extra bitmap memory. [V]
- Both stock and edited 495 m trips reached 3/3 checkpoints, 64 fixes in Drive with none missed, 46.8 km/h and Park. Checked 98 screenshots against raw frames and a private six-scenario walkthrough in Chrome. Passed 185 Linux Python tests, 184 Windows Python tests with one skip, 12 Node tests and the five native/graphics smoke tests.
- The first headless timing run matched all 60 targets but flagged an incomplete graphics probe. A climate message split the launcher tag from its startup message. The serial parser now checks for the exact message and nearby tag between a driver load and a Home resume. Verified against six saved logs and negative cases. A fresh headless run passed startup and 60/60 target checks. It saw 59 press highlights before release and had medians of 39 ms for local navigation, 39 ms for finish changes and 205 ms for band confirmation after release.
- Next, measure long-session memory use and actual station changes under load. Physical Bluetooth reconnection, real interruption behavior and the intermittent factory failures remain open. No vehicle or card changes.

## 2027-01-01 · Birch Home · Cabin

- Continued [PR #4](https://github.com/BirchDesignLab/hyundaiGenesis/pull/4) with [Cabin](docs/birch-home.md). Added two illustrated menus, Personalize, Sound, Display, Connections and System. Gave each finish a turntable, a pair of stitched seats and a matching set of instruments. A long press on the fourth button opens the Media or CarPlay choice.
- Media starts with Bluetooth audio. The original E543 settings call for USB for CarPlay. We reached those settings, Bluetooth settings and AUX, and saw the music service receive the USB request. Birch distinguishes a stereo connection from a phone used only for calls. The factory service accepted the climate listener. The virtual car supplied no temperatures. An optional, labeled preview exercises the silent player and dual-zone display.
- Across four fresh boots, restored the finish, clock, dock and mixed FM/AM favorites from a private test profile. Moved, swapped and removed stations, canceled an edit and recalled FM 104.3 in its new slot after restart. Profiles contain 12 bytes. The guest sends selections through a dedicated virtual port.
- Both 495 m trips finished with all three checkpoints, zero missed GPS fixes and no launcher exits. The stock-card trip failed its audio check after a factory CarPlay navigation volume exception at startup. All four levels arrived after service restart. A separate timing boot passed all 22 matches. First Menu and Home took 201 and 204 ms. Warm medians were 124 and 123 ms across ten round trips. [V]
- Verified 268 PNGs against raw display frames and checked a private 188-view walkthrough in Chrome at two widths. Rebuilding produced identical artwork, manifest and app bytecode. Passed 182 Linux Python tests, 181 Windows Python tests with one skip, 12 Node tests and Home, controller, radio, alarm and Mesa smoke tests.
- Next, test source changes, interruptions and reconnection with simulated phone events, then time a confirmed station and the first fresh map. Real audio, phone projection, HVAC, camera and the earlier stock Android crash remain open. No vehicle or physical media changes.

## 2027-01-01 · Birch Home · Scenic

- Opened [PR #4](https://github.com/BirchDesignLab/hyundaiGenesis/pull/4) with the first Birch build at `591f04b`. For [Scenic](docs/birch-home.md), moved the map one tap from a full-width clock and landscape. Added Forest, Walnut and Emerald, two clock faces, six persistent navigation buttons and an Appearance page. The JDK draws the landscapes and instruments at build time. Android draws the live controls and only requests map redraws in the split view.
- Tuned FM and AM from Birch, saved and recalled stations across bands and replaced a favorite by holding it. The six session slots are separate from the factory presets. Checked the original tuner, Climate, Sound, Display, Connections, Setup, All Menus and Phone Projection Settings. No phone was connected. The simulated receiver is silent.
- The new Menu took 159 ms to open on first use and 126 ms to return Home. Warm medians were 120 and 125 ms over ten more round trips in one parked VM boot. This measures six Birch actions. The earlier test measured the full factory grid. [V]
- Both edited-road trips reached all three checkpoints and returned to Park with zero skipped GPS fixes or launcher exits. Across 76 samples of the Emerald trip, the map had 53 distinct images while FM 98.7 and the dock stayed identical. The unattended Forest trip saved all eight expected frames. Verified 172 PNGs against raw panel data across three boots and checked a private 126-view walkthrough in Chrome. [V]
- Passed 177 Linux Python tests, 176 Windows Python tests with one Linux-only skip, 12 Node tests and the Home, controller, tuner, alarm and Mesa smoke tests. No downloads, vehicle access or changes to physical media.
- Next, measure the time from a tap to a confirmed station or fresh moving map, then test longer sessions. The stock crash remains unresolved. Real audio, live CarPlay, HVAC inputs, camera behaviour and timing on E483 are still open.

## 2027-01-01 · Our own Home screen in E543 Android

- Started from the merge of PR #3 at `06bb0d2`. The owner wants less lag and uses the radio, map, climate display and camera. The VM already had a working factory launcher, G45 and simulated radio. Built [Birch Home](docs/birch-home.md) to test that daily workflow. The optional app runs in the ARM guest for one boot. It uses the existing local JDK, Ghidra libraries and ARM compiler.
- With edited roads and FM 98.7, G45 followed the 495 m route in day and night. Across 85 desktop samples, the map changed through 53 distinct pictures and the radio panel stayed identical. Tested three finishes, seek to 100.1, AM 1010, AUX, AV off, full map, All Menus, Climate and Setup. A second drive kept Jade and 100.1 through app changes. Both drives reached all three checkpoints without skipping a GPS fix.
- Timed 11 round trips per boot, in order Birch, factory, factory, Birch. The four stock-card runs used the same 3,220 card requests with one change of ordering. Excluding first use, the median press-to-grid time was 370 ms with Birch and 971 ms with factory Home. Home shortcuts reappeared in 331 and 553 ms respectively. First openings took 2.26–3.08 seconds. These are VM framebuffer timings. [V]
- Verified all 124 new PNGs against their raw frames. Checked a private clickable replay in Chrome. Passed 175 Linux Python tests, 174 Windows Python tests with one Linux-only skip, 12 Node tests and the controller, tuner, alarm and Mesa smoke tests. No new downloads, vehicle access or original card access.
- Next, measure the wait for a **fresh** moving map after a return and repeat the long drive with Birch. The parked test times only the controls. The stock crash remains open. The tuner is silent, the Climate app shows OFF without live cabin signals, and camera behaviour and E483 installation remain untested.

## 2027-01-01 · A traced stock crash and a later Home stall

- Pushed `a7ba7df` and `38d4853` to PR #3 and verified its open head. Repeated the [mostly parked stock test](docs/head-unit-vm.md#traced-stock-failure) on `38d4853` with factory Dalvik, the corrected GPS clock, AV off and Binder tracing. The run reached 7,200 VM seconds and failed. All 7,145 GPS intervals were one second.
- At 52:09–10 the Android system server received SIGSEGV in Dalvik. The receiving thread had taken a `setLastGpsData` request 447 µs earlier. No reply was observed. Four caller exceptions and one HSCAN dispatch exception preceded the fault. The trace identifies the outstanding call. The root cause remains open.
- Android recovered without input. The new server's first Home preview came at 55:10–11. Home stopped updating around 1:47:45. G45 logged positions through the final minute. The last five synchronous requests to the second server have no recorded replies. There was no second system server crash report.
- Replayed the complete serial log and compressed trace, checked the captures and compared the virtual card reads with the earlier factory run. The private handoff links the event records and screens. Next, measure trace coverage against the VM deadline independently of Android's clock and collect thread state if Home stalls again. No physical device or original card access.

## 2027-01-01 · Factory Home with FM over 56 km

- Kept factory Dalvik and fixed the simulated GPS clock. GPS and QEMU share a UTC starting point. Position and time advance together on a monotonic schedule. The runner reports any skipped fixes. All 4,951 intervals in the [four-circuit drive](docs/head-unit-vm.md#four-circuits-on-stock-e543) were exactly one second despite 123 seconds of host clock drift.
- Ran stock E543 for 5,000 VM seconds with one scripted Radio/Media tap, 4,772 seconds in Drive, 34 starts and stops, night, day and a return to Park. G45 reached 40 of 40 checkpoints. The silent FM 98.7 tile matched in all 4,932 comparisons. The private replay contains 328 original Home frames.
- Added optional [Binder tracing](docs/head-unit-vm.md#recording-binder-dispatch) with receiving threads, reverse replies and a history of calls before a matching crash signal. Replaying the trace and serial log reproduced the result. There were 58,052 requests to the system server with no reported loss, 2,332 previews and no restarts. Both earlier failure times fell during cruising. The crash cause remains open.
- Verification covered 168 Python tests on Linux, 167 on Windows with one Linux-only skip, 12 Node tests, the alarm, controller, radio and Mesa smoke tests, and a byte comparison of all 328 PNGs with fresh conversions. Crash correlation has synthetic test coverage. No car, original card or updater access.
- Next, repeat the earlier parked stock workload with the new clock and trace. If a fault recurs, check deliveries and replies on the affected thread before the signal. The longer drive changes movement, radio state and tracing together.

## 2027-01-01 · Two stock Home runs under different Dalvik settings

- Ran [factory Dalvik and the fast interpreter](docs/head-unit-vm.md#stock-home-under-two-dalvik-modes) for 7,200 VM seconds each on `5552dc3`. The factory log showed a system server JIT start. The interpreter reported `int:fast` and no JIT start. Both ran to the limit with one system server, one navigation start, 119 minute broadcasts and no matching telematics exceptions. Factory delivered 3,418 Home previews and interpreter 3,403.
- Both stock guests made the same 3,246 reads in the same order. Each completed one drive and a light cycle and then stayed parked with AV off. Replaying both full serial logs reproduced the reports. The private handoff links the comparison timeline, telemetry and board checks.
- GPS UTC fell behind the simulation timer by 105 and 134 seconds. Both guest clocks reached 1:59:58. Host file timestamps indicate about 1:58:15 and 1:57:46. The earlier stock crash had no repeated GPS timestamps. The earlier edited crash occurred without a simulated drive.
- Keep the factory runtime as the baseline. The pair cannot isolate a JIT effect. Next, record the last telematics operations before a failure and check GPS clock alignment separately. No firmware, virtual board, physical card or vehicle changes.

## 2026-12-31 · Separating Android restarts from map changes

- Pushed the workbench to [PR #3](https://github.com/BirchDesignLab/hyundaiGenesis/pull/3). [The two-hour runs](docs/head-unit-vm.md#what-the-two-hours-measure) each included 64 GPS fixes in Drive and a long parked interval. The Android system was identical. The edited guest read two skins containing 108 of the 216 changed palette bytes. A stock failure establishes that this virtual board can crash without those changes. One run per card cannot measure their effect on reliability.
- [Compared the two late crashes](docs/head-unit-vm.md#following-the-android-crash) with five uninterrupted controls. Both faults were in Dalvik at different locations. Later samples of both threads showed telematics dispatch. The earlier edited log had GPS and dispatch exceptions immediately before its crash. Stock had them only after recovery. Map previews and GPS messages continued at similar rates through the last minute before each failure.
- The report now separates the native frame, later thread samples and the preceding minute. It assigns telematics exceptions to the correct system server period and flags them even if the guest stays up. Added temporary [Dalvik diagnostic settings](docs/head-unit-vm.md#repeat-an-unattended-home-test) with guest read-back. Normal launches keep the factory settings.
- Stock drives with the factory settings, interpreter and earlier compilation request all reached the three checkpoints and completed the light cycle. The 225–500 second runs ended before either known failure time. Verification covered 155 Python tests on Linux, 154 on Windows with one Linux-only skip, 12 Node tests and the alarm, controller, radio and Mesa smoke tests. The private handoff links the time comparison and raw evidence. No real unit, card or updater access.
- Next, hold the stock card and drive fixed in longer comparisons of normal execution and the interpreter. A clean short drive only confirms the setup. The cause remains open.

## 2026-12-31 · Two-hour Home tests and the factory radio

- Ran [two hours per card](docs/head-unit-vm.md#two-hours-on-the-same-board) on the same four-CPU revision `6cc3451`, stock then edited. Both drives reached all three checkpoints, returned to Park and cycled the lights. Both sessions ran to the limit without a tap. Stock logged 3,360 previews and 118 minute broadcasts. Edited logged 3,390 and 120 with one system server throughout.
- Stock `system_server` crashed at 1:08:12–13. Home received the new server’s first preview at 1:10:30–31. This crash also happens without palette edits. As in the earlier edited failure, ten later samples of the affected thread show telematics Binder dispatch. The cause remains open. Replay now counts those samples. A repeated parked indication after restart no longer spoils the drive result. The crash still fails the run.
- Then added a [simulated tuner, AUX jack and front panel](docs/head-unit-vm.md#radio-and-media-on-home). E543 renders the factory tile and full apps. Tapping the off tile shows FM 98.7, a second tap opens the dial and **Media** opens AUX. Verified tuning, seek, a full scan, presets, AM, AV power, AUX and moving day/night Home. Presets last for one boot. The workbench is silent.
- A 210-second unattended stock drive on the new board exited cleanly. The off tile matched the baseline in all eight captures. Verification covered 150 Python tests on Linux, 149 on Windows with one Linux-only skip, 12 Node tests, the alarm, controller, radio and Mesa smoke tests, and both desktop layouts. The private handoff links the paired results and 13 captured screens.
- Next, compare activity immediately before the two Dalvik crashes against the uninterrupted run. The new radio has had short interactive checks. Its endurance with AV on is still untested. No real device, original card, updater or car work.

## 2026-12-31 · Home stability and a simulated drive

- Synced main after [PR #2](https://github.com/BirchDesignLab/hyundaiGenesis/pull/2) merged. Removed the merged local branch and continued on `codex/gen4-home-workbench`. All work stayed on the PC.
- Replayed the [earlier system server crash](docs/head-unit-vm.md#one-hour-home-test) at 41:49–41:50 from guest boot. Neither of the matched stationary hours reproduced it. Stock delivered 1,668 previews and edited delivered 1,678. Both had 60 minute broadcasts. The unattended runner now checks the whole session, preserves restarts and handles the 12-hour clock and split log tags.
- Started the two stock guest services behind the radio and telematics retries. Added a read-only sink for the simulated secondary controller output and tested repeated virtual power handshakes. Two [further hours](docs/head-unit-vm.md#one-hour-with-simulated-inputs) each included one drive and a parked period. The edited run delivered 1,656 previews. The stock run with the new sink delivered 1,677 with no radio retries, telematics setup errors or failed SPI writes.
- [Drive on factory Home](docs/head-unit-vm.md#drive-on-factory-home) now follows the local G45 road geometry with simulated GPS, Drive, Park, motion, parking brake and lights. G45 showed the turn onto Leforge Road and a peak of 46.8 km/h. Parked views confirmed 790 exact Night palette changes and 886 in daylight. An [offline slider](docs/head-unit-vm.md#repeat-and-inspect-a-drive) compares eight stages.
- The edited desktop controls opened full-screen Map and returned to Home on the same street. With drive inputs disabled, the stock display below the clock matched the stationary baseline pixel for pixel. Verification covered 147 Python tests on Linux, 146 on Windows with one Linux-only skip, 12 Node tests, alarm, controller and Mesa smoke tests and the public scan.
- The old crash remains unexplained. An intermittent CarPlay speech-volume failure recurred on one short stock boot and recovered. Next, repeat longer matched sessions with the same board and compare Home behavior against owner observations. No phone, physical card or vehicle access.

## 2026-12-31 · PR #2 handoff and one-hour Home test

- [PR #2](https://github.com/BirchDesignLab/hyundaiGenesis/pull/2) covers the offline studio, isolated Android VM, interactive factory Home and G45 map comparisons. See [the workbench instructions](docs/head-unit-vm.md#open-the-live-panel) and [performance measurements](docs/head-unit-vm.md#desktop-performance).
- **Next priority is [long-session stability](docs/head-unit-vm.md#one-hour-home-test).** The unattended edited session reported a `system_server` crash about 42 minutes after boot. Android restarted the process and G45 delivered previews again. The cause is open. Compare hour-long stock and edited sessions under the same conditions, starting with stock. Keep the separate CarPlay speech-volume failure visible.
- Local verification covered 128 Python tests in Linux, 12 Node tests, guest alarm and Mesa smoke tests and the public file scan. No car or physical card access.

## 2026-12-31 · Factory Home as the desktop workbench

- Made Home the default in [the live viewer](docs/head-unit-vm.md#open-the-live-panel). The [Home comparison](docs/head-unit-vm.md#home-screen-comparison) found 3,970 exact Milk road changes, zero matches for the other palettes and identical tiles on the right. The card trace covered all 54 edited bytes of the default skin.
- Added a guest-only alarm device and timed the stock phone receiver after cold resume. One Windows stock and two edited boots showed alarm delivery, both phone checks idle and no repeat of the alarm fallback or VLS phone exception. Two consecutive Home clock changes were 60.03 seconds apart. G45 selected Eastern at its default map location.
- Read the reserved framebuffer directly on the host and verified the whole virtual card in Windows with a second inventory check in WSL. The card was ready in 19.6–22.5 seconds. The edited launcher showed its map in 85–97 seconds from startup. The most recent run opened the full map from Home, toggled its menu four times and returned to Home.
- One edited boot logged a separate CarPlay speech-volume exception before its service restarted and received all four levels. The report now separates retries from clean starts. Recheck that intermittent failure and measure sustained motion before judging hardware speed. The original download, car and physical card were untouched.

## 2026-12-31 · Faster PC emulator and working Home screen

- Fixed the guest controller's first-packet parsing. The real Android launcher now sees desktop power and handles taps on All Menus, My Menu, Places and the map preview. Stock and edited boots each received four virtual CarPlay volume levels with no repeat of the startup exception. No phone or audio device was attached.
- Batched ES2 calls, added the GL readback used by the launcher and reduced repeated window transfers. Overlapped FAT reads and waited for Android boot completion in the live viewer. The [timing checks](docs/head-unit-vm.md#desktop-performance) saw the edited map in 119 seconds including verification. Four map menu taps took 0.19–0.27 seconds each. A drag moved the map and the recenter button returned to the marker.
- The full Windows stock and edited runs loaded five G45 libraries. The edited Milk view had 6,863 exact matches and none for the other palettes. Both disks read the control sector number in one session. Replaying its trace with the known system disk size identified the card independently and confirmed full default skin coverage.
- The launcher clock can stay on its startup minute. The navigation clock advanced. Further work could check the guest alarm driver and measure longer map drags. The PC tests establish neither real audio playback nor installation on E483. No physical card or vehicle access.

## 2026-12-30 · Interactive factory panel

- Added a [Windows viewer](docs/head-unit-vm.md#open-the-live-panel) with live 800 × 480 scanout, touch and private frame saves. Android recognized the emulated panel. G45 handled the press and release, opened Map Display and showed its search keyboard. The factory Home screen had an unresponsive All Menus tile, so the viewer also has fixed Android launcher buttons. [V]
- Earlier attempts hit Android broadcast timeouts and two system server crashes. The runner now distinguishes a created input device, Android recognition, navigation exits and system server crashes. Extended the frame comparison to score all four recipes against one image pair.
- Used the real Setup grid and Navigation Settings to select Caffé Latte and Mocha. Observed the complete reads of SIMPLEBROWN and SMARTBROWN on the stock virtual card and saved both maps locally. Selecting Night required a response from the missing display controller. [V]
- Added a display-mode acknowledgment to the interactive guest only. Selecting Night in Setup then changed the selection, reached the navigation listener and drew the night map. Opened and scrolled the original All Menus grid. [V]
- Verified [all four road palettes](docs/head-unit-vm.md#four-palette-test) at 300 ft in the same two live sessions. Milk produced 6,676 exact changes, Caffé Latte 6,675, Mocha 6,676 and Night after Mocha 5,917. Every other palette scored zero against each pair. Both guests read all four files completely. Neither navigation process restarted in the final comparison. Both recorded the separate audio error. [V]
- Added an offline gallery for four matching pairs. Stock and edited captures, the gallery and machine-specific launchers stay in the private lab. The car and physical cards were untouched.
- All 110 Python tests and 11 Node tests passed. Verified the eight embedded PNGs against the corresponding raw captures. The public-file scan found zero hits.

## 2026-12-30 · Virtual board and controller startup

- Rechecked all 680 payloads and the manifest in the virtual card. Started the stock DIPO daemon and added a cold-boot power cycle to the guest board using E543's own resume utility. Android reached boot complete, ModeManager reported ready and MicomService started its packet thread. The original display mode exception disappeared in the stock run. [V]
- The Micom socket was still offline. A CAN client exception and a native navigation crash remained. No skin reads in 433 virtual card requests. The [VM notes](docs/head-unit-vm.md) separate these measurements from the first paired tests.
- Added the stock Micom daemon, a guest-only cold-boot reply and a local sink for Android CAN clients. Moved the virtual card mount earlier to avoid the SD monitor's power reset. The Android framework received the boot mode and MicomService reported initialization. G45 still crashed during EGL configuration. Added a private framebuffer output and independent observations for each stage. [V]
- Added an experimental [Mesa graphics device](docs/head-unit-vm.md#testing-a-separate-graphics-device) backed by an isolated CPU renderer. Both stock and edited G45 runs reached native initialization and posted to Android. Each fetched all 105,654 bytes of SIMPLEWHITE, including the edited input's 54 changed bytes. The other three files showed zero reads. Some graphics calls remain unimplemented, and a separate DIPO audio exception appeared. No visible road change verified. [V]
- Extended the guest driver to draw indexed geometry, compile shaders and upload textures. The original G45 app rendered a stock map in the PC VM. Two later snapshots matched across the entire central 720 × 335 map area. Added a private frame comparison tool and a separate firmware-free Mesa smoke test. [V]
- Confirmed the [edited SIMPLEWHITE roads](docs/head-unit-vm.md#visible-road-color-changes) at the same scale and location. Each successful run held the same map pixels across two captures. Between stock and edited, 7,358 pixels changed and 6,676 matched the recipe exactly. Two earlier edited runs restarted navigation during boot. Added process-exit reporting, a conditional launcher retry and a private comparison slider. The other three themes and the physical E483 installation remain unverified. [V]
- All 99 Python tests, 10 Node tests and the isolated Mesa triangle test passed. The public scan found zero matches. Kept all captures and private inputs local.

## 2026-12-30 · Android VM and paired G45 startup tests

- Built an [isolated QEMU board](docs/head-unit-vm.md) in Ubuntu on WSL2. The owner approved the local tools and Google emulator kernel. The E543 root archive and system image came from the verified stock download. Added a guest display module and board files for an 800 × 480 framebuffer and two read-only virtual disks.
- Read the manifest and all 680 payloads back from the 32 GB private FAT32 image. An independent comparison of the temporary overlay found only the expected 216 RGB byte differences. No changes to the original download, the staged skins, physical cards or the car.
- Used Android's normal launcher with no media, empty media, stock media and an edited overlay. The activity resumed and MicomService raised a null pointer exception during the display mode lookup. In the Home-first pair Dalvik added all five G45 libraries on both inputs. Both traces contained the same 302 virtual card reads. None touched any skin. Skin acceptance remains unknown.
- A clean setup check matched the emulator kernel. All 87 Python tests and 10 Node tests passed. The public-file scan found no matches. The next milestone is a stable stock session that reaches the map renderer. Keep the physical E483 decision separate.

## 2026-12-30 · Native ARM skin reader on the PC

- Ran the older E543 system renderer in the existing Ghidra ARM emulator. [Method and results](docs/renderer-emulation.md). Supplied only the selected skin and shared texture file in memory. The reader rejected a missing skin.
- All eight files loaded with 1,376 keys, 1,509 styles and 630 texture directory entries each. The four edited files retained exactly their intended 54 changed bytes each. Checked 356 paired pen and shadow lookups. All 356 pens and 220 shadows changed as expected.
- Saved the measurements in `private/gen4/system-renderer-psb6ljjt.json` and an interactive report beside them. Exercised all 712 field comparisons in Chrome at desktop and phone widths. Confirmed every returned value against the source files independently.
- 75 Python tests and 10 Node tests passed. The public-file scan found no matches.
- No new tools, card changes, firmware changes or vehicle tests. The selected filenames and display levels were supplied by the test. The remaining question is how the separately packaged G45 runtime selects and accepts modified resources.

## 2026-12-30 · E483 update evidence and G45 startup

- [Compared the car, official guidance, owner reports and local files](docs/compatibility.md). The 2016 U.S. 8-inch model matches E543. A direct update on a new full-size 32 GB FAT32 SDHC card looks likely. No source identified an E509 requirement. The earlier clone failure tested the old navigation data only. A matching installation or confirmation from Hyundai is still missing.
- Added `gen4.py compatibility`. Rechecked all 680 payloads against the saved manifest and matched the navigation app and build properties to the plain stock system image. The North American Hyundai startup path selects G45 and requests five libraries. No runtime skin file open was observed.
- The road files each change 54 bytes, retain their layout and texture references, and differ from their stock CRCs. All 40 edited colours remain distinct from the decoded stock style colours at six bits per channel. Documented the Eisenhower Expy comparison for matched captures. The predicted expressway pen change appeared at 8,241 pixels by day and 7,158 by night in the studio's interchange PNG pairs.
- 69 Python tests and 10 Node tests passed. Kept the car, original SD, spare media, download and isolated experiments unchanged. The [support question](docs/compatibility.md#media-and-the-earlier-authentication-error) is drafted and unsent.

## 2026-12-30 · Street names, map areas and road contrast

- Extended the [offline studio](docs/studio.md#compare-real-roads) with a searchable road list, a Chicago River view and switches for water, land, buildings and labels. The Chicago sample has 3,194 paths, 304 distinct street names and 2,444 polygons. The same name can occur in several display classes. No connectivity is inferred.
- Checked the background and name readers on 648 tiles around eight city centres. The sample had 379,779 roads, 156,723 named paths and 108,867 polygons. Also exercised sparse locations. Text placement and polygon colours are desktop estimates.
- Rechecked all 680 payloads against the matching saved manifest. All four skins name the [same 630-texture library](docs/the-unit.md#g45-resource-checks-2026-12-30). All 2,736 candidate image references fit. The browser recipe matched the previous four-skin road preset. Each output still differs by exactly 54 RGB bytes, with no image reference changes or file growth.
- [Panel comparison](docs/map-features.md#contrast-at-panel-resolution) across 576 desktop views found higher median road contrast in each. The repeated measurements cover 12,095,153 sampled pen pixels in the saved run. Montréal had two unmatched road edge positions. The viewer leaves them separate. Private results are in `private/gen4/contrast-2026-12-30.json` and previews in `private/gen4/map-*.png`.
- 64 Python tests and 10 Node tests passed. Rechecked layer toggles, search, Undo and the stock/edited switch in Chrome. No download, card or vehicle changes. The road files still differ from the official CRCs.
- Next useful evidence is a matching stock G45 display capture with known map mode, location and scale. The desktop work cannot establish vehicle acceptance, actual file selection or frame time. The car is still on E483.

## 2026-12-29 · Roads from the current map

- Added a read-only [road decoder](docs/map-features.md#roads-from-the-download) and a [desktop comparison at 800 × 480](docs/studio.md#compare-real-roads). The default four Chicago tiles have 3,194 paths, 23,936 vertices and 125 matched edge positions with none unmatched. A custom latitude and longitude can select a different sample.
- Checked the line parser on 72 tiles across eight cities, with 57,936 paths. A separate sample of 4,200 grid locations exercised sparse and empty tiles. The browser recipe matched the compiled four-skin experiment. Switching back from stock reproduced every pixel of each tested desktop view.
- Rechecked the original 680 payloads and all four edited files. Each skin stayed at 105,654 bytes with 54 RGB bytes changed. The desktop work adds no code to the vehicle. All edited CRCs differ from stock. No release, card or vehicle changes.
- The next useful comparison is a known vehicle view against the same downloaded roads. G45 file choice, acceptance of changes and actual rendering cost remain unverified.

## 2026-12-29 · Feature guide and road contrast

- Traced the graphics lookup path in the E543 system renderer and North American controller. Decoded 1,271 families per current skin and tied 101 to specific code references. [Findings and reproduction notes](docs/map-features.md).
- Corrected the offline scene's roof, background, water and label bindings. Added draw-level selection, a searchable feature guide, road pen and shadow controls, and a roads-only palette for each skin.
- Compiled and independently checked 18 RGB edits per skin. The road-only browser recipe matched the staged recipe. All 356 stored pen/background comparisons improved against the original fields. No changes to the release, cards or car.
- Next evidence needed is a matching map view with known road categories. The older code does not establish the exact street categories in G45 or the visibility of a changed field in the vehicle.

## 2026-12-29 · Map colour and illumination

- Decoded the three labelled G45 previews. The [palette comparison](docs/the-unit.md#map-colour-and-illumination) favours Milk → Simple White, Caffé Latte → Simple Brown and Mocha → Smart Brown. Simple Night is the likely common night file. The native file opens remain unobserved.
- Traced 72 setting and illumination cases through the E543 app callbacks. Auto follows vehicle illumination. Forced modes remember changes for the return to Auto. The app queues message 112 with day (1) or night (2) and rechecks Auto during startup.
- Added **Map modes** to the [offline studio](docs/studio.md#check-map-colour-and-illumination). Verified all 18 combinations in the browser, including opening the predicted skin in the editor. The stock download, car and cards were untouched.
- A useful independent check would be six same-view screenshots from a matching G45 system, one per colour in each forced mode. They could test palette appearance but would leave file-open timing unresolved.

## 2026-12-29 · First working offline studio

- Built the [Gen4 studio](docs/studio.md). Four real 7200 skins supply 1,509 records each. The 13 feature assignments and geometry in the test map are illustrative.
- Compiled day and night experiments, then verified that the browser export compiled to identical files. Day changed 39 bytes and night changed 37. Reversing each edit restored the entire source in memory.
- Read the manifests directly from all 59 APKs in the extracted E543 system. Twelve apps declare a boot receiver and twelve request persistence. Only two declare both. No claim about runtime cost follows from those counts.
- The JavaScript folder checker read all 681 download files through Node and matched the Python verification. Chrome automation could not select the local directory. Browser controls were tested with generated input. No physical card or vehicle test.
- Next, establish which 7200 resources the navigation engine selects. Archive IDs, colour names and a working desktop preview cannot identify the active in-car styles on their own.

## 2026-12-29 · Current U.S. download verified offline

- Verified all 680 payloads against the Hyundai manifest. The previous 59-file subset matched by SHA-256. The download is the working baseline. The factory image stays a comparison source.
- Corrected the skin reader. Byte patterns previously treated as colour markers also occur inside float fields. Record offsets and global style references now drive comparisons. Fourteen road keys matched across seven distinct skins. Editing three RGB bytes per key in memory, reparsing and undoing restored every original byte.
- Indexed the three junction artwork archives and compared the day, night and overlay WebPs by ID. The private viewer passed a browser check of 101 entries and 206 displayed images. Seventeen synthetic tests passed.
- Updated [the evidence on replacement media](docs/the-unit.md#current-download-and-media-2026-12-30). The previous clone failure does not reveal the exact E483 check. No vehicle or card interaction, installation, teardown or purchase.
- Next, establish how the downloaded navigation UI selects its map skins. The three menu labels and four skins do not establish a mapping by themselves.

## 2026-12-04: diagrams in every doc

Done
- 21 Mermaid diagrams across all ten docs: the ways in, the three roads, the update's layout and checks, the card check, the one-way door, the boot snapshot, the app groups and risky dependencies, the bench plan, the USB Copy rows, the bootloader's routes into recovery, the 8" wiring, the 9.2" comparison, and a reading map.
- README's block diagram redrawn top-down to read at GitHub width.
- Dated docs got diagrams of what they already said; the two later facts drawn into them carry an "Added 2026-12-04" line. `what-we-know.md` only gained a section at the end.
- Colours in the diagrams: blue read in firmware, amber unconfirmed, red closed, green confirmed or chosen.

## 2026-12-04: front-page docs for the public repo

Done
- `README.md`: what the project is, the unit (table and block diagram), every door in with its E543 and E483 state, the plan, a two-day timeline, the grading scheme, scripts, the rules, what is left out on purpose, and what outside help would be useful.
- `docs/README.md`: reading order for the docs, with which files are current and which partly superseded.
- Ran `scan_public.py` before committing: 0 hits. Nothing touched the car.

Next
- Owner's call: a licence, and the GitHub description and topics (both public-facing).

## 2026-12-04: copy card tried in the car: refused

Done (owner, on the car)
- The verified clone (byte-identical to the image, checked again before the test) went in the car's slot, once with the lock tab on and once off.
- Both times the unit showed "Failed to authenticate navigation" after it restarted. The car has never been on Wi-Fi.

Learned
- That wording is the unit's own message for a failed card check (same string in E543's popup app). The check is local: it reads the card's factory-set CID and compares it with data on the card. No network is involved.
- So E483 runs the card check on a North America unit. E543 runs it for China only. This was the open question; it is now answered for this car. [C]
- The clone was not made wrong. Writing an image copies the card's contents; the CID is set by the card's maker and is not part of the contents. `write-clone.sh` reads the CID only to refuse the original card.
- A restyled copy on an ordinary card is therefore not a route on E483.

After the test
- The original card is back in the car and nav works as before (owner).
- Owner: Hyundai's updater asks for a new 32 GB card, not the car's own. That fits E543 not running the card check on North America units: an updated car ends up on an ordinary card.

Next
- Owner: engineering mode photos, as before.
- Routes left for a restyled nav screen, each the owner's call: edits on the original card itself (it passes the check; restorable from the image), or E543 on the unit (does not run the check here, cannot go back to E483).

## 2026-12-04: map card image cloned onto a spare SD card

Done
- Checked the 2026-12-03 card image against its saved SHA-256: match. (The owner's notes named `manifest.sha`; the file is `SHA256SUMS`.)
- Wrote it to a spare 32 GB SD card (an old Raspberry Pi card, erased with the owner's yes, no backup) in the Linux box's built-in slot with the new `scripts/card/write-clone.sh`. Read back the image's full length and compared: PASS.
- The script refuses unless the target is a native SD device with a readable CID that differs from the protected cards' CIDs, is larger than the image, is not a system disk, and is not write-protected; then asks for the device name typed in.
- The spare's registers and a note are in `private/card/2026-12-04-spare/`.

Learned
- The spare differs from the original in CID (so serial, maker and name) and in size (32 GB vs 16 GB; the extra space is left as it was). If the unit checks either, the copy-card test will show it.
- A built-in SD slot cannot be ejected from software; the first run's eject step failed harmlessly. The script now flushes, unmounts anything the desktop remounted, and says the card is safe to remove.

Next
- Copy-card test in the car: owner's call and timing. Nothing goes to the unit.

## 2026-12-03, late: skin style types labelled; the bootloader's routes into recovery

Done
- Labelled the skin's style types from the map engine's class names; `skn_dump.py` now prints them and can write a page of colour swatches (`--html`).
- Decompiled the E543 bootloader at its load address (`ghidra_decompile.py` gained `--base`). Static only.

Learned
- Style types: 0 patterned buildings, 1 base map areas and background lines, 2 roads, 4 image symbols (sky, fog, junction view, start and goal marks), 6 street map, 7 text and fonts, 9 route line and arrows. Types 3, 5 and 12 are not identified.
- The engine's strict-theme flag is a one-byte setting that defaults to on. No code reading it was found.
- The bootloader goes to recovery in three cases: an input pin read high at start (forced, and only on boards with a certain flag), a recovery command file on the cache partition, or when the kernel-boot command returns with an error. In each case it loads the recovery image and skips the snapshot.
- So a unit whose kernel or ramdisk will not start lands in recovery by itself, and recovery can reinstall Hyundai's signed package from USB or the card. That is a floor under a bad flash on E543. It does nothing for an Android that boots with a bad setting, and it cannot bring back E483.
- Owner: no bench unit for now. The two on-car looks (engineering mode photos, plain copy card) come later.

Next
- Where the force pin goes on the board; whether the micom drives it.
- E483's bootloader and recovery are unread.

## 2026-12-03, late: the nav screen's look is plain data on the card

Done
- Parsed the card copy's skin and theme files and decompiled the E543 map engine's loader. Static only: nothing built, nothing written outside `private/`.
- New scripts: `scripts/firmware/theme_image.py` (list or export the theme textures), `scripts/firmware/skn_dump.py` (dump a skin, diff two skins).

Learned
- The theme image file is an index plus 2,189 raw textures with their mip levels: building faces, ground, road and lane strips, signs, POI icons, route lines, landmarks. No compression, no checksum.
- A skin file has a header, 824 feature-to-style records and fixed-size style tables holding colours, widths and texture numbers. The parser accounts for every byte. In both STD40 and STD45, the day and night skins differ in 146 style records and 10 feature-to-style records. Six of those 10 have different style-ID lists.
- The E543 loader checks the skin's 7-byte magic and nothing else that was found. One flag named for a stricter check exists; its use was not traced.
- So map colours, line widths and artwork can be changed by same-size edits on a copy of the card, with nothing written to the unit. Nav map view only; home, radio and climate screens live in the unit's apps.
- Lean list, two risky items re-read: disabling the voice handler cannot trigger its "has died" path (that fires on a process death, not an absent app); the telematics service is used by the phone code without a null test in one place, so it stays a bench-only test.

Next
- Untested everywhere: whether E483 accepts a copy card at all, and whether its engine checks more than E543's.
- Owner's call before any card is prepared.

## 2026-12-03, USB diagnostics and recovery research

Traced E543's built-in log exporter, USB volume mapping and recovery-mode selection. Compared the boot defaults and snapshot script with period documentation and public menu photos. The car's E483 USB Copy screen and a working rollback remain unverified. [Research notes](docs/usb-and-recovery-evidence-2026-12-03.md)

Updated the unit overview, lean study and private USB, recovery and snapshot notes. Corrected the earlier assumptions that the factory image rows capture every partition and that every snapshot validation failure leads to a successful cold boot.

Follow-up review confirmed that the image helper expects a script on USB. How Hyundai distributed its imaging script remains unknown. The bootloader contains a boot-failure recovery message whose triggering conditions remain untraced. The E543 shell has NetBSD ash provenance. The verifier finding is a static inference. The reviewer could not independently fetch the manual page.

## 2026-12-03, diagnostic stick script drafted for review

Reviewed the private USB-runner notes and checked the log options in the extracted E543 binary. Drafted `scripts/diagnostics/stick-report.sh` for manual use from an existing shell. It sends a bounded Android log and kernel diagnostics to standard output. E483 compatibility and access remain unverified. Nothing was staged on removable media or run on a head unit.

## 2026-12-03, night: a way in from the screen on E543 (read, not tested)

Done
- Decompiled the boot image's `init` and the unit's own `openssl` tool, and re-read the engineering-mode "USB copy" screen. Static only: nothing built, nothing run.

Learned
- On E543, two rows of engineering mode's "USB copy" screen start a root helper. It looks for a folder on the USB stick, runs a verifier shell script over two script files there, and if that returns success runs the first script straight from the stick as root.
- Static analysis suggests the E543 verifier may accept a script after a verification error. Actual behavior on a unit remains untested.
- The factory image rows identify the requested job. Their storage coverage and restore procedure remain unknown.
- The boot-time card monitor is an empty stub: nothing runs from a card or stick on its own.
- Repacking Hyundai's update for E543 stays closed: it needs two private keys that are not in the package or the firmware.
- Whether E483 has the same screen rows and helper is unknown. If it does, the same route could copy E483 off the car's unit before any update.

Next
- Owner's call: look (only look) at the "USB copy" tab in engineering mode on the car and note which rows exist.
- Nothing is to be put on a stick or run without the owner's yes to that specific script. The first one should only read.

## 2026-12-03, night: the main micom image, disassembled

Done
- Disassembled the main micom image from the E543 package with Ghidra (Renesas V850, about 9,000 functions) and traced how factory mode is entered. Static only; nothing run or written.
- `scripts/firmware/ghidra_decompile.py` now takes raw images (processor and vector table given). New `scripts/firmware/stack_frames.py` lists message frames built on the stack.

Learned
- Factory mode is not a CAN message. It is an input pin on the micom: held low, the micom opens a serial line and tells the processor "factory mode on".
- Factory commands, including the USB role switch, then arrive on that serial line. The command parser has one caller, the factory task; no CAN path into it was found.
- So on E543 the chain is: factory pin low, one command on the factory serial line, the phone port becomes a USB device, ADB over a USB cable, root through the setuid helper.
- Where that pin and serial line come out (rear connector, debug connector, test pads) is not in the firmware. Line testers work on closed units, so an outside connector is plausible; it needs the board or a complete pinout.
- A CAN adapter does not open this door. It stays useful only for listening to the car.
- The car's own micom is an older build and was not read.

Next
- Owner's call: a bench unit, or pulling the car's unit to photograph the board and its connectors.
- Offline: check the published connector pinouts for unassigned pins that could be the factory pin and serial line.

## 2026-12-03, night: the USB port's role switch, traced

Done
- Followed every caller of the USB role switch in the E543 dumps, and the factory command path behind one of them. Looked at the main micom image. Nothing run or written.

Learned
- The port's host/device role is a pin the processor drives. Three things can flip it: a hidden engineering screen no menu reaches, the telematics service at start-up if a saved flag is set (nothing in the image sets it), and a production-line command from the main micom.
- The production-line command is honoured only after the micom has first put the unit in factory mode. Both commands come from the micom.
- Where the micom takes them from (a CAN diagnostic session, a serial line, the debug board) is inside the micom image, which is plain but has no readable strings. Its start looks like a Renesas V850. Not disassembled.
- The phone port is very likely the one that switches: the iPod/CarPlay daemon drives the same pin controller, and wired CarPlay needs the car's port to act as a device.
- Flipping it gives ADB over USB only if the ADB daemon is running: always on E543, probably not on E483.
- So a CAN adapter is neither justified nor ruled out yet. It depends on the micom.

Next
- Optional: disassemble the micom image to find how factory mode is entered.

## 2026-12-03, night: the card image copied here; what the card holds

Done
- Card image and a bundle of its small files sent from the Linux box over the private network. Image hash matches the one taken at imaging; all 361 bundled files match their recorded hashes. Both sit in `private/card/`. The card image now exists on two machines.
- The nav app file found on the card was disassembled and searched. The 2025 update's nav libraries were searched for the card files they open (new helper `scripts/firmware/wstrings.py`, for wide-character strings).
- Nothing mounted, run, built or written.

Learned
- This is the card, not the unit's software. E483 is still unread.
- The card is data only: map, search, voice data, fonts, sounds, skins. Nothing on it is code the unit loads. No route to run our own code through the card.
- The nav app file on the card is a 2013 debug build for an older generation of unit. The unit only checks that the file exists. It contains no card check, and says nothing about E483's own nav app.
- The nav screen's colours, icons, fonts, beeps and guidance voice are ordinary files on the card (sounds are plain WAV, fonts plain TrueType; skin and theme formats not yet parsed). A copy card with those changed would restyle the nav screen with nothing written to the unit. Not tried.

Next
- Owner's call: try a plain copy of the card in the car (does E483 accept it). That gates any card-side restyling.
- If yes: parse the skin and theme formats offline.

## 2026-12-03, late: a leaned-out E543, studied offline

Done
- Offline study of slimming and customizing E543, written up in `docs/lean-e543-study-2026-12-03.md`. Three parts: the boot snapshot, an app and service dependency map, and how changes could be applied. Private detail in `private/firmware/notes-lean.md`, `notes-snapshot.md`, `notes-apps.md`.
- New helpers in `scripts/firmware/`: `lzo1x.py`, `manifest_summary.py`, `str_xref.py`, `app_table.py`.
- The PC Navigation Updater's program text was read (owner allowed it; not run). It works by Windows volume serial and formats the card itself; no sign it reads the card's CID.
- Nothing built, signed, installed or run.

Learned
- The unit makes its own boot snapshot about 40 seconds after any cold boot. A changed system needs one forced cold boot, then re-snapshots itself.
- 59 apps: 27 to keep, 16 safe to drop (about 15 MB), 15 risky (about 75 MB: voice, telematics, media players, menus, satellite data), 1 unknown. Nothing enforces the app set.
- The home screen is the stock launcher; a vendor component in the system process names it, so a replacement must keep its name.
- The app-signing certificates (platform and shared) are the chip vendor's published development ones. Our own apps could be system apps, or replace factory apps as updates.
- No way to install an app from the screen. Applying anything needs a root shell: the internal debug connector.
- The unit's kernel has no exFAT: a 32 GB card, not larger.

Next
1. Owner's call: a bench unit (plus screen). Everything in the study's experiment list happens there.
   - Asking prices seen 2026-12-03 (listings, not sold prices): navigation head units for the 2015-16 sedan about $70 to $430, most $100 to $225; screens about $90 to $190. So roughly $200 to $400 for the pair, before harness pigtails.
   - Which part numbers are the 8" Mobis unit and which the 9.2" LG one could not be settled from public pages. The sure way is the label on the car's own unit, or a dealer lookup by VIN. The bench unit must be a US-market DH standard-navigation unit, or Hyundai's update will refuse it.
   - The owner has a spare Raspberry Pi 3B. It can be the bench computer: serial console from its own 3.3 V UART pins, ADB over Ethernet, and CAN with a small add-on board. Check signal levels before connecting anything.
   - Owner's idea, not researched: move the car to the 9.2" system and use the car's 8" unit as the bench unit. No write-up of an 8"-to-9.2" conversion was found in one search. It would need at least the head unit, the larger screen and its bezel, the console knob, and coding.
2. Unchanged: photograph engineering mode on E483; copy the card image to a second place; try a clone card in the car when the owner says so.

## 2026-12-03, late: the card's CID tested, apps surveyed, road chosen

Done
- Ghidra decompile results recorded (previous entry). `scripts/firmware/app_survey.py` added.
- The car card's CID tested against the E543 card rule. Private detail in `private/ids.md` and the private card notes.
- Quick survey of the unit's 59 apps and boot services (private notes).
- Started and stopped research on replacing the brain.

Learned
- The card carries the Hyundai marker in its CID, so it was made under this scheme and is not a retail card. Its date code decodes to 2015, second half, which is also when the card was made.
- With the version file and map header from the image (read on the Linux machine): the card passes the E543 rule in full. Marker, date code and checksum all match. The version the rule uses is July 2015, not the March 2015 build date in the map header. Card and map were made as a matched pair.
- The check library is dated 2014, older than E483, so E483 very likely contains it. Whether E483 runs it on this car is still unknown. A clone on a generic card would fail it wherever it runs; trying a clone in the car is the test.
- About 45 of the 59 apps do nothing for the owner: telematics on a dead modem, voice recognition, satellite data, an app store, media players.
- Screen link is a single-pair serialized link with a UART side channel; camera is composite through a TW9900 (see `docs/the-unit.md`).

Decided (owner)
- Replacing the brain is out. Scope is the factory software, leaned out and lightly customized, CarPlay folded in if possible.

Next
1. Offline study of a lean E543: which apps and services can go, what depends on them, and what the boot snapshot does to any change.
2. Still open and unchanged: photograph engineering mode on E483; copy the card image to a second place; a bench unit before anything is flashed.

## 2026-12-03, Linux box: the card, imaged

Done
- Repo cloned to the Linux machine. Map card imaged read-only in its built-in slot with `scripts/card/image-card.sh`: 16.0 GB, read twice, hashes agree. Lock tab was sensed; the desktop had auto-mounted it read-only. Nothing written to the card.
- CID and the other registers saved. Everything is in `private/card/2026-12-03/` on the Linux machine, with `notes.md` beside it. This is the only backup of the card until it is copied somewhere else.
- `scripts/card/fat_ls.py`: lists and reads files in the image without root or mounting.
- `image-card.sh`: now hands `private/` and `private/card/` back to the user (the first run left them root-owned).

Learned
- The card is one FAT32 partition, no hidden partitions. Top level: map data, the nav APK, licence texts, voice recognition data.
- Map data version on the card is 2015.03 (first half of 2015). The card itself was made in the second half of 2015, and its product name is not a retail one.
- The card rule could not be run here: its detail is in the private notes on the Windows machine. If the rule takes its half-year code from the card's manufacturing date, this card would not match its own map, which would say E483 cannot be enforcing it that way. Open until tested.

Next
1. Test the CID against the rule: bring the rule here, or the CID line to the Windows session.
2. Copy `private/card/2026-12-03/` to a second place.
3. The rest of the list below is unchanged.

## 2026-12-03, night: the update, taken apart

Done
- Hyundai's update (downloaded by the Navigation Updater, not loaded onto any card) copied without the map data to `private/firmware/` and unpacked offline. Nothing run, nothing near the car.
- Written up in `docs/update-teardown-2026-12-03.md`; `docs/the-unit.md` revised. Private detail in `private/firmware/notes*.md`.
- `scripts/firmware/`: unpackers, a small Dalvik disassembler, string tools. `scripts/scan_public.py` checks tracked files for private material; run it before every commit.
- No tool downloaded in the first pass (see Ghidra below).

Learned
- Installs `ST.DH.USA.E543.250408`. 24 GB: needs a bigger card than the car's.
- The unit is a Freescale i.MX53, Android 2.3.4, Linux 2.6.35.3, 800x480 LVDS panel. It boots from a hibernation snapshot.
- Everything opens. E543 only accepts updates signed with two Hyundai keys; older units fall back to unsigned checks and a test-key package. Installing E543 is one-way.
- E543 leaves a root console and adbd running, reachable through an internal debug connector.
- Engineering mode: gesture and code table confirmed; two doors skip the code; variant coding writes on tap.
- The card check reads the card's CID, is not tied to a car, and only runs on China units in E543.
- The test key on the legacy package is the chip vendor's published development key: the certificate is byte-identical to the one in their public Android tree, private half beside it (checked later the same night; the private file was not downloaded).
- Ghidra (owner downloaded Ghidra 12.2 and a JDK to `C:\git\ghidra`; PyGhidra installed offline from its bundled wheels; `scripts/firmware/ghidra_decompile.py` drives it). Two results:
  - The setuid helper sets uid and gid to root and starts the shell with the caller's arguments. No caller check. Confirmed, no longer inference.
  - The card rule: a Hyundai marker in the CID plus a year and half-year code that must match the map data version on the card, plus a checksum. Not tied to a car. Detail in the private card notes.
- Notes that were wrong: "the card is authenticated against the car" (not in E543), "the update erases the original card" (it cannot fit on it; a second card is the way), "ADB can be switched on from engineering mode" (page is unreachable, adbd already runs).

Next
1. Image the map card on the Linux machine (unchanged).
2. In the car, with the owner's go: photograph engineering mode on E483. Look, do not tap list entries; variant coding writes at once.
3. Decide on road 1. Recommendation: not on the car's unit until a bench unit exists.
4. When the card is imaged, test its CID against the rule in the private card notes. A fit hints that E483 may check the card.

Buy list: unchanged. A bench unit on **old** firmware is now worth more than one already updated.

## 2026-12-03, evening: remote, and the updater

- Pushed to a private GitHub repo, then the owner chose to delete it: not wanted on that account. Local repo has no remote now. Ask which account before creating another.
- 9.2" research moved to `docs/reference/`. `scripts/card/image-card.sh` written for the Linux machine (syntax-checked, not run).
- Hyundai's US update site lists an April 2026 software update covering the 8" 2014-16 Genesis. Owner will download it with the Navigation Updater onto a spare card or stick; it goes in `private/firmware/` for offline teardown. The car's card stays away from the updater.

## 2026-12-03, later: the unit is identified

Done
- Five screen photos filed in `private/photos/`; identifiers in `private/ids.md`.
- Read the Gen4 posts across all 114 pages of the XDA thread (through Chrome; it blocks plain fetches).
- Wrote `docs/the-unit.md`, the living page for this car's unit. Access codes went to `private/gen4-access.md`.

Learned
- It is the 8" Mobis "Standard Gen4" unit: Android 2.3.4, still on the factory 2015 software, never updated.
- So the 9.2" work (MeeGo, SSD, the public repos) does not apply to this car. The SSD lag fix is off the table.
- Engineering mode on this unit: Storage screen, 5 taps bottom-left, 1 bottom-right. Mostly for looking.
- Gen4 has no public root. The update zip's password is known; a repacked SD flash is reported once.
- A CDMA modem: Blue Link is probably dead for good.

Next
1. Image the map card on the Linux machine, read-only, with CID. Card back in the car.
2. In the car, with the owner's go: open engineering mode, photograph every page, change nothing.
3. Owner downloads Hyundai's update with the Navigation Updater onto a **spare** card or folder, never the car's card. A session takes it apart offline: SoC, card check, what the new build closes.
4. Then decide on road 1, 2 or 3 in `the-unit.md`.

Buy list, revised
- Now: nothing.
- For road 3 or any bench work: a used 8" DH or Sonata LF unit plus its screen. Price not checked.
- CAN adapter (listen-only capable): only when road 3 starts, for the touch and Multimedia-CAN pairs.
- Dropped: SATA adapter and SSD (that was the 9.2").

## 2026-12-03

Done
- Repo made. `private/` gitignored. `CLAUDE.md` holds the hard rules.
- Second web pass against the starting notes. Written up in `docs/findings-2026-12-03.md`.
- Nothing touched on the car or the card. Nothing downloaded except public READMEs and NHTSA bulletin PDFs (read, not kept).

Learned
- The 9.2" unit (LG "DHAVN", MeeGo on an Intel Atom, SATA SSD inside) has been opened in public since mid-2026: root through the stock SD updater, public image builder and patches, Android Auto running on stock 2015-16 hardware.
- The 8" unit is Android (Mobis), has an official Android Auto / CarPlay update, and authenticates its map card.
- Which unit this car has is not known. No HUD points at the 8", against the notes' guess.
- Head unit connector pinouts are in the online service manual. Hidden-menu entry and PINs are posted.

Next
1. Owner: copy the version-screen photos into `private/photos/`; say whether there is a rotary knob on the console.
2. Identify the unit from those. Everything forks there.
3. On the Linux machine: image the map card read-only with its CID (steps in `docs/what-we-know.md`). Card goes back in the car after.
4. Read swap-thread pages 4-15 (teardown photos, earlier GitHub link) and the three variant-coding TSBs.

Buy list (nothing bought; waits on step 2)
- Either unit: nothing needed for the card image.
- If 9.2": USB-to-SATA adapter (~$10) and a 2.5" SATA SSD, 128-256 GB (~$25-40). Purpose: read-only image of the unit's SSD as the backup, then a clone on a fresh SSD as the likely lag fix. Needs the unit out of the dash: trim tools (~$10) and the owner's yes.
- If 9.2" and going further: a used DH 9.2" unit for the bench. Price not checked.
- If 8": nothing yet. Compare S/W VER with `ST.DH.USA.E509.160420` first.
- CAN adapter: demoted. Only when a question needs it.
