# Running E543 Android and its G45 loader on the PC

**2027-01-02 · The desktop viewer starts on factory Home.** [Birch Home · Cabin](birch-home.md) adds a live map, saved radio favorites, Media, CarPlay setup, read-only Climate and a customizable dock. The [traced stock crash](#traced-stock-failure) remains unresolved. [Open the live panel](#open-the-live-panel) or [run an unattended test](#repeat-an-unattended-home-test). [V]

The car remains on E483. The [update assessment](compatibility.md) is a separate question. The [older renderer experiment](renderer-emulation.md) tested what happens when a specific reader is handed a skin. This experiment lets the real app select its own inputs.

## Desktop performance

The December 31 Windows tests started with disposable data on each boot. The stock and two edited Home sessions initialized MicomService, loaded G45 and drew the preview without a full-screen launch request. No broadcast, service, launch, idle or pause timeout, navigation exit or missing GL call appeared in their serial logs. Messages can interleave or be lost. These timings are examples from one PC. [V]

| Check | Previous build | Home workbench |
|---|---|---|
| Full FAT check | 49.5–50.5 s through WSL | Verified by 19.6 s stock and 21.1–22.5 s edited, measured from viewer startup |
| G45 Menu, four taps per run | 0.19–0.27 s | 0.14–0.18 s in the first edited test and 0.13–0.23 s in the Windows repeat |
| All Menus, five round trips | Median 0.65 s to open and 0.43 s to return | Stock 0.53 s and 0.39 s. Edited 0.61 s and 0.36 s. First opening took 1.34–1.37 s. |
| Launcher clock | Stuck on the startup minute | Stock and edited clocks advanced without input. The pixels below row 63 stayed identical across the minute. |
| Phone state | Null pointer in `VLSService.phoneStateCheck_Start` | The phone interface registered and both Bluetooth and Blue Link checks returned idle. |

The first edited Windows run showed the first nonblank frame at 59.1 seconds and the completed Home preview at 85.1 seconds. A second edited run reached that same preview at 96.8 seconds. These include the full card check and board assembly. The previous viewer opened the full map at 118.6 seconds, a different endpoint. [V]

The second edited run displayed 2:08, 2:09 and 2:10 on Home. The last two minute changes were **60.03 seconds apart** on the PC’s monotonic timer, sampled every 32 ms. Both appeared about 1.5 seconds before the Windows minute boundary. The guest used Eastern time and the Windows desktop used Central. This measures a single interval while awake. [V]

The menu tests start when the viewer writes a touch. All Menus waits for the actual grid or Home tile region to match. The map test waits for a substantial framebuffer change at each toggle. Times exclude the final Tk repaint. The preview opened the full map, which panned and recentered. One 1.27-second drag produced 13 distinct framebuffer timestamps versus 17 in an earlier run. The trials do not establish a higher sustained frame rate or performance during guidance. [V]

**Separate CarPlay issue.** One edited start logged a null pointer exception during the speech-volume call after the telephony level arrived. The first speech request never appeared on the virtual controller. The restarted service then received all four levels. The stock and repeated edited starts received the levels without that exception. An audio exception still produces exit status 3 even after recovery. No phone, audio routing or playback was tested. [V]

### One-hour Home test

In a separate one-hour edited run, the touch log remained empty. About 42 minutes after guest boot, Android’s `system_server` received `SIGSEGV`. The first reported stack frames were in `libdvm.so`. A telematics worker also logged a null pointer exception during the restart. The logs do not establish the cause of either failure. [V]

Android started a new system server, G45 initialized again and the launcher received more map previews. The first count found 40 minute broadcasts before the crash and 16 after it. Two more before the crash had interleaved log tags. The runner correctly reported `crash observed` even though the session reached its time limit. [V]

Replaying the complete serial log places the tombstone between **41:49 and 41:50** from the guest RTC boot line. The debugger reported thread 1208. Ten subsequent Dalvik dumps of that thread showed Binder dispatch in `ITM_HSCANService$Stub.onTransact`. Dalvik also reported a fatal wait for thread suspension. The telematics worker exception appeared later. These observations identify a thread and a time interval. They do not show what caused the fault. [V]

There were **1,160** preview deliveries before the tombstone and **44 more** before the replacement system server started. The new server's first preview appeared at **44:08–44:09**. Both starts got a cold reply, last power state and four volume replies. Only the first start got an explicit supply-on notification. The radio manager logged 90,812 connection retries, and the telematics socket logged 400 failed setup calls across the two starts. [V]

#### Matched stationary retest

The next two boots used the same four-CPU board, first stock and then edited, for 3,600 seconds each. Both checked the manifest and all 680 payloads. Neither received a touch or a launch request for the full map. Each logged one system server, one navigation start, an explicit supply-on message and all four volume replies. Neither log showed a crash, application timeout, navigation exit, volume exception or alarm fallback. The earlier failure remains unexplained. [V]

| Home run | First preview after boot | Last preview | Previews | Minute broadcasts | Radio retries | Telematics connection failures |
|---|---:|---:|---:|---:|---:|---:|
| Stock | 51–52 s | 3,597–3,598 s | 1,668 | 60 | 92,345 | 200 |
| Edited | 62–63 s | 3,596–3,597 s | 1,678 | 60 | 92,285 | 200 |

The first report for the edited hour flagged incomplete timing. The factory clock rolls over from 12:59 PM to 1:00 PM and marks AM and PM separately. Accounting for that field restored the time bounds. One interleaved minute message was recoverable from the nearby service tag and the receiver PID in other intact messages. The table uses the corrected replay. The final pair of screenshots reproduced the [Milk comparison](#home-screen-comparison). [V]

#### One hour with simulated inputs

The [virtual board](../scripts/gen4lab/vm/init.virt.rc) now starts E543’s own `sxm65hd` and `submicomd`. The radio manager had been retrying its missing service even with the radio tile off. The second daemon provides the socket the telematics service expects. Its simulated SPI output goes to a [guest-only reader](../scripts/gen4lab/vm/spi_sink.c) that discards bytes and sends nothing back. The [power controller](../scripts/gen4lab/vm/coldboot.c) announces supply once per acknowledged cold start, including after another Android startup. A synthetic test covers two handshakes and duplicate acknowledgments.

Two more 3,600-second boots each included [one short drive](#drive-on-factory-home), a light cycle and the remaining time in Park. Both logged one system server, one navigation start, all four volume replies and 60 minute broadcasts. G45 reported the three checkpoints in order and a peak display speed of 46.8 km/h on both runs. Neither recorded a crash, radio connection retry or telematics socket setup failure. [V]

| Board during test | Home previews | First preview | Last preview | Secondary controller output |
|---|---:|---:|---:|---|
| Edited, stock services running | 1,656 | 48–49 s | 3,599 s or later | 7,259 failed SPI writes |
| Stock, same services plus SPI reader | 1,677 | 47–48 s | 3,597–3,598 s | 7,261 logged sends, zero failed writes |

The original edited report said `incomplete graphics probe`. A second thread wrote between the launcher tag and its binding completion message. Replaying the log with the earlier start marker and nearby launcher tag restored that check. The stock run exited successfully with the revised parser. The board changed between runs, so this pair cannot isolate a card effect. No test established a cause or permanent fix for the earlier crash. A separate 220-second stock drive reproduced the intermittent CarPlay speech-volume exception and subsequent recovery. [V]

One trial used a single emulated CPU to match the physical core count. Its first preview arrived after 230 seconds and the startup probe timed out. The desktop lab retains four emulated CPUs. These timings do not predict speed on the car’s Cortex-A8. [V]

### Two hours on the same board

We ran stock and then edited on revision `6cc3451`, before adding the simulated tuner. Each disposable guest had four virtual CPUs, the same services and SPI reader, 7,200 seconds from boot, one drive, one light cycle and the remaining time in Park. Both touch files stayed empty. Each check verified the manifest and all 680 payloads. Each guest issued 3,246 card reads and covered the complete Milk and Night files, including all 54 changed bytes in each of those edited skins. [V]

| Card | Result | System servers | G45 starts | Home previews | Minute broadcasts |
|---|---|---:|---:|---:|---:|
| Stock | Crash and automatic recovery | 2 | 2 | 3,360 | 118 |
| Edited | Completed uninterrupted | 1 | 1 | 3,390 | 120 |

The stock `system_server` received `SIGSEGV` **1:08:12–1:08:13** after boot. By then G45 had delivered 1,909 previews and Android had logged 68 minute broadcasts. The replacement server's first preview arrived at **1:10:30–1:10:31**. It received 1,415 previews in total. The final Home map was on the correct street at 300 ft. The edited run's final map matched its parked daylight capture byte for byte. Both runs reached the time limit. A healthy final picture alone would have missed the stock failure. [V]

As in the [earlier edited failure](#one-hour-home-test), the native stack included Dalvik's interpreter. In each log, ten later dumps placed the reported thread in `ITM_HSCANService$Stub.onTransact`. A worker exception followed during recovery. Replay now counts each sampled method under `serverCrashes[].laterThreadFrameCounts` up to the next server start. These later samples cannot identify the faulting operation. The stock failure shows that the palette changes are unnecessary for this crash pattern. Neither two-hour run logged radio service retries, HSCAN connection failures, failed SPI writes or the separate CarPlay volume exception. [V]

Both drives reached all three checkpoints, peaked at 46.8 km/h and completed night and day. The stock report also flagged the gear sequence because the restarted service repeated the final Park and parking brake indications. The checker now evaluates transitions and retains every raw state. The crash, restart and exception still fail the run. [V]

### What the two hours measure

The long test checks whether this **virtual board** can keep Android, the clock and the G45 preview running and recover from a restart. Both late crashes occurred well beyond the normal startup check. It also gives the workbench a stock control for changes to the virtual card. [V]

The paired test used the same read-only E543 system image both times. The edited card differs by 216 palette bytes across four navigation skins. Only Milk and Night were read in these runs. Neither the Android runtime nor the telematics service changed between cards. The comparison cannot establish an effect on the failure rate from one run per card. [V]

Each run sent 64 one-second fixes in Drive, 56 with nonzero displayed input speed. Stock sent 7,151 fixes in total and edited sent 7,149. The rest of the test exercised a parked unit with background services still active. The test covered no button presses, route guidance, sustained driving or audio playback. The car runs E483 on a different CPU and kernel. No result here establishes reliability in the car. [V]

Use a short drive to check visible changes. A 240-second budget usually covers startup, the route and the light cycle on the lab PC. Allow extra time for slower configurations. For an intermittent failure, hold the virtual card fixed and change one board setting at a time. Use longer tests for late failures, and compare stock with edited on the same board when investigating a card effect.

### Following the Android crash

Both late incidents include a native fault inside `libdvm.so`, at different module offsets. Both have later samples of the affected thread in the telematics service's Binder dispatcher. The approximate Java locations also differ. Three older startup failures share a third Dalvik offset, with the audio service dispatcher in two of those later traces. Grouping every Android restart as one failure would obscure these differences. [V]

| Serial evidence | Earlier edited hour, stationary | Stock two hours | Edited two hours |
|---|---|---|---|
| Native system server fault | 41:49–50 | 1:08:12–13 | None observed |
| Map previews in the minute before the fault | 29 | 28 | 29 at both corresponding times |
| GPS update messages in that minute | 54 | 53 | 53 and 51 at the corresponding times |
| Null pointer reported to `setLastGpsData` | 41:36–37 | Six, all after restart | None observed |
| Array bounds exception in `ITM_HSCANService` dispatch | 41:48–49 | Three, all after restart | None observed |

The stock exceptions started at 1:58:48–49, long after the replacement server started. Neither failing minute logged a low-memory kill or an out-of-memory error. Neither exception was present in the other four one-hour control logs. The earlier edited guest had no simulated drive. Both local copies of the telematics dispatcher map the bounds exception's reported line to a switch. Neither contains a direct array access. The trace could be imprecise. These observations narrow the investigation to a recurring service path. They do not identify the exact failing call or prove a compiler, GPS, memory or emulator defect. [V]

`observed.stability.hscanExceptions` reports each matched caller or dispatcher exception with time bounds and the ordinal of the system server period. Zero means no server start was seen yet. A caller exception requires the Parcel read stack. A dispatcher exception requires the remote exception header and the matching method. A later dead-object message during recovery cannot satisfy either check. The unattended runner flags these exceptions even if Android stays up.

`serverCrashes[].nativeFrame` records the first native library and relative offset when present. `laterThreadLocations` keeps the subsequent Java samples separate. `precedingMinute` requires a clock sample 60 seconds before the last pre-crash tick, clock gaps of at most two seconds, a nearby following sample and the same server period. GPS message counts indicate activity only.

The drive report separates fixes sent by the PC from map positions reported by the guest. `fixesInDrive` includes stops in Drive. `movingFixes` uses the controller's motion threshold of 0.1 m/s. The first fix while accelerating can show a positive speed in the rounded telemetry before reaching that threshold.

### Stock Home under two Dalvik modes

On 2027-01-01 we ran the stock virtual card twice on `5552dc3`, factory first and interpreter second. Each fresh four-CPU guest reached the 7,200-second VM time limit. Both returned exit code 0. Neither reproduced a crash, restart or matching telematics exception. One run per mode leaves the effect of JIT compilation unresolved. Keep the factory runtime as the baseline. [V]

| Measurement | Factory | Interpreter |
|---|---:|---:|
| Logged system server JIT starts | 1 | 0 |
| First Home preview after boot | 50–51 s | 46–47 s |
| Home previews | 3,418 | 3,403 |
| GPS update messages logged | 6,323 | 6,351 |
| Minute broadcasts | 119 | 119 |
| System servers / G45 starts | 1 / 1 | 1 / 1 |
| Last guest clock sample | 1:59:58 | 1:59:58 |

The second guest reported `int:fast`. Both boots verified all 680 stock payloads and made the same 3,246 card reads in the same order. The system image, kernel, QEMU and controller binaries matched. The boot archives matched after excluding the interpreter setting. Both kernels reported the same virtual hardware. The generated device trees differed in raw bytes. Two independent regenerations varied with the boot seed. Only the second original tree was available for a property comparison. [V]

Each drive reached all three checkpoints, peaked at 46.8 km/h, switched to Night and back and then stayed in Park. AV stayed off. Neither session had panel input. Each final map matched its own parked daylight capture pixel for pixel. From 1:07:12 to 1:08:12 both logged 29 previews and 53 GPS messages. Both stayed active through the earlier stock exception window starting at 1:58:48. The first minute broadcasts came 70–72 seconds after boot. The 119 broadcasts cover the rest of each run without a missing minute. [V]

**Clock discrepancy.** The VM budget and host wall clock diverged. Session file times indicate about 1:58:15 and 1:57:46 on the host. From the first Drive fix to the final fix, intervals on the simulation timer stayed within 0.98–1.02 seconds. The UTC values sent to GPS advanced 105 and 134 seconds less than that timer. Factory had 111 consecutive pairs with equal UTC and six two-second jumps. Interpreter had 163 and 29. That version scheduled fixes with a monotonic clock and took the UTC payload from the host wall clock. The [four-circuit run](#four-circuits-on-stock-e543) checked the corrected clock. The earlier stock crash had one-second UTC increments throughout. The earlier edited crash occurred without the simulated drive. Treat this as a separate fidelity issue. [V]

### Repeat an unattended Home test

Use the same [verified inputs](#repeat-locally) and run one session at a time. Both commands use the live board, Mesa and the desktop read-back path on Windows. They omit the Tk window and wait for the full report. Save the printed session path and exit code for each run.

```powershell
python -I scripts/gen4_live.py "UPDATE" --stock --drive --unattended --seconds 7200
python -I scripts/gen4_live.py "UPDATE" --recipe private/gen4/experiments/EXPERIMENT/recipe.json --drive --unattended --seconds 7200
```

Omit `--drive` for stationary Home. Use `--seconds 3600` for one hour. Both tests above leave AV off. The [long circuit](#long-drive-with-fm) instead taps the factory Radio/Media tile before leaving Park.

For the [two-hour runtime comparison](#stock-home-under-two-dalvik-modes) keep the same stock input, time budget and drive, and change only `--dalvik`. The default, `factory`, leaves E543's runtime settings alone. The diagnostic modes change a temporary boot property before Android starts its apps. They affect the whole guest and can change boot time or scheduling.

```powershell
python -I scripts/gen4_live.py "UPDATE" --stock --drive --unattended --seconds 7200 --dalvik factory
python -I scripts/gen4_live.py "UPDATE" --stock --drive --unattended --seconds 7200 --dalvik interpreter
```

`interpreter` requests `int:fast`, the fast interpreter option in [Android's runtime startup code](https://android.googlesource.com/platform/frameworks/base/%2B/refs/heads/froyo/core/jni/AndroidRuntime.cpp#562). The report checks for that property and the absence of a system server JIT startup message. `jit20` requests a compilation threshold of 20. The report checks for the threshold property and a JIT startup message. This cannot prove which methods were compiled. The [Gingerbread ARM interpreter](https://android.googlesource.com/platform/dalvik-snapshot/%2B/refs/heads/gingerbread/vm/mterp/out/InterpAsm-armv5te.S) provides a reference for dispatch. Upstream code alone cannot identify the fault in a vendor build.

The first stock checks all reached the three checkpoints, switched to Night and back and kept one system server. The 225-second factory run received its first preview at 47–48 seconds, the 225-second interpreter pilot at 89–90 seconds and the 500-second `jit20` pilot at 53–54 seconds. Only the interpreter pilot had no logged system server JIT start. All three finished well before either known late crash. These runs check configuration and basic functionality. They leave the cause open. [V]

Inspect `report.json` in each private session. Under `observed.stability`, each server entry covers the interval from that process creation marker until the next. `serverCrashes` separately records the counts **before** the crash. `serverExits`, repeated starts and Java exceptions survive a successful recovery. A time pair gives the preceding and following guest clock samples in seconds since RTC boot. The parser uses the guest's named zone, skips ambiguous clock histories and leaves missing bounds null. The serial stream can drop or interleave messages.

The unattended test also checks for an early stop, input, missing controller replies and gaps in logged previews over 30 seconds or minute broadcasts over 90 seconds. The last clock sample must reach within 15 seconds of the budget. These are diagnostic thresholds. A warning can reflect a logging gap. Review `homeWarnings` even if the viewer stopped on a healthy screen. Exit 3 preserves failures and incomplete observations. To inspect earlier runs without modifying any files, supply one or more private serial logs.

```powershell
python -I scripts/gen4lab/vm/stability.py private/gen4/arm-lab/runs/guest-EXAMPLE.log
```

### Recording Binder dispatch

Add `--trace-binder` to the live command to record an optional trace inside the disposable guest. Factory Dalvik remains the default. After Android boot completion the guest enables transaction, receipt and selected signal events on a common kernel clock. A dedicated virtual port carries the metadata into a compressed `.binder.gz` file next to the serial log. The trace includes thread names and IDs, transaction codes and timing. It captures no Parcel payloads. Keep it private. Tracing adds work and can affect scheduling.

```powershell
python -I scripts/gen4lab/vm/stability.py --binder private/gen4/arm-lab/runs/guest-EXAMPLE.log
```

`observed.stability.binder` matches requests by transaction ID to the actual receiving thread. The telematics counts cover the main thread of the process identified in the serial log, grouped by system server, destination node and code. A reverse reply is a later reply from the receiving thread to the caller. A reply alone says nothing about the value returned. Transaction codes are local to each interface.

For a native system server crash, `crashThreads` preserves the last twelve requests received by the affected thread before a matching signal. The signal must match the TID and type and fall within five seconds of the serial time bracket. A missing match leaves `lastObservedWithoutSignal` separate. That list can include later activity. Review `binderWarnings` for missing, dropped or incomplete trace data. Older sessions without a trace cannot supply this evidence.

### Traced stock failure

On 2027-01-01 we repeated the mostly parked workload on `38d4853`. The stock run reached its time limit and **failed**. The four-CPU board ran factory Dalvik, with one JIT start in each system server. It completed the 495 m drive, all three checkpoints, the return to Park and a light cycle. AV stayed off and the panel received no input. [V]

```powershell
python -I scripts/gen4_live.py "UPDATE" --stock --start home --drive --unattended --seconds 7200 --dalvik factory --trace-binder
```

The VM verified 680 stock payloads. The system image, kernel, QEMU and controller binaries matched the [earlier factory run](#stock-home-under-two-dalvik-modes). Both made the same 3,246 card requests by sector, size and count. Their order differed. The two boots had different raw device trees and this one added tracing. All 7,146 GPS fixes used consecutive simulated seconds even as the host wall clock ended 187 seconds behind. [V]

| Time since the guest read its RTC | Observation |
|---|---|
| 51:04–51:53 | Four null pointer exceptions reading replies to `setLastGpsData` and one array bounds exception in HSCAN dispatch. |
| 52:09–10 | `system_server` received SIGSEGV. The top frame was in Dalvik's `dvmInterpretDbg`. |
| 55:10–11 | First Home preview after the automatic restart. A separate telematics worker exception occurred during recovery. |
| 1:47:44–45 | Last of 3,012 Home previews. Clock messages stopped too. |
| 1:59:54 | G45 still logged a timestamp. The panel remained frozen until shutdown. |

**The crash.** The kernel trace shows the faulting thread replying to a speed query, then receiving synchronous transaction 108 from the telematics main thread. The first matching SIGSEGV followed **447 µs after receipt**. Both E543 HSCAN proxy copies assign 108 to `setLastGpsData`. Ten later samples of the thread show HSCAN dispatch and the caller reported a dead server at that method. This was the only one of 2,709 deliveries of that call to the first server without a recorded reverse reply. The other 2,708 had a median delivery-to-reply time of 468 µs. Replies can carry exceptions. The active call is identifiable, but the reason Dalvik faulted remains unknown. [V]

**The later stall.** The replacement server had 2,729 GPS write deliveries and matching reverse replies. Its final five synchronous requests reached five different threads without recorded replies. The first came from `NaviGLThread`. The first three targeted the same node. No second native server crash was logged. G45 recorded 130 more display positions after the last Home clock message. [V]

**Trace coverage.** The trace captured 70,569 requests to the two servers and reported no drops. The last event was at kernel second 6,486, about 714 seconds before the VM deadline. The original `binderWarnings` check compared against the last Android clock message at second 6,465, so it missed this gap. Compare the final event with the time limit as well. Silence alone cannot distinguish a blocked service from a loss of observation. The replay of both logs reproduced the report. All times and fault evidence apply to this virtual E543 board. [V]

### Home screen comparison

At the default 300 ft scale, the preview above the street banner had 5,238 changed pixels out of 131,140. **3,970** matched exact stock-to-edited Milk color pairs. All three other palettes scored zero on those same pixels. The right half below the status bar was identical. The earlier full-screen test at that scale had 6,863 exact matches out of 241,200 pixels. The two rectangles cover different views. [V]

After the [simulated drive](#drive-on-factory-home), both runs were parked on Leforge Road. The daylight preview had **886** exact Milk transitions among 1,450 changed pixels. With the lights on, **790** of 1,256 changed pixels matched Night. Each of the three other palettes scored zero in the respective views. Switching the lights back off restored each daylight preview byte for byte inside the comparison rectangle. The final frame of each hour still matched that restored preview. G45 read the complete Milk and Night files, including all 54 edited bytes in each on the overlay. [V]

The stock and first edited boots stayed on the launcher and its menus. The card trace covered all 105,654 bytes of the Milk skin, including all 54 edited bytes on the overlay. The other three skin files had no reads in those sessions. [V]

Save a stock and an edited frame with the same street geometry. This command uses the first frame of each, compares x = 4–398 and y = 78–409 and centers the slider over the map tile.

```powershell
python -I scripts/gen4_compare_panels.py STOCK.rgb565 EDITED.rgb565 private/gen4/experiments/EXPERIMENT/recipe.json --home --check-themes --viewer
```

### What changed

- The guest separates the daemon's short greeting from its first poll. It models a desktop power supply and a remembered AV-off state. The launcher previously reported power off when a tile was tapped. Android now handles the actual taps. The four phone, speech, guidance and ring volume queries get a fixed virtual level of 10. No actual phone, audio routing or playback was tested.
- The [live startup script](../scripts/gen4lab/vm/labcheck.sh) leaves Android in control of Home and the preview. With `--start map` it waits for boot completion, allows 12 seconds for receivers and requests navigation once. A timeout leaves manual controls available. The headless probe keeps its separate schedule.
- The [Mesa bridge](../scripts/gen4lab/vm/mesa.py) groups up to 256 KiB of ordered drawing calls. Queries and synchronization still wait. The host packs Android window pixels in display order and skips retransmitting identical images. Every swap still posts through Android. The launcher requests a separate 396 × 395 GL image for its preview. The driver now supplies that image in GL row order.
- The [card reader](../scripts/gen4lab/vm/media.py) checks the release manifest and all 680 payloads on every live boot. Windows reads the FAT32 image directly. A private pipe carries progress, measured lengths and CRCs to the WSL runner, which checks its release inventory, manifest bytes, directory entries, cluster lengths, image size and modification time. It also compares all four original skins before creating any overlay. Linux-only launches still read all payloads locally.
- The [live panel](../scripts/gen4lab/vm/live.py) maps only the reserved 768,000-byte framebuffer region of QEMU’s anonymous RAM read-only. It compares two samples 2 ms apart before publishing a changed frame. This removes the old full-screen transfer through Android’s virtual serial port. Touch and launcher buttons still go through the guest.
- The guest [alarm device](../scripts/gen4lab/vm/alarm.c) implements the [Android 2.3.4 alarm interface](https://raw.githubusercontent.com/aosp-mirror/platform_bionic/android-2.3.4_r1/libc/kernel/common/linux/android_alarm.h) used by [AlarmManager](https://raw.githubusercontent.com/aosp-mirror/platform_frameworks_base/android-2.3.4_r1/services/jni/com_android_server_AlarmManagerService.cpp). It uses [Linux 3.18 CUSE](https://raw.githubusercontent.com/torvalds/linux/v3.18/fs/fuse/cuse.c) and its [request structures](https://raw.githubusercontent.com/torvalds/linux/v3.18/include/uapi/linux/fuse.h) inside the guest. The service schedules wall and elapsed deadlines while the VM is awake. Android sends its own minute broadcasts. There is no suspend wakeup or clock write support.
- Windows seeds QEMU’s virtual RTC from PC time, accounting for the observed WSL clock lag. G45 selects the time zone. In a trial with Central time set at boot, navigation selected Eastern (code 103) when the default map loaded. The viewer leaves this choice to the factory software. Neither the Windows nor the WSL clock is changed. [V]
- After the simulated cold resume, [Android init](../scripts/gen4lab/vm/init.virt.rc) sends the stock phone startup action to the installed receiver. That gives the real phone service time to register before the voice service queries it. No call state is injected.

## Four-palette test

On separate cold boots, we used a stock virtual card and the same card with a temporary overlay containing just the 216 edited RGB bytes. We left the camera at the same stationary intersection with the 300 ft scale, starting with Milk. We selected Caffé Latte and then Mocha through **Navigation Settings → Map → Map Color**. Finally we kept Mocha selected and chose **Night** under Display Settings. The [steps](#changing-map-colors) use the factory screens. [V]

| Factory selection | Skin | Changed pixels | Exact recipe changes | Matches for each other palette |
|---|---|---:|---:|---:|
| Milk | `SIMPLEWHITE` | 7,358 | 6,676 | 0 |
| Caffé Latte | `SIMPLEBROWN` | 7,358 | 6,675 | 0 |
| Mocha | `SMARTBROWN` | 7,368 | 6,676 | 0 |
| Night after Mocha | `SIMPLENIGHT` | 6,538 | 5,917 | 0 |

Each row compares 241,200 positions in the same [RGB565 map rectangle](#visible-road-color-changes). Four distinct before-and-after color pairs matched in each view. The control columns use the same two images and the other three sets of recipe colors. We counted only exact changes at the same coordinates. These results describe this view. They do not establish how every road class, zoom level or location will look. [V]

Both final runs initialized MicomService, loaded five G45 libraries, opened the navigation window and completed the menu sequence without a navigation process exit, system server crash or missing graphics call in the logs. Both recorded 3,256 virtual card read requests covering 115,136 distinct sectors, including a version-sector control read. Two requests per skin covered all 105,654 bytes. The edited run therefore fetched all 54 changes in each of the four files. The image comparisons establish the visible result separately from disk reads and possible read-ahead. [V]

The two original palette runs on December 30 logged a separate DIPO CarPlay volume exception. Earlier live boots also saw Android broadcast timeouts, navigation restarts and two system server crashes. See the [December 31 retest](#desktop-performance) for the controller changes and [simulated lighting](#drive-on-factory-home) for the newer Home test. Real vehicle integration, audio and installation remain untested. [V]

## What ran

The Windows PC ran Ubuntu 22.04 under WSL2. The first attempt with ARM user-mode emulation ran Dalvik 1.4.0 but lacked Binder and ashmem. The working test uses a complete ARM VM.

| Layer | What the test provides |
|---|---|
| Virtual board | [QEMU virt](https://www.qemu.org/docs/master/system/arm/virt.html), four emulated Cortex-A15 CPUs, 1 GiB of RAM, [Google's ARM 3.18 emulator kernel](https://android.googlesource.com/platform/prebuilts/qemu-kernel.git/+/refs/heads/android10-qpr1-c-release/arm/). The physical i.MX53 uses one Cortex-A8 and a different kernel. |
| Android | The stock E543 root archive, original init, Zygote, Android 2.3.4 framework, package manager and read-only system image. A second in-memory archive describes the virtual board, temporary data and cache, serial log and launcher. |
| Navigation | The installed `HKMC_Navi.apk`, matching optimized code and vendor libraries. The stock service starts in the background for the launcher preview. A normal MAIN/LAUNCHER intent can open `com.mnsoft.navi/.NaviApp`. The original navigation service and loader handle the card. |
| Display | An 800 × 480 RGB565 framebuffer. The [board module](../scripts/gen4lab/vm/gralloc.c) exposes two software buffers through E543's generic allocator. SurfaceFlinger uses PixelFlinger. The optional Mesa driver provides the ES2 context for navigation. |
| Interactive panel | A [desktop viewer](../scripts/gen4_live.py) displays the guest framebuffer. The [virtual input devices](../scripts/gen4lab/vm/touch.c) report one touch contact and fixed front panel keys through the guest kernel. The ordinary headless probe omits both. |
| Radio/Media | The live board routes controller requests to an [in-memory tuner and AUX jack](../scripts/gen4lab/vm/radio.h). No sound or host audio devices. |
| Drive inputs | Two optional guest-only streams carry receiver data and six allowed combinations of motion and illumination. No vehicle interface, physical GPS, phone, antenna or network connection. |
| Storage | One read-only virtual system disk. The optional second disk is a 32,000,000,000-byte file with an MBR partition and FAT32. The board maps Android's external volume to that virtio device and requests a mount from stock `vold` during cold boot. No SD identity is supplied. |
| Isolation | Bubblewrap separates the host filesystem and network. QEMU has no NIC, host drive, interactive console or monitor. The guest gets read-only disk files, and disposable RAM for writable state. The runner never edits the stock application, its checks, the original download or a physical card. |

## Bringing up the vehicle services

The virtual board starts E543's `dipod`. With the observer running, Android reached a wait for the board's suspend service. The guest [power script](../scripts/gen4lab/vm/labpower.sh) uses the stock resume utility for the two transitions on a cold boot. It has no hibernation disk. The framework then reported ModeManager ready, the Micom packet thread started and `sys.boot_completed` reached 1. The probe reads this property without setting it. [V]

The first stock test after that change passed the display mode lookup. The Micom socket was still disconnected and the System UI CAN client threw an exception. Navigation suffered a native crash. The trace contained 433 virtual card reads and zero overlaps with the four skins. [V]

The next board revision provided three missing pieces.

- The Android kernel has no SocketCAN. Stock `cand` restarted repeatedly. An in-guest [local socket](../scripts/gen4lab/vm/can_sink.c) accepts Android clients and discards their writes. No bus, vehicle state, sensor readings or actuator commands are provided.
- Stock `micomd` opens its own tty emulator inside Android under QEMU. A disconnected virtual serial port alone produced boot-mode timeouts. The [virtual controller](../scripts/gen4lab/vm/coldboot.c) answers the startup and volume queries on guest loopback and models a powered desktop. Only interactive builds also acknowledge the display mode selected in Settings. It has no configurable address or access to physical devices. The application and framework are unchanged.
- Mounting the card 54 guest seconds into boot caused the SD monitor to request a power reset. The board now asks `vold` to mount at eight seconds. No power reset appeared in the next stock run.

With the controller attached, the stock daemon accepted the connection and the Android system service logged the incoming boot mode after a retry. **MicomService itself reported initialization.** The runner records the outgoing request, reply, receipt and initialization separately. A boot-mode timeout can precede a successful retry. Neither the CAN client exception nor the display-mode failure appeared. The navigation process still crashed in `eglChooseConfig`. [V]

The controller-enabled pair each made 433 virtual card reads, loading 21,625 distinct sectors with no overlap on the four skins. The order differed. Both added all five libraries and failed in EGL. The edited run captured the Hyundai launcher preparing navigation. The stock snapshot was black. A single timed screenshot can land at a different stage of startup. [V]

## Testing a separate graphics device

The navigation activity asks for EGL configuration 12, an OpenGL ES 2 context and an 800 × 480 pbuffer. The system compositor runs on PixelFlinger ES 1.0. With only that driver available, both navigation crashes above included `eglChooseConfig` in the native backtrace. [T][V]

The optional `--mesa` experiment adds a second [EGL driver](../scripts/gen4lab/vm/egl.c) in the board archive. It leaves the generic Android renderer available for the rest of the system. The new driver sends fixed graphics operations over a private virtual serial port to [Mesa](https://docs.mesa3d.org/egl.html) in a second networkless Bubblewrap process. The [worker](../scripts/gen4lab/vm/mesa.py) gets neither guest disks nor a physical GPU. It uses llvmpipe on the CPU. The window path uses Android's [native window API](https://developer.android.com/ndk/reference/group/a-native-window) to post pixels to the guest compositor.

This is a partial graphics implementation for a single 800 × 480 context. The runner distinguishes the Mesa context, window creation, first swap and engine initialization. A spinner or a successful swap alone cannot establish a map draw. The optional worker requires Ubuntu 22.04's system Python 3.10, libEGL, the GLVND vendor definitions and Mesa's software driver. The setup script does not install these.

### A map from the real navigation process

After adding the [ES2 drawing calls](../scripts/gen4lab/vm/gles.inc) for shaders, textures, uniforms and geometry, the stock app displayed an 800 × 480 road map at 300 ft. Road labels, streets, a position marker and the navigation controls were visible. Mesa counted 35 draw submissions before the first swap. The first screenshot showed the loading spinner. At 30 and 70 seconds after that capture, all 241,200 pixels of the central map area matched across the two stock frames. No navigation crash or missing GL call was logged in this run. There was a separate CarPlay volume exception. [V]

Two trials with edited media lost the navigation activity during startup. Android recorded broadcast timeouts and restarted the process. One of those trials used Home first. The runner reports a process exit separately from a native crash. If the active window after the second capture belongs to the Android launcher, the probe requests the navigation activity one more time. The report records that as `launcherRetried`. It never presses a button in a dialog. [V]

### Visible road color changes

The successful pair used the direct launcher and a fresh RAM disk each time. Both reached Android boot complete, Micom initialization, all five G45 library registrations, successful native initialization and a frame posted to the guest window. Neither needed a second launch. Both still logged a separate CarPlay volume exception. The comparison used the same labeled intersection, orientation, marker position and 300 ft scale in the default view. It required no GPS input or specially chosen map scene. [V]

The [comparison script](../scripts/gen4_compare_panels.py) used the raw RGB565 display output at x = 80–799, y = 75–409. This rectangle excludes the clock and controls at the edges. Comparing the second and third captures 40 guest seconds apart gave **zero** changes in that rectangle within each run. Across the two runs, **7,358 of 241,200 pixels changed**. Of those, **6,676** made one of four exact transitions in the recipe. The remaining 682 changes are outside that exact count. [V]

| Stock RGB565 | Edited RGB565 | Matching positions |
|---|---|---:|
| `b5d8` | `3a6c` | 1,153 |
| `b5d8` | `5b8f` | 841 |
| `c67a` | `534f` | 2,959 |
| `c67a` | `7c52` | 1,723 |

For example, a horizontal road at (197, 338) changed from `c67a` to `534f`. A crossing road at (556, 210) changed from `c67a` to `7c52`. Two source colors can share a 16-bit value, so these counts establish the visible palette change without uniquely identifying every style record. The private slider contains the two original final frames. Captures, raw data and logs stay out of Git.

These initial headless runs used the unmodified E543 system and G45 release `STD4.NAM.HMC.260811.e7025f2`. The only input changes on the virtual card were the 216 RGB bytes across four skins. In the default view the guest fetched every edited SIMPLEWHITE position and no bytes of the other three themes. Switching themes required the [interactive panel](#open-the-live-panel).

### What G45 read with the initial Mesa driver

The original app selected configuration 12 and created an ES2 context. With the first version of the driver, Android reported the first stage of native initialization complete, the app resumed and the virtual driver posted to an Android window. Neither navigation process reproduced the EGL crash. That early graphics layer reported unimplemented ES calls. A separate DIPO service hit a CarPlay volume exception. The timed capture could precede the first swap. [V]

| Theme | Stock bytes fetched | Edited bytes fetched | Changed bytes fetched on the edited card |
|---|---:|---:|---:|
| SIMPLEWHITE | 105,654 | 105,654 | 54 of 54 |
| SIMPLENIGHT | 0 | 0 | 0 of 54 |
| SIMPLEBROWN | 0 | 0 | 0 of 54 |
| SMARTBROWN | 0 | 0 | 0 of 54 |

The first request covered the initial 65,536 bytes. The second covered the remainder, including the edits between file offsets 71,910 and 72,524. The report clips reads to each file and counts each byte once. The measurement establishes disk access during normal startup. It cannot distinguish read-ahead from a later parser lookup or establish which colors reached the screen. [V]

## Initial runs before the power service

1. The stock card passed a complete read-back of its manifest and 680 payloads by path, length and CRC32. The private studio experiment was rebuilt from its recipe and compared with the staged files. The temporary QCOW2 child differed by exactly 216 bytes across the disk, all in the expected road colours, 54 per file. The manifest remained stock. [V]
2. The guest mounted the volume at `/mnt/extsd`. A shell probe read `STD4.NAM.HMC.260811.e7025f2`. Separately, the app logged its own comparison with `BIN/G45/Navi_Version_New.txt`. Android reported the navigation activity resuming and the navigation service starting. [V]
3. In the paired Home-first runs, Dalvik reported adding all five libraries from the app's private BIN directory on **both** stock and edited media, including `libredEngine3D` and `libvitnavijni_45`. Other runs stopped at different points during startup. A library registration does not establish successful native initialization. No guest library was exported. [V]
4. The system process raised a null pointer exception in `MicomService` while handling activity resume. The call path included `responseCurrentDisplayRequest` and `ModeManagerState.convertToMicomAVMode`. The same failure occurred with no card, an empty FAT volume, stock media, edited media and an initial Home intent. Some runs also reported a native crash in the navigation process. Timing varied. There is insufficient evidence to assign that second crash to one cause. [V]
5. The board never reported a completed Android boot to the probe. The display mode lookup uses a table initialized during the vehicle service's readiness sequence. This and the absence of the physical controllers make board initialization the next question to investigate. No validation result or readiness state was forced. [T][M]

### How the read measurement works

Each run starts with fresh RAM. The [image reader](../scripts/gen4lab/vm/media.py) walks FAT32 and confirms that the original files occupy the expected contiguous ranges. The [runner](../scripts/gen4_vm.py) compares these ranges with the guest's virtio read requests. It uses the version file's sector as a positive control and requires a unique matching virtual device. The four skins are beyond the end of the other disk. Host-side file checks are outside the trace.

| Example trace | Virtual card reads | Version sector reads | Requests overlapping the four skins |
|---|---:|---:|---:|
| Stock, direct launch | 301 | 1 | 0 |
| Edited, direct launch | 295 | 1 | 0 |
| Stock, Home first | 302 | 1 | 0 |
| Edited, Home first | 302 | 1 | 0 |
| Stock, controller and stock graphics | 433 | 1 | 0 |
| Edited, controller and stock graphics | 433 | 1 | 0 |
| Stock, controller and Mesa | 3,219 | 1 | 2 |
| Edited, controller and Mesa | 3,219 | 1 | 2 |

In the original Home-first pair the ordered requests matched, down to each starting sector and length. Each run covered the same 21,483 distinct sectors. The highest sector was 83,456, while the first skin started at sector 27,507,520. Those positions describe this particular image layout. The runner resolves them again for each build. Compare `requestOrderSha256` across reports to check the sequence independently of device addresses.

Totals vary with scheduling and read-ahead. A missing or ambiguous trace yields `null`. A zero in these traces means the guest never fetched the skin bytes during the observed interval. The same sector number can appear on both disks. In that case, only a device that also read past the verified end of the smaller system image can be the virtual card. The runner still requires the version-sector control on that device. Conflicting evidence, out-of-bounds reads and malformed events remain inconclusive.

## Open the live panel

The examples below use factory Home. For the optional launcher, [build Birch](birch-home.md#try-it) and add `--birch` to either Home command. The default `driver` profile remembers choices on this PC. Add `--birch-profile NAME` to try a different profile or `--birch-demo` to [simulate audio interruptions](birch-home.md#try-an-interruption) and preview cabin readings. Use `--birch --measure-controls` on a separate parked boot to [check the opening choice, 60 taps and 30 shortcuts](birch-home.md#touch-and-key-results) with a temporary profile. Add `--birch-baseline` on one of two runs to [compare startup schedules](birch-home.md#repeat-the-comparison). Tap **Map** for the preview. Unattended Birch drives start in that view. The [timing test](birch-home.md#measure-a-round-trip) uses separate reference frames for the Birch Menu and the factory grid.

First complete the [Ubuntu lab and virtual card setup](#repeat-locally) below. On Windows, use Python 3.10 or later with Tkinter and the `Ubuntu-22.04` WSL distribution. Keep the repository, download and recipe on local drives mounted under `/mnt`. The viewer starts the runner in WSL with Mesa enabled. It also works with a graphical Python environment in the Ubuntu lab.

Start one session at a time from the repository root. Replace the input paths. For an edited run use a verified four-theme studio experiment. An optional `--reference` takes the same independent version file as the headless probe.

```powershell
python -I scripts/gen4_live.py "UPDATE" --stock
python -I scripts/gen4_live.py "UPDATE" --recipe private/gen4/experiments/EXPERIMENT/recipe.json
```

1. Allow about 90 seconds on the test PC for verification, boot and the Home map tile. Wait for “Starting navigation” to clear. Home stays open until you select a tile. Use `--start map` to request the full map automatically. Slower hosts may need longer.
2. Click to tap or drag with the left button to swipe. The four buttons above the display request **Home**, **Map**, **All Menus** or **Setup** through Android. You can also use the Home icon on the map and then tap a tile. If Android restarted navigation during boot, allow time for its service to recover before pressing **Map**.
3. **Save frame** writes the displayed pixels as a PNG and a one-frame `.rgb565` file. On Windows, **Open folder** shows this session under `private/gen4/arm-lab/runs/live-…/`. Use `--frames 1 1` with the comparison command below for two manual captures.
4. **Stop VM** or close the window to finish. The default limit is one hour after verification. Use `--seconds` for 90 to 7,200 seconds. Settings live only in this boot. The temporary data and overlay disappear on exit. Screenshots, touch coordinates, traces and logs stay private.

The viewer and WSL exchange a single current frame and fixed-size events in a new private directory. The guest never mounts that directory. A virtual serial port accepts bounded touch events, four fixed [launcher buttons](../scripts/gen4lab/vm/labbuttons.sh), twelve [panel presses and six wheel presses](../scripts/gen4lab/vm/touch.c). The guest registers `sec_touchscreen`, `FrontPanel` and `SteerButton` with E543’s InputReader. There is no network listener, remote shell, desktop capture or host input device. [V]

[Birch controls](birch-home.md#keys-and-motion) take a shorter route while Home owns focus. A guest-local datagram carries one allowlisted button from a shell-owned socket to the activity's Android Looper. Focus loss closes that endpoint. The other apps still receive their original shortcuts or virtual key events. Factory Home has no Birch endpoint. Power and normal volume commands stay on the native path. Volume buttons can overlap a touchscreen drag. [V]

Each live run writes `display.tsv` in the session directory. Column one is monotonic host seconds since launching QEMU, after verification and build. Column two changes between 1 for visible pixels and 0 for an all-black frame. This measures publication of sampled frames. Very short gaps can go unseen. The [early clock and opening selection](birch-home.md#first-touch) run in the guest. The desktop viewer shows the board's scanout throughout. [V]

Birch also records [cold start milestones](birch-home.md#cold-start) in `report.json` under `observed.birchStartup`. Compare `hostMs` with `display.tsv` after converting milliseconds to seconds. These timestamps come from serial output arriving at the host. The separate `guestMs` field uses Android uptime. Add `--birch-baseline` to a Birch session to run the same APK and artwork with the previous service schedule. Factory Home has neither of the extra startup tasks.

In a stock run the native navigation touch handler received both the press and the release from the desktop viewer. Tapping **Menu → Map Display** exposed Heading Up, North Up, 3D Map and 3D Buildings. The magnifying glass opened the factory keyboard. On Home, **All Menus** opens the scrollable factory grid, **Places** opens search, and **My Menu** opens the shortcuts. Tap the preview to return to the full map. The separate toolbar buttons still work. [V]

The launcher keeps output and build diagnostics in separate `live-…` logs. A Windows card error may also produce a `.readback.log`. After shutdown the session’s `report.json` records verification time, run name, service observations and per-skin coverage. Home requires a bound launcher, initialized navigation, a pixel request and preview delivery. A full-screen frame is only required in Map mode.

Check `alarmOpened`, `alarmSet`, `alarmFired` and `minuteTicks` for scheduling. Allow time for a full minute. Check `phonePublished`, `bluetoothPhoneIdle` and `phoneIdle` for service readiness. The warning flags are `alarmDriverFallback`, `phoneStateException` and `audioVolumeException`. The last two audio fields `volumeExceptions` and `levelsAfterLastException` identify failed calls and later replies. The runner preserves earlier failures even when the screen opens. [V]

### Radio and Media on Home

1. Wait for the Home map. Tap **Radio/Media Off** to turn on FM 98.7. Tap the frequency to open the full factory radio. Allow a few seconds for the dial to load before selecting a preset. **Home** returns to the two tiles.
2. Use **Tune −/+** for individual steps or **Seek −/+** for the next simulated signal, even on Home. On the radio screen, drag the dial, select **AM** or **FM**, or tap a preset. Hold a preset for about two seconds to store the station for this boot. **Scan** visits each signal for five seconds. Tap it again to keep the current station.
3. Press **Media** below the display, then **Home**. The factory AUX tile reads “External Device Connected.” Tap it to reopen AUX. **Radio** returns to the tuner. **AV** toggles power. Tapping the off tile again restores the last source.

The [virtual tuner](../scripts/gen4lab/vm/radio.h) answers controller requests inside the live board. E543's original launcher, radio and AUX apps draw everything on the LCD. The two bands have separate station lists and twelve presets each. The simulated AUX jack always has a cable connected. The lab provides no audio, RF reception, HD, satellite, USB music or Bluetooth playback. A new guest resets both bands and starts with AV off.

Before these replies, a tap enabled AV but left the tile on “Off” with repeated unanswered status requests. On stock, a complete scan visited ten simulated FM signals, wrapped from 107.9 to 87.7 and returned to preset three at 98.1. Tune stepped AM from 1400 to 1410 kHz. With AV off, the settled Home frame matched the earlier stock baseline at every pixel from row 75 down, both before and after using the radio. [V]

During the edited drive, Home showed FM 100.1 through the turn, FM 104.1 with the lights on, then AUX through the return to daylight. AM preset four displayed 1400 kHz. After parking we stored FM 103.9 in preset six, selected another station, recalled six and confirmed 103.9 on Home. `report.json` under `observed.radio` separates controller replies from launcher updates while AV is on. Inspect the private frames to verify the visible result. [V]

### Changing map colors

Use **Setup** above the panel. Tap **Navigation → Map → Map Color** in the guest. Map is the first tab. Select **Milk**, **Caffé Latte** or **Mocha**. Tap the upper-right back arrow twice, waiting for each screen to change. Once the Setup grid returns, use the viewer's **Map** button. Let the road labels settle before saving. Changing the choice in the menu alone did not demonstrate a file read. [V]

The first interactive stock session reached all three daytime colors after a navigation restart. The trace showed two reads covering the entire 105,654-byte SIMPLEBROWN file on returning to the map for Caffé Latte. Mocha added two more covering SMARTBROWN. The guest's **Setup → Display → Illumination** screen offered Automatic, Daylight and Night. With only a cold-boot response, the display service reported an unknown mode. The Night tap reached Settings but the radio button stayed empty and there were no SIMPLENIGHT reads. [V]

To switch to Night, select **Setup → Display → Illumination → Night**. Drag the list up if needed. Wait for the blue selection indicator and press **Map**. The interactive build acknowledges the requested mode through the virtual display controller. In the edited run the factory Settings screen selected Night, the navigation listener saw mode 2 and the engine requested night rendering. The trace then included two reads covering SIMPLENIGHT. [V]

## Drive on factory Home

Use the [live panel setup](#open-the-live-panel) and add `--drive`. The LCD remains the original 800 × 480 framebuffer. A strip below it shows the **simulated inputs** in Drive or Park, mph and degrees. Wait for the preview, then press **Start drive** once. Use the **Lights** button to change the illumination input. Keep **Setup → Display → Illumination** on **Automatic** for the day/night response. The normal viewer has no GPS or moving vehicle inputs.

```powershell
python -I scripts/gen4_live.py "UPDATE" --stock --drive
python -I scripts/gen4_live.py "UPDATE" --recipe private/gen4/experiments/EXPERIMENT/recipe.json --drive
```

The [route generator](../scripts/gen4lab/vm/drive.py) reads the two street centerlines from the verified local map near the factory starting point. It checks that the streets share a junction, rounds the right turn and integrates speed along the path. Over about 64 seconds it covers roughly 495 m. The vehicle shifts out of Park, accelerates east on Geddes Road, stops for four seconds in Drive, turns south on Leforge Road, reaches 29 mph, brakes and returns to Park. It stays there for the rest of that boot.

The VM and GPS now start from the same UTC epoch. Each fix and its position use the same one-second slot on a monotonic timer, including across midnight. The host wall clock is sampled only for comparison after startup. `telemetry.jsonl` records the simulated second and `wallMinusGps`. A stalled sender resumes on the current slot, counts the missed slots and flags the gap in an unattended run.

G45 opens its serial receiver directly. The first trial opened the port but sending NMEA produced no movement. The [simulator](../scripts/gen4lab/vm/vehicle.py) now sends UTC, satellite and fused position messages in the receiver's binary format once per second. Both position estimates follow the same path. A separate port tells the virtual controller about Park with the parking brake set, Drive at rest, Drive moving and the light switch. There is no independent wheel or inertial model, live traffic, route guidance test or reverse-camera simulation.

In a separate edited run we exercised the buttons in a hidden Tk window. The map tile changed from Geddes Road to Leforge Road, the compass changed from east to south and the posted speed limit changed from 50 to 45. The light switch changed the parked map to night colors and back. **Map** opened full-screen G45 at that position. **Home** returned to the same street. The moving preview used the 700 ft scale and the returned preview showed 300 ft. [V]

### Repeat and inspect a drive

```powershell
python -I scripts/gen4_live.py "UPDATE" --stock --drive --unattended --seconds 240
python -I scripts/gen4_live.py "UPDATE" --recipe private/gen4/experiments/EXPERIMENT/recipe.json --drive --unattended --seconds 240
python -I scripts/gen4_compare_panels.py STOCK_SESSION EDITED_SESSION private/gen4/experiments/EXPERIMENT/recipe.json --drive
```

Run these in order. Increase `--seconds` on a slower machine or use 3,600 for an hour including the parked period. The drive begins 12 seconds after the first preview. After arrival the lights turn on for 15 seconds and then switch off. The private session saves eight raw frames and PNGs. Supply the two printed session directories to the comparison command. In the offline viewer select a stage, then drag over the map. Independent boots can show different preview updates at the same point in the drive. Check alignment before interpreting any color counts.

`telemetry.jsonl` records what the host sent. `report.json` under `observed.stability.drive` separately records G45's displayed positions and speeds, gear and motion callbacks, and the day/night requests. The automated test looks for three display positions in order within 50 m of the start, junction and finish. It also checks the two periods of movement in Drive, return to Park, illumination sequence and eight captures. A successful send alone cannot pass this test. Keep all logs, coordinates, captures and comparisons private.

### Long drive with FM

The [circuit](../scripts/gen4lab/vm/tour.py) follows eight named roads in the same local G45 sample. The western approach and finish use the short drive's neighborhood. Between them, the car follows connected centerlines across tile boundaries, slows for left and right turns, waits at simulated stops and alternates the River and Holmes detour with a direct crossing on Clark. The speed profile and queues are lab choices. The route does not model live traffic or legal turn restrictions.

```powershell
python -I scripts/gen4_live.py "UPDATE" --stock --tour 4 --unattended --trace-binder
```

Choose one to four circuits. The default time budgets are 1,650, 2,700, 4,000 and 5,000 seconds respectively. An explicit `--seconds` overrides them. With `--unattended` the runner makes one fixed tap on the Radio/Media tile after the first preview, then starts the drive 20 seconds after that preview. It records the gesture in telemetry. External panel input still fails the check. FM uses the existing silent simulated tuner. Omit `--unattended` to use the viewer and control AV, departure and lights yourself.

The automatic tour checks the FM launcher update before Drive and compares the title and frequency area against the parked frame once per fix. It also checks motion callbacks, automatic night and day during the trip, and G45 display coordinates within 80 m of the ordered checkpoints. Open `tour.html` in the private session folder to inspect the original Home images, including one every 15 seconds. The route and speed trace show the simulated inputs. The LCD can lag those inputs. Keep the adjacent PNG files with the review.

### Four circuits on stock E543

In a 5,000-second run on the four-CPU VM, the factory system server started its JIT once. Android and G45 each started once. The log recorded 2,332 Home previews and 83 minute broadcasts. There were no recorded system server faults, Java failures or matching telematics exceptions. [V]

| Observation | Result |
|---|---|
| Drive | 4,772 seconds in Drive over a planned 55,967 m. Android reported 34 starts and stops, night and day, then Park. |
| G45 | 40 of 40 display checkpoints in order, peak displayed speed 57.6 km/h. |
| Radio | One tap and four FM1 updates before departure. FM 98.7 stayed visible. All 4,932 comparisons of the title and frequency matched. |
| GPS | All 4,951 intervals between 4,952 fixes were one second. No missed slots. The host wall clock ended 123 seconds behind simulated GPS. |
| Binder | 58,052 requests to the system server. No reported drops, unparsed events or evictions. |

Three frequent transaction codes from the telematics main thread went to the same node. Each had 4,607 sends, 4,607 receipts and 4,607 replies from the receiving thread. Replaying the serial log and trace reproduced the stability report. This gives a baseline for a future fault. The crash correlation has only been exercised with synthetic signals. A clean drive cannot establish why the earlier guests restarted or predict reliability on E483. [V]

## Repeat locally

Use an ordinary user on Ubuntu 22.04 amd64, including WSL2. Work from the repository root. The lab needs Python 3.10, Bash, coreutils, curl, apt, tar, debugfs, mkfs.fat, unprivileged user namespaces and the shared libraries for QEMU. Allow at least 34 GB of free storage for the private card and additional room for the tools and temporary guest. A read-back on a Windows-mounted directory can take several minutes before the guest starts.

The following **explicit download step** gets Ubuntu packages and the public emulator kernel. It uses the current apt indexes, extracts locally and requires no system installation. Run it only after approving the tool downloads. All later commands work offline.

```bash
bash scripts/gen4lab/vm/setup.sh
```

Use the original Navigation Updater download and an optional separately saved `.ver`. Replace the paths below. Omit the `--reference` pair if no independent copy exists. **Use `--mesa` for a map.** Omitting it repeats the original Android graphics control that crashed in EGL. Skip `--build-card` if the stock image already exists.

```bash
update="/path/to/complete/download"
ref="/path/to/saved/2014_16_Genesis_8_in_touch_USA.ver"
lab=(python3 -I -u scripts/gen4_vm.py "$update" --reference "$ref")
"${lab[@]}" --build-card
"${lab[@]}" --stock --mesa --seconds 360
```

The build accepts no device or destination argument. It creates `private/gen4/arm-lab/media/stock.img` once and refuses to overwrite it. Each boot with a card repeats the FAT32 comparison. `--verify-card` runs only the comparison and works in Windows Python as well.

Use an existing [four-theme studio experiment](studio.md#compare-real-roads) for the second run.

```bash
"${lab[@]}" --recipe private/gen4/experiments/EXPERIMENT/recipe.json --mesa --seconds 360
```

Omit both `--stock` and `--recipe` for a no-card control. Add `--home-first` to try Home before launching navigation. The headless probe uses fixed waits and stops on a wall-clock budget, 200 seconds by default. Use `--seconds 300` on a slow host. The time budget is separate from host file verification. Linker warnings about legacy symbol tables can appear when building the display module.

The runner saves a new serial log, read trace, framebuffer file and JSON summary under `private/gen4/arm-lab/runs/`. Each complete 800 × 480 RGB565 frame produces a PNG. The second and third captures are named `.late.png` and `.final.png`. Keep these private. A captured frame may show a dialog, launcher or blank panel. The guest and its temporary overlay are discarded. Exit 3 signals an exception or incomplete probe, including a separate audio exception even when a map appeared. Exit 0 on a boot means the startup probe finished without a detected crash. Serial messages can interleave or be absent. No exit status certifies skin compatibility.

For the graphics experiment, run one VM at a time and allow a longer time budget. Inspect the separate `.mesa` diagnostics, file coverage and panel captures. Missing graphics calls and failed initialization are reported separately from file access.

Run the standalone software renderer test with `python3 -I tests/mesa_smoke.py`. It draws a green indexed triangle, reads the entire image back and checks the coverage and GL error state. It requires the Ubuntu lab but no firmware.

The [Home controls](../tests/home_smoke.c), [controller](../tests/controller_smoke.c), [radio](../tests/radio_smoke.c) and [alarm](../tests/alarm_smoke.c) smoke tests use in-memory inputs without guest firmware or hardware. Run them on Linux.

```bash
for name in home controller radio alarm
do
    cc -std=c11 -ffreestanding -Wall -Wextra -Werror -O2 "tests/${name}_smoke.c" -o "/tmp/gen4-$name-smoke" || exit 1
    "/tmp/gen4-$name-smoke" || exit 1
done
```

To check the [same roads and palette](compatibility.md#a-visible-test-for-an-actual-g45-capture), first verify that the PNGs show the same scale and street geometry. Run the [pixel comparison](../scripts/gen4_compare_panels.py) on the corresponding raw frames. Its default rectangle excludes the clock and menu bars. The tool reduces recipe colors to RGB565, counts exact transitions at the same coordinates and merges duplicate color pairs.

```bash
python3 -I scripts/gen4_compare_panels.py STOCK.rgb565 EDITED.rgb565 \
  private/gen4/experiments/EXPERIMENT/recipe.json --frames 3 3 --check-themes --viewer
```

Set `--theme` to the expected palette. The default is `SIMPLEWHITE`. With `--check-themes` the tool scores the exact same region against the other three lists of color changes too. Check for unintended matches. A positive match is most informative when the other palettes score zero and the road geometry is aligned.

The optional viewer is a self-contained local HTML file under `private/gen4/arm-lab/runs/`. It embeds two screenshots and the counts. Use the slider, arrow keys or view buttons to compare the pixels. Keep the viewer out of public commits along with the original captures.

For a single viewer with four tabs, collect one saved frame per theme in each of two private folders. Name the files `SIMPLEWHITE.rgb565`, `SIMPLEBROWN.rgb565`, `SMARTBROWN.rgb565` and `SIMPLENIGHT.rgb565` according to the actual selection. The gallery takes the first frame of each file and includes all four control scores in the terminal report.

```text
python -I scripts/gen4_compare_panels.py STOCK_FOLDER EDITED_FOLDER private/gen4/experiments/EXPERIMENT/recipe.json --gallery
```
