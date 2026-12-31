# Running E543 Android and its G45 loader on the PC

**2026-12-30 · The original navigation app reached G45 and the guest fetched the complete SIMPLEWHITE file in both runs.** That includes all 54 edited bytes on the modified card. MicomService initialized, navigation reported successful native initialization and the display driver posted a frame. The other three skins had no measured reads. There is still no visual proof that G45 drew the custom roads. [V]

The car remains on E483. The [update assessment](compatibility.md) is a separate question. The [older renderer experiment](renderer-emulation.md) tested what happens when a specific reader is handed a skin. This experiment lets the real app select its own inputs.

## What ran

The Windows PC ran Ubuntu 22.04 under WSL2. The first attempt with ARM user-mode emulation ran Dalvik 1.4.0 but lacked Binder and ashmem. The working test uses a complete ARM VM.

| Layer | What the test provides |
|---|---|
| Virtual board | [QEMU virt](https://www.qemu.org/docs/master/system/arm/virt.html), two emulated Cortex-A15 CPUs, 1 GiB of RAM, [Google's ARM 3.18 emulator kernel](https://android.googlesource.com/platform/prebuilts/qemu-kernel.git/+/refs/heads/android10-qpr1-c-release/arm/). The physical i.MX53 uses one Cortex-A8 and a different kernel. |
| Android | The stock E543 root archive, original init, Zygote, Android 2.3.4 framework, package manager and read-only system image. A second in-memory archive describes the virtual board, temporary data and cache, serial log and launcher. |
| Navigation | The installed `HKMC_Navi.apk`, matching optimized code and vendor libraries. Android starts the process for a pre-boot receiver. A normal MAIN/LAUNCHER intent then opens `com.mnsoft.navi/.NaviApp`. The original navigation service and loader handle the card. |
| Display | A headless 800 × 480 RGB565 framebuffer. The [board module](../scripts/gen4lab/vm/gralloc.c) exposes two software buffers through E543's generic allocator. SurfaceFlinger reports Android PixelFlinger. The board lacks the Freescale GPU, the physical display link and vehicle controllers. |
| Storage | One read-only virtual system disk. The optional second disk is a 32,000,000,000-byte file with an MBR partition and FAT32. The board maps Android's external volume to that virtio device and requests a mount from stock `vold` during cold boot. No SD identity is supplied. |
| Isolation | Bubblewrap separates the host filesystem and network. QEMU has no NIC, host drive, interactive console or monitor. The guest gets read-only disk files, and disposable RAM for writable state. The runner never edits the stock application, its checks, the original download or a physical card. |

## Bringing up the vehicle services

The virtual board now starts E543's `dipod`. With the observer running, Android reached a wait for the board's suspend service. The guest [power script](../scripts/gen4lab/vm/labpower.sh) uses the stock resume utility for the two transitions on a cold boot. It has no hibernation disk. The framework then reported ModeManager ready, the Micom packet thread started and `sys.boot_completed` reached 1. The probe reads this property without setting it. [V]

The first stock test after that change passed the display mode lookup. The Micom socket was still disconnected and the System UI CAN client threw an exception. Navigation suffered a native crash. The trace contained 433 virtual card reads and zero overlaps with the four skins. [V]

The next board revision provided three missing pieces.

- The Android kernel has no SocketCAN. Stock `cand` restarted repeatedly. An in-guest [local socket](../scripts/gen4lab/vm/can_sink.c) accepts Android clients and discards their writes. No bus, vehicle state, sensor readings or actuator commands are provided.
- Stock `micomd` opens its own tty emulator inside Android under QEMU. A disconnected virtual serial port alone produced boot-mode timeouts. The [virtual controller](../scripts/gen4lab/vm/coldboot.c) responds only to the cold-start query on guest loopback. It has no configurable address or access to physical devices. The application and framework are unchanged.
- Mounting the card 54 guest seconds into boot caused the SD monitor to request a power reset. The board now asks `vold` to mount at eight seconds. No power reset appeared in the next stock run.

With the controller attached, the stock daemon accepted the connection and the Android system service logged the incoming boot mode after a retry. **MicomService itself reported initialization.** The runner records the outgoing request, reply, receipt and initialization separately. A boot-mode timeout can precede a successful retry. Neither the CAN client exception nor the display-mode failure appeared. The navigation process still crashed in `eglChooseConfig`. [V]

The controller-enabled pair each made 433 virtual card reads, loading 21,625 distinct sectors with no overlap on the four skins. The order differed. Both added all five libraries and failed in EGL. The edited run captured the Hyundai launcher preparing navigation. The stock snapshot was black. A single timed screenshot can land at a different stage of startup. [V]

## Testing a separate graphics device

The navigation activity asks for EGL configuration 12, an OpenGL ES 2 context and an 800 × 480 pbuffer. The system compositor runs on PixelFlinger ES 1.0. With only that driver available, both navigation crashes above included `eglChooseConfig` in the native backtrace. [T][V]

The optional `--mesa` experiment adds a second [EGL driver](../scripts/gen4lab/vm/egl.c) in the board archive. It leaves the generic Android renderer available for the rest of the system. The new driver sends fixed graphics operations over a private virtual serial port to [Mesa](https://docs.mesa3d.org/egl.html) in a second networkless Bubblewrap process. The [worker](../scripts/gen4lab/vm/mesa.py) gets neither guest disks nor a physical GPU. It uses llvmpipe on the CPU. The window path uses Android's [native window API](https://developer.android.com/ndk/reference/group/a-native-window) to post pixels to the guest compositor.

This is a partial graphics implementation for a single 800 × 480 context. The runner distinguishes the Mesa context, window creation, first swap and engine initialization. A spinner or a successful swap alone cannot establish a map draw. The optional worker requires Ubuntu 22.04's system Python 3.10, libEGL, the GLVND vendor definitions and Mesa's software driver. The setup script does not install these.

### A map from the real navigation process

After adding the [ES2 drawing calls](../scripts/gen4lab/vm/gles.inc) for shaders, textures, uniforms and geometry, the stock app displayed an 800 × 480 road map at 300 ft. Road labels, streets, a position marker and the navigation controls were visible. Mesa counted 35 draw submissions before the first swap. The first screenshot showed the loading spinner. At 30 and 70 seconds after that capture, all 241,200 pixels of the central map area matched across the two stock frames. No navigation crash or missing GL call was logged in this run. There was a separate CarPlay volume exception. [V]

The first repeat with edited media experienced a navigation process restart during Android startup. The runner records that separately from native crash reports. A complete comparison requires matching views.

### What G45 read with Mesa

The original app selected configuration 12 and created an ES2 context. In both runs Android reported the first stage of native initialization complete, the app resumed and the virtual driver posted to an Android window. Neither navigation process reproduced the EGL crash. The graphics layer reported unimplemented ES calls. A separate DIPO service hit a CarPlay volume exception. The timed capture could precede the first swap. [V]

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

Totals vary with scheduling and read-ahead. A missing or ambiguous trace yields `null`. A zero in these traces means the guest never fetched the skin bytes during the observed interval.

## Repeat locally

Use an ordinary user on Ubuntu 22.04 amd64, including WSL2. Work from the repository root. The lab needs Python 3.10, Bash, coreutils, curl, apt, tar, debugfs, mkfs.fat, unprivileged user namespaces and the shared libraries for QEMU. Allow at least 34 GB of free storage for the private card and additional room for the tools and temporary guest. A read-back on a Windows-mounted directory can take several minutes before the guest starts.

The following **explicit download step** gets Ubuntu packages and the public emulator kernel. It uses the current apt indexes, extracts locally and requires no system installation. Run it only after approving the tool downloads. All later commands work offline.

```bash
bash scripts/gen4lab/vm/setup.sh
```

Use the original Navigation Updater download and an optional separately saved `.ver`. Replace the paths below. Omit the `--reference` pair if no independent copy exists.

```bash
update="/path/to/complete/download"
ref="/path/to/saved/2014_16_Genesis_8_in_touch_USA.ver"
lab=(python3 -I -u scripts/gen4_vm.py "$update" --reference "$ref")
"${lab[@]}" --build-card
"${lab[@]}" --stock
```

The build accepts no device or destination argument. It creates `private/gen4/arm-lab/media/stock.img` once and refuses to overwrite it. Each boot with a card repeats the FAT32 comparison. `--verify-card` runs only the comparison and works in Windows Python as well.

Use an existing [four-theme studio experiment](studio.md#compare-real-roads) for the second run.

```bash
"${lab[@]}" --recipe private/gen4/experiments/EXPERIMENT/recipe.json
```

Omit both `--stock` and `--recipe` for a no-card control. Add `--home-first` to try Home before launching navigation. The VM uses fixed waits and stops on a wall-clock budget, 200 seconds by default. Use `--seconds 300` on a slow host. The time budget is separate from host file verification. Linker warnings about legacy symbol tables can appear when building the display module.

The runner saves a new serial log, read trace, framebuffer file and JSON summary under `private/gen4/arm-lab/runs/`. Each complete 800 × 480 RGB565 frame produces a PNG. The second and third captures are named `.late.png` and `.final.png`. Keep these private. A captured frame may show a dialog, launcher or blank panel. The guest and its temporary overlay are discarded. Exit 3 signals an exception or incomplete probe, including a separate audio exception even when a map appeared. Exit 0 on a boot means the startup probe finished without a detected crash. Serial messages can interleave or be absent. No exit status certifies skin compatibility.

For the graphics experiment, use a longer time budget and inspect the separate `.mesa` diagnostics, coverage and panel capture. Missing graphics calls and failed initialization are reported separately from file access.

```bash
"${lab[@]}" --stock --mesa --seconds 300
"${lab[@]}" --recipe private/gen4/experiments/EXPERIMENT/recipe.json --mesa --seconds 300
```

Run the standalone software renderer test with `python3 -I tests/mesa_smoke.py`. It draws a green indexed triangle, reads the entire image back and checks the coverage and GL error state. It requires the Ubuntu lab but no firmware.

To check the [same roads and palette](compatibility.md#a-visible-test-for-an-actual-g45-capture), first verify that the PNGs show the same scale and street geometry. Run the [pixel comparison](../scripts/gen4_compare_panels.py) on the corresponding raw frames. Its default rectangle excludes the clock and menu bars. The tool reduces recipe colors to RGB565, counts exact transitions at the same coordinates and merges duplicate color pairs.

```bash
python3 -I scripts/gen4_compare_panels.py STOCK.rgb565 EDITED.rgb565 \
  private/gen4/experiments/EXPERIMENT/recipe.json --frames 3 3
```
