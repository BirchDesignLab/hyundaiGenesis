# The unit in this car

Living page. What is known about the head unit actually in the car, as of the date on each line. Identifiers themselves are in `private/ids.md`.
Grades: **[C]** read off the car, **[P]** primary source, **[T]** read in Hyundai's update package (build E543, see `update-teardown-2026-12-03.md`), **[F]** forum claim, **[M]** my inference.

The car runs build E483. Every [T] line describes E543, the build the update would install. Hardware facts carry over; software behaviour may not.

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
    CARD --> DATA["data only<br/>could restyle the nav screen"]
    DATA --> CHK["E483 checks the card<br/>copy refused"]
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
- **Map card:** the firmware's card check reads the card's CID for a Hyundai marker and a date code that must match the map edition on the card (decompiled). It does not tie the card to a car, and in E543 it only runs on China-region units. [T] The bulletin's "not the OE SD card from the vehicle" text is not in E543. [T] The car's own card passes that rule in full (computed from its CID and the image), and the check library is older than E483, so E483 very likely contains it. **E483 runs it on this car:** a byte-identical copy of the card on an ordinary SD card was refused with "Failed to authenticate navigation" (2026-12-04, lock tab on and off). [C][T][M]
- **What the card holds:** data only (map, search, voice data, fonts, sounds, nav skins). Nothing on it is code the unit loads; the nav app file on it is a 2013 leftover the unit only checks for presence. The nav screen colours, icons, fonts and sounds are read from the card, so changed card files could restyle the nav screen without touching the unit. E483 refuses a copy on an ordinary card (above), so that would mean the original card itself, or a unit on E543. Not tried. [C][T][M]
- Brick report: a Gen4 update that failed at stage 2 of 5 left the unit stuck on "Update failed" through resets and other firmware versions. [F]

## Decision (owner, 2026-12-03)

```mermaid
flowchart TB
    NOW["the car today<br/>E483 · factory 2015"] --> R1["1 · Hyundai update to E543<br/>CarPlay, 2025 maps<br/>one-way door"]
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

## What this means [M]

- The lag is a 2011-era Android on a single-core 2011 chip. There is no cheap hardware fix.
- Three roads, in rising effort:
  1. **Hyundai's own update**, for Android Auto / CarPlay and 2025 maps. It needs a 32 GB or larger card, so the original card can stay untouched. Costs: a one-way door on the unit (no downgrade, E483 is lost, the older and probably open update scheme is replaced by the signed one), all three micoms and the bootloader are reflashed, and a failed update is the one documented brick.
  2. **Modified Gen4 firmware.** Closed on E543 without Hyundai's keys. Probably open on E483-era firmware. Bench only, on a spare unit that still has old firmware. What it buys on Gingerbread is small.
  3. **Replace the brain, keep the screen.** A small computer feeding the factory 800x480 LVDS panel, touch read from the monitor's CAN pair, audio out by SPDIF to the factory amp, amp control on Multimedia-CAN. This is the road that ends with something of our own on that screen, nobody has published it, and it does not care which firmware the unit runs.
- Before road 1 is ever taken: image the card, and photograph the engineering mode as it is on E483. Neither can be redone afterwards.

## Not known

RAM and eMMC size. Everything about E483's software beyond its version screens: update scheme, recovery key, whether its console and ADB are closed, whether it checks the card. Whether the chip enforces signed boot. Whether the front USB port can be switched to device mode. The pinout of the internal debug connector. What else the head unit does for the car beyond climate display and camera (chimes, guidelines).
