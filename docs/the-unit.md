# The unit in this car

Living page. What is known about the head unit actually in the car, as of the date on each line. Identifiers themselves are in `private/ids.md`.
Grades: **[C]** read off the car, **[P]** primary source, **[T]** read in Hyundai's update package (build E543, see `update-teardown-2026-12-03.md`), **[F]** forum claim, **[M]** my inference.

The car runs build E483. Observations from the E543 download describe that package. They cannot establish the software behaviour of E483. **[V]** marks a computation on local files.

## Current download and media (2026-12-30)

- **Baseline.** The [U.S. catalog](https://update.hyundai.com/US/EN/updateNoticeView/software-version) lists the 2014–2016 Genesis 8-inch touchscreen with `ST.DH.USA.E543.250408` and map `NAM.19.47.47.461.001.3` in November 2026. These match the downloaded `.ver` header and `Data/Nation/NA/Map/SDMODULE.bin`. The separate G45 navigation version is `STD4.NAM.HMC.260811.e7025f2`. [P][T]
- **Integrity.** 680 payloads plus the manifest total 24,938,755,386 bytes. Every path, byte count and CRC32 matches. The previous local subset has the same manifest and 59 matching payloads by SHA-256. These checks establish local consistency. [V]
- **Media.** [Hyundai bulletin 20-BE-010H](https://static.nhtsa.gov/odi/tsbs/2020/MC-10180990-0001.pdf) allows aftermarket 32 GB SD media and recommends Class 10, UHS-I or higher. It advises against microSD adapters. Use the available adapter only for desktop tests. The earlier [E509 package was 13.5 GB](https://static.nhtsa.gov/odi/tsbs/2020/MC-10177130-0001.pdf#page=3) and its [troubleshooting table](https://static.nhtsa.gov/odi/tsbs/2020/MC-10177130-0001.pdf#page=13) discusses authentication and original cards. The release at which replacement media became usable on this model remains unknown. [P]
- **Stock update.** A direct installation on the recommended replacement media looks likely. [Hyundai's earlier DH bulletin](https://static.nhtsa.gov/odi/tsbs/2020/MC-10177130-0001.pdf#page=7) specifically notes that the navigation authentication warning can appear before an update. The clone test left both the E483 installer decision and post-update stock navigation untested. The factory card image contains no E483 rollback. [C][P][M]
- **G45 startup.** The [compatibility check](compatibility.md) matched the public vehicle code to the stock system image. In the E543 navigation app the Hyundai branch for region 101 selects G45, compares an external and internal navigation version and requests five libraries. The two firmware checksum lists name only paths under `update/`. The download manifest includes all four skins. [T][V]

- **PC launch.** The [head-unit VM](head-unit-vm.md#four-palette-test) started the original Android application. Dalvik added all five G45 libraries. The virtual controller and Mesa allowed MicomService and native navigation to initialize. G45 rendered the modified roads in all three daytime palettes and forced Night. Both guests read all four files. The physical unit remains untested. [V]

### Navigation resources

| Measurement | Factory image | Current download |
|---|---|---|
| Skin location under `Data/Nation/NA` | `STD45/SKIN` and duplicate `STD40/SKIN` | `Res/SKIN` |
| Distinct skins | 3 | 4 |
| Keys / styles per skin | 824 / 1,005 | 1,376 / 1,509 |
| Road-style keys per skin | 17 | 20 |
| Indexed textures | 2,189 | 630 |

All seven distinct skins have the same two version bytes. Their padding and style positions differ. Fourteen type 2 keys have identical 28-byte bodies in all seven. Only two of those retain the same table index. A three-byte RGB edit at each shared key could be parsed and reversed exactly in memory. [V]

The [feature guide](map-features.md) groups each current skin into 1,271 type/code pairs. The older E543 renderer and its North American controller give specific evidence for 101 families. The road polygon path uses +4 for the pen and +16 for the shadow. Class numbers alone cannot identify a real highway or residential street. The roads-only experiment changed 54 bytes per skin and reversed cleanly. [T][V]

The [road sample](map-features.md#roads-from-the-download) uses four adjacent tiles from the current map. Each experimental skin remains 105,654 bytes. The desktop reader, geometry and 800 × 480 comparison stay on the PC. No additional draw work is expected from changing only RGB. Frame rate, memory use and acceptance of modified data on the car remain open. All four experimental files differ from their manifest CRCs. [T][V][M]

### System renderer under ARM emulation (2026-12-30)

The [PC test](renderer-emulation.md) exercised original instructions from E543's `system/lib/libredEngine3D.so`. With the filenames supplied to the reader, all four current stock skins and their road edits loaded. The missing-file control failed as expected. All 1,376 keys and 1,509 styles in each file matched in memory, as did the 630-entry texture directory. All 356 paired pen lookups and 220 paired shadow lookups changed as predicted. [V]

The pictured map, vehicle integration and the separately packaged `BIN/G45` program were outside this older reader experiment. The later [matched VM views](head-unit-vm.md#visible-road-color-changes) confirmed the SIMPLEWHITE change in G45. [V]

### G45 resource checks (2026-12-30)

All four current skins name the same 25,940,953-byte image library. The [resource check](../scripts/gen4lab/resources.py) found 630 consecutive IDs, 217 RGB textures and 413 RGBA textures. All entries fit exactly, including every declared mip level. Each skin has 684 nonzero candidate image references in the inspected fields. All fall within the directory. [V]

Two of the 20 road records have a nonzero value at +24. Record #725 has 120. Record #726 has 124 for day and 125 for night. The road preset edits neither record. The ten road styles it touches have zero at that position. Only the RGB channels change. Interpreting the nonzero values as image IDs is an inference. The checks cannot establish what the G45 engine loads. [V][M]

In the earlier system renderer, `CM3DStyle::LoadTheme` (0xF9460) calls `LoadKeyStyleList` (0xF859C) then `ImportBgTexFile` (0xF943C). That last routine passes the texture path to the resource manager. The [names and areas](map-features.md#street-names-and-areas) now visible in the studio were already in the map. The editor adds no new data to the in-car drawing path. File compatibility, runtime selection and vehicle acceptance remain separate questions. [T][M]

### Map colour and illumination

**Mapping for the downloaded G45 package.** The manifest lists exactly four skins in `Data/Nation/NA/Res/SKIN/`. The first two columns come from the menu. The interactive G45 runs confirmed each daytime assignment through disk reads and matching road colour changes. The error columns describe the earlier artwork comparison. [T][V]

| English label | Preview | Daytime file in the VM | Individual RGB error | Next closest |
|---|---|---|---:|---|
| Milk | `map_st1` | `VIT_NA_STD4_THEME_SIMPLEWHITE_7200.skn` | 5.13 | Simple Brown · 13.93 |
| Caffé Latte | `map_st2` | `VIT_NA_STD4_THEME_SIMPLEBROWN_7200.skn` | 4.81 | Simple White · 7.93 |
| Mocha | `map_st3` | `VIT_NA_STD4_THEME_SMARTBROWN_7200.skn` | 3.56 | Simple Brown · 12.48 |

**Night with Mocha selected.** Setting Illumination to Night in the VM loaded `VIT_NA_STD4_THEME_SIMPLENIGHT_7200.skn`. The two maps showed 5,917 exact recipe changes. A shared night design for all three choices remains plausible. The night palette has a lower RGB sum than all three daytime palettes for 300 of 305 shared keys. Each colour also has identical nighttime junction artwork at every matching ID. Junctions have their own files. [V][M]

**How to reproduce the match.** The [menu reader](../scripts/gen4lab/map_modes.py) opens `BIN/G45/DH_45NA.expkg` (19 resources). In `Res/eXUI.exlyt` the three preview names occur at byte offsets 1,024,216, 1,024,852 and 1,025,488. Each caption key follows its preview name by 308 bytes. Their controls share the same x position and width. `Res/English.exlag` resolves each key. The second caption spells it “Caffé Latte”. The two 212 × 224 images for Milk and Mocha come from `eXUI0.exats` and Latte comes from `eXUI1.exats`. [T][V]

The three most common opaque RGB values cover 53.9%, 53.6% and 55.4% of the previews respectively. We compared those colours against opaque type 1 records with a single style reference and an identical 28-byte key body across all four skins. For each colour rank we chose the shared key with the lowest total squared RGB error across the previews. We tried all 24 assignments of three different skins to three labels. The winning root mean square error over 27 channel values was **5.78** on a 0–255 scale. The next best was **24.94**. Each channel on its own favoured the same assignment. Scoring each image separately without requiring different skins also gave the same winners. The previews are artwork, so these scores measure resemblance and cannot prove a file open. [V]

**Display requests in E543.** The [offline trace](../scripts/gen4lab/illumination.py) checks the system service and the navigation app when the build includes `--system`. In `framework/com.windriver.odex`, `SystemService.onCarInfo` supplies an illumination flag. `VideoSetupServiceBase` reports the display mode, illumination and rheostat separately. In `app/HKMC_Navi.odex`, `NaviVideoSetupListener` handles mode and illumination changes. `NaviGLThread.proceedVREvent` passes message **112** to `NativeCall.nativePostMessage`. Its first parameter selects day (1) or night (2). The app reports the night flag to the cluster when this parameter is 2. [T]

| Setting | Illumination off | Illumination on | When illumination changes during normal operation |
|---|---|---|---|
| 0 · Auto | Day (1) | Night (2) | Saves the new value and queues it |
| 1 · Daylight | Day (1) | Day (1) | Saves the new value only |
| 2 · Night | Night (2) | Night (2) | Saves the new value only |

Returning to Auto after loading queues the latest saved value immediately. The cache starts at 1. In Auto while loading, the listener saves illumination changes without queuing them. `doFirstInitProcess` sends the cached value. `doSecodeInitProcess` (spelling in the app) checks again and sends another request if that value changed. Selecting a forced setting queues its own value even during loading. The trace evaluates 24 setting events and 48 illumination events across both cached values, loading states and speech-handler states. Startup and dispatch are checked at their call sites. No firmware was run. [T][V]

**Limits.** The system copy of `DH_45NA.expkg` has 15 resources and two 249 × 96 previews. Its companion `libvitnavijni_45.so` names the older `VIT_NA_STD_THEME_1_D.skn`, `1_N` and `2_D` files. The newer download supplies `BIN/G45/libvitnavijni_45.enc`. The VM exercised the factory menu and a simulated display controller. Actual sensor transitions and the physical source of the illumination flag remain untested. The car still runs E483. [T][V][M]

### Junction artwork

The three `VIT_NA_Rendering_*.hafmma` archives in `STD45` each contain 101 indexed entries. Each has 35 pairs of day and night junction images and 66 transparent overlays. The three daytime variants differ for every scene. The night and overlay bytes match across archives at the same ID. Corresponding `STD40` archives match `STD45` byte for byte. [V] The [offline reader](../scripts/firmware/rendering.py) supports these 01.04.04 archives. It reads original WebP artwork separately from the map styles.

## Identity (2026-12-03)

- The **8" standard navigation unit**, Hyundai Mobis, "Standard-class Gen4". Not the 9.2" LG/MeeGo unit. [C: S/W VER `ST.DH.USA.E483.150924`, navi app `ST4.NAM.HMC...`]
- **Freescale i.MX53** (single Cortex-A8), board family "iBox". U-Boot, **Linux 2.6.35.3**, **Android 2.3.4**. [T]
- Software is the factory 2015 build. Hyundai's Android Auto / CarPlay build was `ST.DH.USA.E509.160420`; the current update installs **`ST.DH.USA.E543.250408`**. **This car has never been updated.** [C][P][T]
- Screen is a separate module, **800x480 over LVDS**, Atmel maXTouch touch controller. [T] Touch returns to the head unit on its own CAN pair; audio leaves as SPDIF to the amp, with nav voice on a separate analog pair. Pinout in `findings-2026-12-03.md`. [P]
- Internal eMMC, nine partitions; 16 GB fits the numbers. [T][M] RAM not known.
- The picture leaves the i.MX53 as 18-bit 800x480 at 60 Hz and goes to the screen over a single wire pair with a UART side channel and a separate touch-interrupt line: a serialized link, not plain multi-pair LVDS. [T: kernel names; a public pinout shows a 4-pin connector with one pair] The kernel also carries an I2C maXTouch driver, so touch may ride that link rather than the CAN pair the service manual names. Unresolved.
- Rear camera and AUX video come in as analog composite through a TW9900 decoder. [T]
- E543 tries to resume a hibernation snapshot first. If that attempt returns, U-Boot tries a cold boot. Once Android is running, the suspend script can take a new snapshot after a roughly 40-second stabilization loop if snapshot creation is enabled, the system is not already marked hibernated, and no recovery update is pending. A cold boot retains settings on disk. [T]
- Wi-Fi and Bluetooth by CSR, module by eSSys. [C: MAC prefix][T]
- Modem is CDMA (LG Innotek, Qualcomm MDM6600, Verizon). That network is gone in the US, so Blue Link likely cannot be activated at all now. [C][T][M]
- Two CAN controllers, MOST driver, SPDIF, SiriusXM tuner, debug Ethernet, three micoms (main, sub, monitor). [T]
- Climate display and rear camera are apps inside the unit. [T]
- Free space: about 6 GB media, 3.3 GB application. [C]

## Ways in

```mermaid
flowchart LR
    subgraph OUT["From outside the unit"]
        SCR["the screen"]
        STICK["a USB stick"]
        CARD["the map card"]
        PKG["an update package"]
    end
    subgraph IN["From inside the unit · bench only"]
        DBG["internal debug connector"]
        PIN["micom factory-mode pin<br/>location unknown"]
    end
    SCR --> EM["engineering mode<br/>look only"]
    EM --> UC["USB Copy rows<br/>untested"]
    STICK --> UC
    UC --> HELPER["root helper runs<br/>a verified script from the stick"]
    DBG --> CON["serial console<br/>root shell"]
    DBG --> UBOOT["U-Boot console<br/>no boot signature"]
    DBG --> ETH["debug Ethernet<br/>ADB over TCP"]
    PIN --> FAC["factory serial command<br/>USB role switch"]
    FAC --> ADB["ADB over USB"]
    ETH --> SU["setuid helper"]
    ADB --> SU
    HELPER --> ROOT(["root"])
    CON --> ROOT
    SU --> ROOT
    PKG --> SIGN{"which update scheme?"}
    SIGN -->|"E543 · two Hyundai keys"| SHUT["closed"]
    SIGN -->|"older scheme · probably E483"| OPEN["test-key package<br/>unconfirmed"]
    CARD --> DATA["factory map data<br/>skin files parsed"]
    DATA --> CHK["E483 refused one clone<br/>cause unconfirmed"]
    class CON,UBOOT,ETH,SU,FAC,ADB read
    class UC,HELPER,PIN,OPEN unknown
    class SHUT,CHK closed
    class ROOT ok
    classDef closed fill:#b71c1c,stroke:#7f0000,color:#fff
    classDef unknown fill:#f9a825,stroke:#c17900,color:#000
    classDef read fill:#1565c0,stroke:#0d47a1,color:#fff
    classDef ok fill:#2e7d32,stroke:#1b5e20,color:#fff
```

Every route as read in E543. Blue: read in the firmware, not tried on a unit. Amber: unconfirmed or untested. Red: closed. The car's E483 is unread on all of them except the card.

- **Engineering mode:** Setup > System Info > Storage, tap the bottom-left corner 5 times, then bottom-right once, within 3 seconds. Invisible 60dp targets. [F: andrewia, XDA p.36; confirmed in E543: T]
  - That path asks for a 4-digit code from a fixed table keyed on the last digit of the year (default before GPS time arrives). Table in `private/gen4-access.md`, confirmed exact for E543. [T] Whether E483 asks at all is not known.
  - In E543 two doors skip the code: a second storage screen with the same gesture, and a centre tap target that opens the modem menu. [T]
  - It is for looking. No APK install, no shell, and the ADB page is unreachable. [T, agrees with F]
  - **Variant coding writes on selection, no confirm, to the micom.** Do not tap list entries there. [T] (The forum claim that changes "do not persist" is not safe to rely on.)
- **Debug hardware:** an internal connector takes a Mobis debug board carrying the serial console and Ethernet. On E543 a root shell runs on that console from boot, adbd always runs, and a setuid helper turns any local shell into root (decompiled: no caller check). [T] This is the forum's "UART or Ethernet", and the "engineering connector" the commercial team uses. [F]
- **USB Copy on E543.** The log row calls Hyundai's built-in exporter, which names a timestamped tar archive. The Gang and Hib rows write local request markers and start a root helper that expects its script on USB. [T] Static analysis suggests the signature check may fail open. Behavior on a unit remains untested. [M] The searched materials yielded no factory imaging script. Its distribution, dump coverage and restore procedure remain unknown.
- **USB media.** E543 maps `/mnt/udisk` to its USB host controller. The media scanner and Hyundai's manual point to the front multimedia port. The period manual lists FAT12/16/32. E543 contains exFAT and NTFS handling, but support on the car's E483 build remains unverified. [T][P][M] [USB mount evidence and manual](usb-and-recovery-evidence-2026-12-03.md#usb-mount-and-filesystems)
- **USB Copy on E483.** The public search found a 2017 Kia photo showing the tab and later Hyundai Gen4 photos. No located photo or video identifies the tab on US standard-navigation E483. A photo of this car's visible menu alongside its existing version photo would settle that question without selecting a dump row. [Public visual evidence](usb-and-recovery-evidence-2026-12-03.md#public-visual-evidence-for-e483)
- **USB role switch:** the phone port can very likely act as a USB device (CarPlay needs that), and its role is a processor-driven pin. Nothing on the screen flips it: the callers are a hidden engineering screen no menu reaches, a telematics flag nothing sets, and a production-line command from the main micom that is honoured only in factory mode. The micom (a Renesas V850, disassembled) enters factory mode from an input pin held low, then takes factory commands, this one included, on its own serial line; no CAN path was found. Where that pin and serial line come out is not known. ADB over that port also needs the ADB daemon running: always on E543, probably not on E483. [T][M]
- **Bootloader:** full U-Boot console on the same serial port; no secure-boot signature on the bootloader image. [T]
- **Recovery.** E543 includes USB fastboot support. Dashboard key entry and a front-port download procedure remain unverified. The bootloader enters recovery three ways: an input pin read at start (forced), a recovery command file on the cache partition, or by itself when the kernel will not start. It does not do so for an Android that boots but misbehaves. The force pin's place on the board is unknown. Once running, recovery recognizes a forced request or a saved emergency marker, names both USB and the card as emergency update sources, and contains a whole-file OTA signature verifier. Emergency verification coverage for individual components and a working E483 rollback remain open. [T][M] [Recovery and boot evidence](usb-and-recovery-evidence-2026-12-03.md#recovery-bootloader-and-snapshot)
- **Update package:** fully openable. Three copies of the system package: plain, forum-password, and a third whose password derives from the version string. [T]
  - E543 accepts only packages signed with two Hyundai-held keys. Closed. [T]
  - Units on the older scheme fall back to unsigned checksums and a test-key-signed package. That test key is the chip vendor's published development key (certificate matches byte for byte), so nothing secret is involved. That is probably why one modder's repacked package flashed from SD. [T][M][F: espectro7844]
  - Which scheme E483 uses is not known. [M: probably the older one]
- **Map card.** On 2026-12-04, this car refused a copy of the factory card with "Failed to authenticate navigation" with the lock tab in either position. The original worked again. [C] The earlier region-specific finding concerns one code path in the E543 system files. It cannot identify the exact mechanism on E483 or establish the behaviour of the downloaded navigation package. [T][M]
- **Factory card.** The image contains map, search, voice, font, sound and skin resources. Keep the original card intact. Use the current download as the working reference. [V]
- Brick report: a Gen4 update that failed at stage 2 of 5 left the unit stuck on "Update failed" through resets and other firmware versions. [F]

## Decision (owner, 2026-12-03)

Historical plan. On 2026-12-29 the owner ruled out disassembly and buying a bench unit. The current approach uses the downloaded package offline.

```mermaid
flowchart TB
    NOW["the car<br/>E483 · factory 2015"] --> R1["1 · Hyundai update to E543<br/>CarPlay and updated maps<br/>rollback unverified"]
    NOW --> R2["2 · modified factory firmware<br/>closed on E543<br/>probably open on E483-era"]
    NOW --> R3["3 · replace the brain<br/>keep the screen"]
    R3 --> X["out · too involved"]
    R1 -->|"plus root on a bench unit"| LEAN["chosen: factory software<br/>leaned out, lightly customized<br/>CarPlay if it can be"]
    LEAN --> WAIT["not applicable to the car as it stands<br/>no bench unit for now"]
    class X closed
    class LEAN ok
    class WAIT unknown
    classDef closed fill:#b71c1c,stroke:#7f0000,color:#fff
    classDef unknown fill:#f9a825,stroke:#c17900,color:#000
    classDef read fill:#1565c0,stroke:#0d47a1,color:#fff
    classDef ok fill:#2e7d32,stroke:#1b5e20,color:#fff
```

Road 3, replacing the brain, is out: too involved. The goal is the factory software, leaned out and lightly customized, with CarPlay folded in if it can be. The owner uses radio, climate, navigation and the camera, nothing else.

What that would take is studied in `lean-e543-study-2026-12-03.md`. Short form: doable on a bench unit from a root shell; nothing enforces the app set; the unit re-makes its own boot snapshot after a cold boot; the app-signing certificates are the chip vendor's published development ones, so our own apps can be system apps; the heavy apps (voice, telematics) are wired in and need trying one by one. Not applicable to the car as it stands. [T][M]

## Current work (2027-01-02)

- **Car.** The owner reports a 15–30 second warmup on E483. The original map card is preserved. The [stock upgrade](compatibility.md) and rollback remain unverified on this unit. The PC work uses the downloaded E543 release.
- **Navigation.** Factory Home is the default in the viewer. Its [preview](head-unit-vm.md#home-screen-comparison) showed 3,970 exact Milk road color changes. G45 rendered [all four edited palettes](head-unit-vm.md#four-palette-test) in the stationary full-map test. [V]
- **Birch Home.** The optional [launcher](birch-home.md#try-it) remembers the finish, clock face, Media or CarPlay shortcut and six radio favorites on this PC. The [early dock](birch-home.md#first-touch) accepts a destination before Home takes focus. The factory notice controls confirmation and timeout. [V]
- **Day and night.** Forest and Walnut follow E543's [illumination setting](birch-home.md#day-and-night). Switching the virtual lamps changes both G45 and Birch in Automatic. Explicit Daylight and Night selections override the lamps. The [split map](birch-home.md#map-and-audio) keeps the station dial or media controls beside the live preview. Packed artwork for a Forest boot fell from 7.29 to 1.87 MiB. [V]
- **Navigation and radio.** Birch [centers the preview](birch-home.md#opening-the-full-map) during the Android task change. The panel stayed lit on both map sets. In a [48-switch test](birch-home.md#faster-band-changes), direct requests to the running radio service cut median time to a confirmed station by 52 ms in Radio and 36 ms on Map. [V]
- **Startup and controls.** In the [paired VM runs](birch-home.md#cold-start), the first valid clock packet moved from 29.33 to 25.71 s and Home focus from 41.77 to 39.11 s. Both runs reached all 60 tap and 30 key targets. The car may already retain the satellite radio files prepared during VM startup. The clock motor and E483 timings remain unmeasured. [V]
- **Phone and cabin.** The [Bluetooth check](birch-home.md#a-phone-that-connects-before-home) moved from 42.04 to 32.86 s. It found the radio off both times. Birch handled simulated stereo loss, calls and projection. The original AUX service switched sources in the background. The CarPlay settings specify USB. Climate supplied no live readings. Phone audio, an active CarPlay session, HVAC, camera and sustained guidance remain untested. [V]
- **Stability.** A [traced stock run](head-unit-vm.md#traced-stock-failure) recorded a Dalvik crash during a telematics GPS call and a later stall. Separate stock and edited boots recorded CarPlay volume exceptions. One navigation test logged a missing field in the Android phone service during provisioning. Birch and G45 continued running. Long-term stability remains open. [V]

## Not known

RAM and eMMC size. E483's update scheme, recovery path and exact card authentication behaviour. Whether the chip enforces signed boot. Whether the front USB port can be switched to device mode. The pinout of the internal debug connector. What else the head unit does for the car beyond climate display and camera (chimes, guidelines).
