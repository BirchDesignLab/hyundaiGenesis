# Running E543 Android and its G45 loader on the PC

**2026-12-31 · The factory Home tiles and G45 preview now work on the PC.** The original E543 Android app has also displayed all four edited road palettes using the factory menus. [Open the live panel](#open-the-live-panel), [check the latest timing tests](#desktop-performance) or [repeat the comparison](#repeat-locally). [V]

The car remains on E483. The [update assessment](compatibility.md) is a separate question. The [older renderer experiment](renderer-emulation.md) tested what happens when a specific reader is handed a skin. This experiment lets the real app select its own inputs.

## Desktop performance

On December 31 the Windows viewer booted stock and edited E543 guests from clean RAM disks. In both runs Android received the boot mode on the first request, initialized MicomService and loaded all five G45 libraries. Neither serial log showed an Android broadcast, service, launch, idle or pause timeout, a navigation process exit, a system server crash or an unimplemented GL call. Logs can interleave or lose records. These are individual cold starts on the test PC. [V]

| Check | Earlier measurement | Latest measurement |
|---|---|---|
| Full card verification | 120.1 and 122.4 seconds | 49.5 seconds stock, 50.5 seconds edited |
| G45 Menu open and close | 0.80–0.97 seconds | 0.19–0.24 seconds stock, 0.19–0.27 seconds edited |
| Home | Taps ignored, empty map, media stuck on “Preparing…” | Preview opens the map. All Menus, Places and My Menu respond to taps. Media shows “Radio/Media Off”. |
| CarPlay volume initialization | Exception in the audio service proxy | Android logged four levels. No matching exception in either run. |

The edited viewer took 118.6 seconds from session creation to the full map controls, including verification and board assembly. The first nonblank frame appeared at 88.3 seconds. The menu test timed four successive taps at (42, 442) per run from writing the input event to a substantial change in the private framebuffer. The earlier two-CPU comparison already used buffered logging. Times exclude the final Tk repaint. A 1.27-second map drag produced 17 distinct observed framebuffer timestamps. The map panned, zoomed and recentered. This measures responsiveness on a stationary map. Sustained frame rate during guidance remains unknown. The Home clock stayed at its startup minute even as the navigation clock advanced. [V]

The new stock and edited default views had the same camera at 300 ft. Of 241,200 map pixels, 7,547 changed and **6,863** matched the Milk recipe exactly. The other three recipes scored zero. The edited crop matched a same-camera pre-batching run byte for byte. The earlier four-palette series below used a different vertical framing, so the counts differ. [V]

Android also logged an alarm driver fallback and a separate nonfatal null pointer exception in `VLSService.phoneStateCheck_Start`. Both messages predate the changes. The runner reports them separately from the CarPlay volume exception. The cause of the stale launcher clock is unconfirmed. [V]

### What changed

- The guest separates the daemon's short greeting from its first poll. It models a desktop power supply and a remembered AV-off state. The launcher previously reported power off when a tile was tapped. Android now handles the actual taps. The four phone, speech, guidance and ring volume queries get a fixed virtual level of 10. No actual phone, audio routing or playback was tested.
- The [live startup script](../scripts/gen4lab/vm/labcheck.sh) waits for Android to report boot completion, allows 12 seconds for startup receivers and requests G45 once. The live probe reports `bootWaitExpired` if the boot checks run out. It leaves manual controls available. The timed headless probe keeps its separate schedule.
- The [Mesa bridge](../scripts/gen4lab/vm/mesa.py) groups up to 256 KiB of ordered drawing calls. Queries and synchronization still wait. The host packs Android window pixels in display order and skips retransmitting identical images. Every swap still posts through Android. The launcher requests a separate 396 × 395 GL image for its preview. The driver now supplies that image in GL row order.
- The [card reader](../scripts/gen4lab/vm/media.py) overlaps positional reads of FAT runs while checking lengths and CRCs in order. The viewer shows byte progress and only reports completion after the full inventory and manifest match. Buffered pipes keep the virtual serial port and block trace off the Windows filesystem during individual writes.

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

The two original palette runs on December 30 logged a separate DIPO CarPlay volume exception. Earlier live boots also saw Android broadcast timeouts, navigation restarts and two system server crashes. See the [December 31 retest](#desktop-performance) for the controller changes. Automatic lighting, vehicle integration, audio and physical installation remain untested. [V]

## What ran

The Windows PC ran Ubuntu 22.04 under WSL2. The first attempt with ARM user-mode emulation ran Dalvik 1.4.0 but lacked Binder and ashmem. The working test uses a complete ARM VM.

| Layer | What the test provides |
|---|---|
| Virtual board | [QEMU virt](https://www.qemu.org/docs/master/system/arm/virt.html), four emulated Cortex-A15 CPUs, 1 GiB of RAM, [Google's ARM 3.18 emulator kernel](https://android.googlesource.com/platform/prebuilts/qemu-kernel.git/+/refs/heads/android10-qpr1-c-release/arm/). The physical i.MX53 uses one Cortex-A8 and a different kernel. |
| Android | The stock E543 root archive, original init, Zygote, Android 2.3.4 framework, package manager and read-only system image. A second in-memory archive describes the virtual board, temporary data and cache, serial log and launcher. |
| Navigation | The installed `HKMC_Navi.apk`, matching optimized code and vendor libraries. Android starts the process for a pre-boot receiver. A normal MAIN/LAUNCHER intent then opens `com.mnsoft.navi/.NaviApp`. The original navigation service and loader handle the card. |
| Display | An 800 × 480 RGB565 framebuffer. The [board module](../scripts/gen4lab/vm/gralloc.c) exposes two software buffers through E543's generic allocator. SurfaceFlinger uses PixelFlinger. The optional Mesa driver provides the ES2 context for navigation. |
| Interactive panel | A [desktop viewer](../scripts/gen4_live.py) displays the guest framebuffer. The [virtual touchscreen](../scripts/gen4lab/vm/touch.c) reports one contact through the guest kernel's input subsystem. The ordinary headless probe has no touchscreen. |
| Storage | One read-only virtual system disk. The optional second disk is a 32,000,000,000-byte file with an MBR partition and FAT32. The board maps Android's external volume to that virtio device and requests a mount from stock `vold` during cold boot. No SD identity is supplied. |
| Isolation | Bubblewrap separates the host filesystem and network. QEMU has no NIC, host drive, interactive console or monitor. The guest gets read-only disk files, and disposable RAM for writable state. The runner never edits the stock application, its checks, the original download or a physical card. |

## Bringing up the vehicle services

The virtual board now starts E543's `dipod`. With the observer running, Android reached a wait for the board's suspend service. The guest [power script](../scripts/gen4lab/vm/labpower.sh) uses the stock resume utility for the two transitions on a cold boot. It has no hibernation disk. The framework then reported ModeManager ready, the Micom packet thread started and `sys.boot_completed` reached 1. The probe reads this property without setting it. [V]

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

First complete the [Ubuntu lab and virtual card setup](#repeat-locally) below. On Windows, use Python with Tkinter and the `Ubuntu-22.04` WSL distribution. Keep the repository, download and recipe on local drives mounted under `/mnt`. The viewer starts the runner in WSL with Mesa enabled. It also works with a graphical Python environment in the Ubuntu lab.

Start one session at a time from the repository root. Replace the input paths. For an edited run use a verified four-theme studio experiment. An optional `--reference` takes the same independent version file as the headless probe.

```powershell
python -I scripts/gen4_live.py "UPDATE" --stock
python -I scripts/gen4_live.py "UPDATE" --recipe private/gen4/experiments/EXPERIMENT/recipe.json
```

1. Allow about two minutes on the test PC for the full card read-back and Android boot. Slower hosts may need longer. Wait for the automatic transition from the Home preview to the full map before tapping.
2. Click to tap or drag with the left button to swipe. The four buttons above the display request **Home**, **Map**, **All Menus** or **Setup** through Android. You can also use the Home icon on the map and then tap a tile. If Android restarted navigation during boot, allow time for its service to recover before pressing **Map**.
3. **Save frame** writes the displayed pixels as a PNG and a one-frame `.rgb565` file. On Windows, **Open folder** shows this session under `private/gen4/arm-lab/runs/live-…/`. Use `--frames 1 1` with the comparison command below for two manual captures.
4. **Stop VM** or close the window to finish. The default limit is one hour after verification. Use `--seconds` for 90 to 7,200 seconds. Settings live only in this boot. The temporary data and overlay disappear on exit. Screenshots, touch coordinates, traces and logs stay private.

The viewer and WSL exchange a single current frame and fixed-size events in a new private directory. The guest never mounts that directory. A connected virtual serial port accepts frame requests, bounded press, move and release events and four fixed [launcher buttons](../scripts/gen4lab/vm/labbuttons.sh). There is no network listener, remote shell, desktop capture or host input device. The kernel creates a virtual `sec_touchscreen` in Android. E543's InputReader ignored a generic device name and reported the board profile as a touchscreen. [V]

In a stock run the native navigation touch handler received both the press and the release from the desktop viewer. Tapping **Menu → Map Display** exposed Heading Up, North Up, 3D Map and 3D Buildings. The magnifying glass opened the factory keyboard. On Home, **All Menus** opens the scrollable factory grid, **Places** opens search, and **My Menu** opens the shortcuts. Tap the preview to return to the full map. The separate toolbar buttons still work. [V]

The desktop launcher keeps its output and build diagnostics in separate `live-…` logs. After a normal shutdown the session folder includes `report.json` with verification time, the run name, service observations and per-skin disk coverage. Check `bootWaitExpired` if automatic launch failed, and `volumeLevelsReceived` and `audioVolumeException` for the CarPlay queries. A timeout or other warning can appear even when the map opens. [V]

### Changing map colors

Use **Setup** above the panel. Tap **Navigation → Map → Map Color** in the guest. Map is the first tab. Select **Milk**, **Caffé Latte** or **Mocha**. Tap the upper-right back arrow twice, waiting for each screen to change. Once the Setup grid returns, use the viewer's **Map** button. Let the road labels settle before saving. Changing the choice in the menu alone did not demonstrate a file read. [V]

The first interactive stock session reached all three daytime colors after a navigation restart. The trace showed two reads covering the entire 105,654-byte SIMPLEBROWN file on returning to the map for Caffé Latte. Mocha added two more covering SMARTBROWN. The guest's **Setup → Display → Illumination** screen offered Automatic, Daylight and Night. With only a cold-boot response, the display service reported an unknown mode. The Night tap reached Settings but the radio button stayed empty and there were no SIMPLENIGHT reads. [V]

To switch to Night, select **Setup → Display → Illumination → Night**. Drag the list up if needed. Wait for the blue selection indicator and press **Map**. The interactive build acknowledges the requested mode through the virtual display controller. It reports no sensor or vehicle state. In the edited run the factory Settings screen selected Night, the navigation listener saw mode 2 and the engine requested night rendering. The trace then included two reads covering SIMPLENIGHT. [V]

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
