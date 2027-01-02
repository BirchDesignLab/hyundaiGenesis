# Hyundai Genesis · Standard Gen4

This project brings the 2016 Genesis sedan’s 8-inch infotainment system to a PC. The [virtual head unit](docs/head-unit-vm.md) runs Hyundai’s E543 Android software and its G45 navigation app. Choose factory Home or [Birch Home](docs/birch-home.md), a custom launcher built for the original 800 × 480 display. The [offline studio](docs/studio.md) lets you inspect the maps and test changes to their appearance.

The owner plans to keep this 100,000-mile car for years. The goal is to keep the factory hardware, radio, climate display, navigation and rear camera working while meeting [one standard](docs/what-we-know.md#success-criteria) for the interface.

> **Ultralean, ultralightweight, ultrastylized, and as fast as we can get it.**

**2027-01-02** · [Draft PR #5](https://github.com/BirchDesignLab/hyundaiGenesis/pull/5) keeps the map visible as full-screen navigation opens and speeds up FM/AM changes. [Forest and Walnut](docs/birch-home.md#day-and-night) follow the factory lighting setting across Home. The car still runs **E483** with its original map card. Installation and rollback remain unverified.

## See both finishes

From the repository root, render [the original artwork](scripts/gen4lab/vm/home/Scenery.java) with a JDK alone. Open `private/Birch.png` to compare both dials, landscapes and docks by day and night. All four scenes come from Java drawing code. The VM uses the same art with live instruments.

```text
java scripts/gen4lab/vm/home/Scenery.java --preview private/Birch.png
```

## Try Birch Home

[Set up the virtual board](docs/head-unit-vm.md#repeat-locally) and [build Birch](docs/birch-home.md#try-it). Rebuild once if you have an older APK or artwork. Replace `UPDATE` with the local download folder.

```text
python -I scripts/gen4_live.py "UPDATE" --stock --birch --drive
```

| On the panel | What to try |
|---|---|
| [Startup](docs/birch-home.md#first-touch) | Tap a dock tile or turn the knob as the clock appears. The last choice opens when Android gives Home focus. The factory notice keeps its original controls and timeout. |
| [Personalize](docs/birch-home.md#day-and-night) | Pick Forest or Walnut. Switch **Lights** in the viewer, then tap the leaf to compare finishes in the same light. Tap the clock to switch faces. Hold the fourth dock button for 700 ms to choose Media or CarPlay. These choices and six radio favorites survive a restart on this PC. |
| [Touch, knob and wheel](docs/birch-home.md#keys-and-motion) | Choose **Menu**, turn to **Sound** and press **Enter** twice for Media. Press **Map**, then **Back** to return. In **Radio**, drag the dial and save a station. |
| [Media and Climate](docs/birch-home.md#try-an-interruption) | Media defaults to Bluetooth audio when idle. CarPlay setup calls for USB. Add `--birch-demo` for a separate profile with simulated cabin readings and a silent player. Tap **Preview** to try a call, disconnect or source change. |
| [Navigation](docs/birch-home.md#map-and-audio) | Choose **Map**, tap **FM**, wait for the preview and click **Start drive** in the viewer. Seek a station while the map follows the turn. Tap the frequency for Radio or the map for full-screen G45. Omit `--birch` on the next boot to try factory Home. |

## What we measured

Both finishes, their day and night landscapes, the selected early screens and clock use **1.87 MiB** of [packed artwork](docs/birch-home.md#smaller-artwork), down from 7.29 MiB. A normal G45 update can now redraw just the 396 × 395 preview, leaving the audio controls and dock alone.

In a [48-switch comparison](docs/birch-home.md#faster-band-changes) on one E543 boot, median time to a confirmed station fell from **205 to 152 ms** in Radio and **190 to 154 ms** beside the map. The dial responds while the receiver finishes tuning.

Two [parked control tests](docs/birch-home.md#control-timings) reached all 90 destinations each. On the next tap Birch centered the live preview in **43 and 50 ms**. G45 drew its full-screen controls at **695 and 680 ms**. The panel stayed lit throughout. [Two 495 m drives](docs/birch-home.md#drive-checks) also completed without a missed GPS fix.

The earlier [paired cold starts](docs/birch-home.md#cold-start) compared two service schedules on one PC with identical Forest art and stock maps. The parallel schedule prepares satellite radio files during Android preload and starts the Bluetooth manager alongside other boot receivers. Times begin at VM launch, after verification and build.

| E543 milestone | Previous schedule | Parallel schedule |
|---|---:|---:|
| First clock and selectable dock | 3.11 s | 3.18 s |
| First valid outgoing clock packet | 29.33 s | 25.71 s |
| Bluetooth connection check, radio off | 42.04 s | 32.86 s |
| **Home takes input** | **41.77 s** | **39.11 s** |
| First G45 preview received | 47.08 s | 45.00 s |

Both runs reached all **60 touch and 30 button destinations**. In the parallel run, median page changes took 39 ms after release and shortcuts took 37 ms from the button request. FM/AM confirmation went from 200 to 211 ms. [Repeat the comparison](docs/birch-home.md#repeat-the-comparison) with `--measure-controls` on both runs and `--birch-baseline` on just one.

The VM cannot measure a real phone connection, physical clock movement or the car’s reported 15–30 second warmup.

## Run the offline studio

Use Python 3.9 or newer and the complete U.S. 8-inch release listed below. Replace `UPDATE` with the local download folder.

```text
python -I scripts/gen4.py build "UPDATE" --roads
```

Open `private/gen4/index.html` in a browser. Drag the divider across the interchange, switch to **Simple Night**, or choose **Chicago River** at lower left. Try **Find road** and search for **E Wacker Dr** to see how two sections of one street use different colors. Choose **800 × 480** and **Measure road contrast** to check the view at the panel’s pixel count.

**Inspect** opens the feature guide. **Map modes** shows the original menu previews and likely skin files. The junction viewer displays original WebP files. **Media** checks skin resources and compares a chosen folder with the verified download. Supply the matching extracted system directory with `--system` for the display callback checks and Software tab. [Build, edit, verify and interpret the output](docs/studio.md).

---

## The unit

This car has the **8-inch Hyundai Mobis Standard Gen4** navigation unit with its original 2015 software.

| | |
|---|---|
| SoC | Freescale i.MX53, one Cortex-A8 |
| OS | Android 2.3.4 on Linux 2.6.35.3, U-Boot |
| Software in the car | `ST.DH.USA.E483` (Sept 2015) |
| Downloaded software and maps | `ST.DH.USA.E543.250408` and `NAM.19.47.47.461.001.3` (November 2026 catalog) |
| Screen | separate module, 800x480, maXTouch, fed over a single-pair serialized link |
| Storage | internal eMMC, nine partitions; maps on a 16 GB micro SD in the dash |
| Helpers | three micoms (main is a Renesas V850), two CAN controllers |
| Radio | CSR Wi-Fi/BT; a CDMA modem on a network that no longer exists |

```mermaid
flowchart TB
    CARD[("micro SD map card<br/>maps · skins · voice · fonts")]
    CAM["rear camera<br/>composite · TW9900"]
    USB["front USB"]
    subgraph HU["Head unit · Mobis Standard Gen4"]
        direction TB
        DBG["internal debug connector<br/>serial console + Ethernet"]
        SOC["i.MX53<br/>Android 2.3.4 · Linux 2.6.35"]
        EMMC[("eMMC<br/>system · recovery · snapshot")]
        MICOM["main micom · V850<br/>+ sub + monitor"]
        DBG -.-> SOC
        SOC --- EMMC
        SOC <-->|serial| MICOM
    end
    PIN["factory-mode pin<br/>location unknown"]
    CARD --> SOC
    CAM --> SOC
    USB <--> SOC
    SOC -->|"serialized link · 800x480"| SCREEN["8 inch screen<br/>maXTouch"]
    SCREEN -->|touch| SOC
    SOC -->|SPDIF| AMP["factory amp"]
    MICOM <--> CAN[("vehicle CAN")]
    PIN -.-> MICOM
```

Full detail, graded line by line: **[docs/the-unit.md](docs/the-unit.md)**.

## The doors

The E543 column combines package inspection with PC experiments. The E483 column records what we know about this car.

| Door | On E543 (offline) | On E483 (the car) |
|---|---|---|
| **Engineering mode** (hidden gesture) | Look-only. No shell, no APK install. Variant coding writes on tap. | Not yet opened on this car. Whether it asks for a code is unknown. |
| **Internal debug connector** | Root shell on the serial console from boot; adbd always on. | Unknown. Needs the unit out of the dash. |
| **"USB Copy" tab** | Two rows start a root helper that runs a script from a USB stick after a verifier. Untested. | Tab not yet confirmed on this build. |
| **Update package** | Fully openable, but installs only with two Hyundai-held keys. **Closed.** | Probably the older scheme (unsigned checksums + a public test key). Unconfirmed. |
| **Front USB as a device** | Possible, but only via a production-line command from the micom in factory mode (an input pin + serial line). | adbd probably off. |
| **Recovery** | Three routes in; can reinstall Hyundai's signed package from USB or the card. A floor under a bad flash, not a way back to E483. | Unread. |
| **Map card** | Hyundai supports full-size aftermarket 32 GB FAT32 cards. The stock download matches the catalog and all 680 payloads passed verification. | Factory navigation worked. A clone failed authentication on 2026-12-04. This left the E543 installer untested. |
| **Navigation display** | [Factory Home](docs/head-unit-vm.md#home-screen-comparison) responds to taps, advances the clock and shows 3,970 exact Milk color changes in its default preview. [Full-screen G45](docs/head-unit-vm.md#four-palette-test) rendered all four edited palettes. | The factory card has two day skins and one night skin. The car's selection logic is unverified. |
| **Custom Home** | [Birch](docs/birch-home.md) remembers the finish, clock, dock and favorites. [Map and audio](docs/birch-home.md#map-and-audio) share one screen. The preview stays visible [as G45 opens](docs/birch-home.md#opening-the-full-map). Both finishes follow E543 lighting. The [early dock](docs/birch-home.md#first-touch) accepts a page choice before Android Home. | The early screens precede the light listener. The owner reports a 15–30 second warmup. Clock motor timing and phone connection remain unmeasured. No installation. |
| **Radio/Media** | [Home and the factory apps](docs/head-unit-vm.md#radio-and-media-on-home) respond to AV power, FM/AM tuning, seek, scan, presets and a simulated AUX cable. The workbench is silent. | No radio or media changes on the car. |
| **Phone and projection** | Birch checks for a connected stereo source and handles [simulated interruptions](docs/birch-home.md#try-an-interruption). Both [startup tests](docs/birch-home.md#a-phone-that-connects-before-home) found Bluetooth off. The factory CarPlay settings require USB. | Phone reconnection, playback and CarPlay remain untested. |
| **Position and vehicle state** | [G45 on the PC](docs/head-unit-vm.md#long-drive-with-fm) reached 40 checkpoints in order. Android reported Drive, 34 starts and stops, night and day, then Park. GPS and motion share the VM timer. | Simulated inputs only. No measurements from this car. |
| **Android stability** | Restarts occurred with stock and edited cards. A [traced stock run](docs/head-unit-vm.md#traced-stock-failure) caught a Dalvik crash with `setLastGpsData` outstanding. The replacement server later stopped updating Home. | No endurance test on E483. |
| **Map geometry** | The desktop reader decodes level-7 roads, first display names and background polygons. The preview applies the E543 road class mapping. G45 visibility, scale, text placement and draw order are unconfirmed. | No rendering or performance measurement on this unit. |

The factory card image preserves the original navigation data. It cannot restore head-unit firmware. The full download also contains update software and a newer navigation package. We work on the download offline and keep the original card out of the updater.

## Scope and limits

Factory Home completed a [56 km simulated drive with FM](docs/head-unit-vm.md#long-drive-with-fm). Birch completed [short drives](docs/birch-home.md#keys-and-motion) on stock and edited maps. An [intermittent Android crash](docs/head-unit-vm.md#traced-stock-failure) remains unexplained. The workbench simulates GPS, vehicle signals and tuner responses. Real lighting inputs, speaker output, HVAC data, rear camera operation and route guidance remain unverified.

The owner has ruled out teardown and bench purchases. Installing anything on the car requires a separate decision. We have no verified path back to E483.

## How we got here

```mermaid
timeline
    title Project milestones
    2026-12-03 : Repo and hard rules
               : Unit identified from screen photos as the 8 inch Mobis Gen4
               : Map card imaged read-only, twice, hashes agree
               : Hyundai's E543 update unpacked offline
               : Bootloader, init, setuid helper and card check decompiled
               : Main micom (V850) disassembled, factory mode traced
               : Nav skin and texture formats parsed
    2026-12-04 : Card image cloned to a spare SD
               : Clone refused by the car
               : Original card back in, nav working
    2026-12-29 : All 680 files in the current update manifest verified
               : Four map skins parsed and junction artwork indexed offline
               : Day and night test skins built, reversed and verified
               : Three G45 menu previews matched to palettes and E543 illumination callbacks traced
               : Feature guide built and road-only edits verified across four skins
               : Downloaded road paths decoded and compared at 800 × 480
    2026-12-30 : Street names and area polygons decoded from the same tiles
               : Shared texture references checked and road contrast measured in 576 views
               : Stock E543 target matched and the Hyundai G45 startup path traced
               : E543 system renderer loaded eight skins in ARM emulation on the PC
               : E543 Android reached G45 in QEMU with no observed skin reads
               : A virtual cold boot brought MicomService online in the PC guest
               : G45 initialized and the guest read all 54 edited SIMPLEWHITE bytes
               : The original G45 app rendered an 800 × 480 map on the virtual board
               : Matching map captures verified the edited SIMPLEWHITE road colors
               : Live display and touch opened factory Setup and All Menus on the PC
               : Matched G45 views verified Caffé Latte, Mocha and forced Night
    2026-12-31 : Factory Home opened All Menus, Places and My Menu in the faster VM
               : Factory Home clock advanced and its map tile displayed edited roads
               : Stock and edited Home each ran an hour without repeating an earlier Android restart
               : G45 followed a simulated turn and switched from day to night and back on Home
               : Two-hour tests caught a stock Android restart and an uninterrupted edited run
               : The factory Radio/Media tile showed FM, AM and AUX beside the live map
               : Replay separated telematics errors before and after Android restarts
    2027-01-01 : Both stock Dalvik runs completed and revealed drift in simulated GPS time
               : GPS kept time through a 56 km drive with FM on and Binder tracing enabled
               : Tracing caught a stock Android crash during a GPS call and a later Home stall
               : Birch Home displayed live G45 and FM on two simulated drives in E543 Android
               : Four boots measured shorter warm waits for All Menus and Home with Birch
               : Scenic added a working radio dial, favorites, a CarPlay entry screen and a six-action menu
               : Cabin restored driver choices after cold boots and added Bluetooth-first Media, Climate and new menus
    2027-01-02 : Birch kept the selected source through simulated interruptions and timed 60 taps on each build
               : The opening page became selectable before Android Home with simulated wheel and knob controls
               : Birch reduced Forest artwork by 18 percent and passed 60 tap and 30 button checks per boot
               : Parallel startup brought Home focus forward by 2.66 seconds in a paired E543 VM test
               : Forest and Walnut followed E543 illumination and Map gained tuner and playback controls
               : Birch kept the map visible through G45 startup and cut confirmed FM and AM switching time
```

Session by session, newest first: **[LOG.md](LOG.md)**.

## Reading this repo

The [documentation index](docs/README.md) covers the workbench, map tools, hardware evidence and project history. See [the unit](docs/the-unit.md) for findings about this car.

Every claim carries a grade. A finding is only as strong as its source:

| Grade | Means |
|---|---|
| **[C]** | Read off the car itself |
| **[P]** | Primary source: Hyundai bulletin, service manual, owner's manual |
| **[T]** / **[R]** | Read in the files of Hyundai's update package |
| **[V]** | Verified by computation |
| **[F]** | Forum claim |
| **[M]** / **[I]** | Inference |

Newer findings win over older ones; the dated files are kept as they were.

## Scripts

All offline, pure Python where possible, read-only on their inputs. Paths are arguments; nothing is specific to one car. Run Python with `python -I`.

| Folder | What's there |
|---|---|
| [`scripts/gen4.py`](scripts/gen4.py) and [`gen4lab/`](scripts/gen4lab/) | Build the studio, compile isolated test skins, verify experiments and [check the E543 package and G45 startup path](docs/compatibility.md#reproduce-the-read-only-checks). |
| [`scripts/gen4_emu.py`](scripts/gen4_emu.py) | [Run the system renderer on the PC](docs/renderer-emulation.md#repeat-locally) and compare its in-memory style objects with a studio experiment. Requires PyGhidra. |
| [`scripts/gen4_vm.py`](scripts/gen4_vm.py) | [Boot E543 Android](docs/head-unit-vm.md#repeat-locally) on an isolated ARM virtual board, launch navigation and measure disk reads with stock and edited media. |
| [`scripts/gen4_live.py`](scripts/gen4_live.py) | [Open factory Home](docs/head-unit-vm.md#open-the-live-panel), [Birch Home](docs/birch-home.md) or the full map. Use `--measure-controls` for [Birch startup and input timing](docs/birch-home.md#repeat-the-comparison), `--measure-home` for the menu round trip, `--drive` for a short trip, or `--tour 4 --unattended --trace-binder` for a [long drive with FM](docs/head-unit-vm.md#long-drive-with-fm) on factory Home and a private replay. |
| [`scripts/gen4_compare_panels.py`](scripts/gen4_compare_panels.py) | Compare private VM captures against a studio recipe with an offline slider. Use `--home` for the launcher preview or `--drive` for [eight stages of a drive](docs/head-unit-vm.md#repeat-and-inspect-a-drive). |
| [`scripts/card/`](scripts/card) | `image-card.sh`: read-only image of an SD card with its CID registers. `write-clone.sh`: writes an image to a *spare* card, refusing the original by CID. `fat_ls.py`: list and read a FAT32 image without root or mounting. |
| [`scripts/firmware/`](scripts/firmware) | Download verification, update unpacking, firmware analysis, nav skin and texture parsers, and an offline junction artwork viewer. |
| [`scripts/diagnostics/`](scripts/diagnostics) | `stick-report.sh`: a read-only log report for an existing shell. Draft; never run on a unit. |
| [`scripts/scan_public.py`](scripts/scan_public.py) | Pre-commit scan of everything git would publish, for identifiers, keys, vendor binaries and decompiled vendor code. |

### Check a local U.S. Gen4 download

Run from the repository root with Python 3.9 or newer. Replace `UPDATE` with the folder containing the single `.ver` file. The verifier reads every listed payload. Its optional `--reference` argument accepts a previously saved manifest. The viewer creates a new file containing vendor imagery. Keep it in the ignored `private/` directory.

```text
python -I scripts/firmware/verify_update.py "UPDATE"
python -I scripts/firmware/rendering.py "UPDATE/Data/Nation/NA/STD45" --html private/junctions.html
python -I scripts/firmware/skn_dump.py "FIRST.skn" --diff "SECOND.skn" --styles 2
python -I -m unittest discover -s tests
```

The tests use synthetic inputs and work without a download. The [skin reader](scripts/firmware/skn_dump.py) compares matching key bodies and reference slots. The [texture reader](scripts/firmware/theme_image.py) inspects the separate texture library.

## The rules

These are the project's hard rules, in [CLAUDE.md](CLAUDE.md):

- **The car stays whole and drivable.** Nothing is written to the car, its head unit or its map card without the owner's yes to that specific thing. That covers pairing, resets, updates, variant coding and every "update?" prompt.
- No risky experiments on the car. The current work is offline.
- Hyundai's updater and the TSB procedure erase the original map card. Neither ever sees it.
- Anything taken from the car stays in a gitignored `private/` folder.

## What is not here, on purpose

No Hyundai, Mobis or LG firmware, files or keys. No passwords, access codes or identifiers from the car. No decompiled vendor code. No tools that break protection. The scripts here read file formats; the update package itself, and everything extracted from it, stays private. `scan_public.py` checks for all of that before every commit.

## If you have one of these

The car's own E483 build is the biggest blank. Observations that would help (photos and notes, not firmware files):

- **The E483 engineering mode**, especially whether a "USB Copy" tab exists and which rows it shows.
- **Board photos of an 8" DH or Sonata LF Gen4 unit**: the internal debug connector, and anything that looks like test pads near the main micom.
- **Connector pinouts** with unassigned pins: the micom's factory-mode pin and serial line come out somewhere.
- Any first-hand report of a **Gen4 unit on pre-E509 software** taking a repacked update.

Open an issue.

> **If you open engineering mode on your own car:** look, do not tap list entries. The variant coding page writes to the micom the moment you select something, with no confirm.

## Neighbours

The 9.2" LG unit in the same car line (MeeGo on an Intel Atom) has been opened in public. Notes on that work, kept for reference: [docs/reference/9.2-inch-unit.md](docs/reference/9.2-inch-unit.md). None of it applies to the 8" unit.

---

Not affiliated with Hyundai, Genesis, Hyundai Mobis or LG. Names identify the hardware. This repository records research and provides no vehicle installation procedure.
