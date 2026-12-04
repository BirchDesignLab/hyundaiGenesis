# Teardown of Hyundai's navigation update, 2026-12-03

What the April 2025 update for the 8" Genesis (DH) contains, read offline on a PC. Nothing was run, nothing touched the car, its head unit or its card.
Hyundai's files, passwords, keys and the working notes with line references are in `private/firmware/` and stay there.

Later the same day the two native pieces that needed a disassembler were decompiled with Ghidra; sections 5 and 6 carry the result.

Grades: **[R]** read in the files, **[V]** verified by computation, **[I]** my inference, **[F]** forum claim (from earlier notes).
Scope: everything here describes build **E543**. The car runs **E483**, which we do not have. Anything said about E483 is inference and marked so.

## 1. Layout

- The updater staged 24 GB, 681 files. [R] It does not fit the car's 16 GB card. [V]
- Root: `Data` (21 GB map and search), `vr` (0.65 GB), `update` (2.5 GB), `BIN` (32 MB), `Text.Info`, `HKMC_Navi.apk`, and a `.ver` manifest (one line per file: folder, name, id, checksum, size). [R]
- `HKMC_Navi.apk` on the card is a 13-byte marker. The real nav app is in the unit's system image; the card carries its resources and seven encrypted native libraries under `BIN`. [R]
- Target model `ST_DH_NA`, vendor Hyundai. Installs **`ST.DH.USA.E543.250408`** (the car is on `ST.DH.USA.E483.150924`). Internally the same build calls itself `ST.DH.NA.E543.250408`; the model check uses that form. [R]
- Also installs: main micom `2121.210825`, sub micom `1049.190416`, monitor micom `1066.161005`, a new bootloader, kernel, recovery, a boot snapshot and a 1.8 GB voice-recognition image. Modem and GPS firmware are named but not included. [R]
- Nav app on the card: `STD4.NAM.HMC.260811` (car shows `ST4.NAM.HMC.150612`). `BIN/G45` is the Hyundai set, `BIN/G40` the Kia set. [R]

```mermaid
pie showData title Where the 24 GB goes, in GB
    "Data · map and search" : 21
    "update · firmware images" : 2.5
    "vr · voice recognition" : 0.65
```

## 2. Can it be opened

Yes, all of it.

- `update/system` holds the same Android OTA package three times: [V]
  1. `update.zip`, not encrypted, signed with a chip-vendor development test key.
  2. `update_encrypted.zip`, password-protected. The forum password opens it. Its contents are byte-identical to 1.
  3. `update_system.bin`, password-protected with a different password, which the update app derives from the public version string. Its package is signed with a Hyundai Mobis key instead.
- Copies 1 and 2 are for units without the newer security scheme. An E543 unit uses only copy 3. [R]
- Inside the package: `system.img` (raw ext4, 313 MB), a boot image (kernel + ramdisk), a recovery image, a boot logo, the install script. Bootloader, snapshot, voice image and the three micom images sit beside it as plain files. [R]

```mermaid
flowchart LR
    PKG["one Android OTA package<br/>system, boot, recovery, logo"] --> C1["update.zip<br/>not encrypted<br/>chip-vendor test key"]
    PKG --> C2["update_encrypted.zip<br/>forum password<br/>same bytes as update.zip"]
    PKG --> C3["update_system.bin<br/>password from the version string<br/>Hyundai Mobis key"]
    C1 --> OLD["units on the older scheme<br/>probably E483"]
    C2 --> OLD
    C3 --> NEW["E543 units"]
    class OLD unknown
    class NEW read
    classDef closed fill:#b71c1c,stroke:#7f0000,color:#fff
    classDef unknown fill:#f9a825,stroke:#c17900,color:#000
    classDef read fill:#1565c0,stroke:#0d47a1,color:#fff
    classDef ok fill:#2e7d32,stroke:#1b5e20,color:#fff
```

## 3. What the unit is

- **Freescale i.MX53** (single Cortex-A8), board family "iBox", built from Freescale's i.MX53 automotive reference Android tree. [R]
- **Android 2.3.4**, SDK 10, `user` build tagged `test-keys`, built 2025-04-08. Confirms the forum's version. [R]
- **Linux 2.6.35.3.** U-Boot bootloader. [R]
- Display **800x480 over LVDS**. Touch is an Atmel maXTouch controller. [R] Confirms the LVDS assumption.
- Two CAN controllers, a MOST network driver, Ethernet (debug only), SPDIF out, CSR Wi-Fi and Bluetooth, an LG Innotek CDMA modem (Qualcomm MDM6600, Verizon), SiriusXM tuner. [R]
- Internal eMMC with nine partitions: system (read-only), data, media, cache, voice, update staging, log, and a raw boot area. [R] Size not stated; 16 GB fits the numbers. [I] RAM size not found.
- **It boots from a snapshot.** The bootloader first resumes a factory-made hibernation image and only cold-boots if that fails. The update ships a new snapshot matched to its system image. Any modified system has to deal with this. [R]

## 4. Engineering mode in this build

- Still there. [R]
- Entry confirmed as posted: Setup > System Info > Storage, five taps in the bottom-left corner, one in the bottom-right, all within 3 seconds of the first tap. Targets are invisible 60dp squares. [R]
- That path asks for a 4-digit code. It is a fixed table keyed on the last digit of the year, read from the unit's clock; before the unit has real (GPS) time it uses a default. No device ID, no lockout. The owner's private table is exactly right. [R]
- **Two doors skip the code.** A second storage screen (under the newer settings menu) has the same gesture and opens the menu directly. A third tap target between the two corners opens the modem engineering menu directly. [R] Which storage screen the car shows is not known.
- What it offers: version and diagnostic pages, variant coding, radio/DSP/tuner settings, log export to USB, a profiler config page, modem pages. [R]
- **Variant coding writes at once**, on selection, with no confirm, and goes to the micom. Looking is safe; tapping a list entry is a write. [R, I for where it lands]
- The ADB page exists in the app but no menu leads to it, and all it does is flip the USB port's role pin. A file browser and a developer-tools shortcut exist too, but the apps they open are not installed. No APK install, no shell. [R] This matches the forum's "mostly for looking".
- A hidden pair of switches (second five-tap gesture on the app-store info page) controls a system-wide lock on installing and starting unapproved apps. [R]

## 5. Ways to a shell

- Properties say locked: secure on, debuggable off, ADB off. [R]
- The boot script says otherwise. In this build the root console shell and the ADB daemon both have their "disabled" lines commented out, with developer notes dated 2017 saying this was meant for engineering builds. It shipped in a production build. So on E543 a **root shell sits on the serial console** from boot, and **adbd always runs** (as the unprivileged shell user). [R] E483 predates those notes and probably has the stock, closed behaviour. [I]
- A small **setuid-root helper** in the system image is given root ownership at every boot. Decompiled: it sets its user and group to root and starts the system shell with the caller's arguments. There is no check of who is calling. Any local user, including ADB's, becomes root through it. [V]
- Getting to either needs hardware:
  - Serial console and a debug Ethernet port are on an internal connector for a Mobis debug board. When the board's Ethernet detect pin is active the unit brings up ADB over TCP on a fixed address. [R] This is the forum's "UART or Ethernet".
  - ADB over USB needs the USB port switched to device mode, which engineering code and the micom can do. Whether the front port can is open.
- Bootloader: full U-Boot command set on the same serial port, including memory write, serial and USB download. No boot delay. The bootloader image carries no secure-boot signature. [R][V] Whether the chip's fuses demand one cannot be seen from here.
- Recovery starts from a command file the update app writes, or on boot failure. It reads SD and USB. No key combination found in the bootloader. [R]
- A USB autorun exists: a root service runs scripts from a stick if they carry Hyundai Mobis signatures. Only engineering mode's "copy image to USB" items start it. [R]

## 6. How the map card is authenticated

Not the way the notes assumed.

- The firmware has a card check: a native library reads the SD card's **CID register** and tests it two ways. The card must carry a fixed Hyundai marker (in the product name, or as a pattern in the serial number) and a year and half-year code that matches the map data version on the card; a checksum over the start of the main map file must match too. A factory test marker skips the date match. So it checks for a Hyundai-made card whose date code fits the map edition on it. **Nothing ties it to one car**: no unit ID is read, no reference value is stored, nothing is written to the card. [V, decompiled]
- The nav app calls that check **only on China-region units**. On a North America unit it never runs. [R]
- The unit's 10-digit Device ID is derived from the Wi-Fi MAC and is passed to a separate data-licence call in the same China-only path. [R]
- The bulletin's "not the OE SD card from the vehicle" text is nowhere in this firmware. [R] It may come from an older build or from Hyundai's PC tools. On E483 the behaviour is unknown.
- Hyundai's own package needs a card larger than the car's original. So an E543 unit must accept a card that is not the original. [I]
- The nav libraries on the card are AES-encrypted and RSA-signed; the unit decrypts them, checks the signature against keys built into a system library, and only then loads them. A newer version file on the card triggers the install; older is refused. [R, I for the cipher details]
- Separately, an antivirus-vendor component scans APKs at install on US-model builds and can refuse them. [R]

```mermaid
flowchart TD
    START["nav app starts"] --> REG{"China-region unit?"}
    REG -->|"no · North America on E543"| SKIP["no card check"]
    REG -->|yes| CID["read the card's CID register"]
    CID --> MARK{"Hyundai marker<br/>in name or serial?"}
    MARK -->|no| FAIL["Failed to authenticate navigation"]
    MARK -->|yes| DATE{"year and half-year code<br/>match the map edition?"}
    MARK -->|"factory test marker"| SUM
    DATE -->|no| FAIL
    DATE -->|yes| SUM{"checksum over the start<br/>of the main map file?"}
    SUM -->|no| FAIL
    SUM -->|yes| PASS["card accepted"]
    class FAIL closed
    class PASS,SKIP ok
    classDef closed fill:#b71c1c,stroke:#7f0000,color:#fff
    classDef unknown fill:#f9a825,stroke:#c17900,color:#000
    classDef read fill:#1565c0,stroke:#0d47a1,color:#fff
    classDef ok fill:#2e7d32,stroke:#1b5e20,color:#fff
```

Added 2026-12-04: E483 runs this check on this North America car. A byte-identical copy on an ordinary SD card was refused with the message above. [C]

## 7. How an update is checked

In order, on an E543 unit: [R unless marked]

1. Model: first three fields of the version must match the unit's.
2. Version: must be newer. Older or same gets a message with no install button. A flag file on the media skips this comparison only.
3. Every file listed in the certificate manifest must match an **RSA-2048 signature** over its salted SHA-512. The public key is in the update app; the private key is not in the firmware. All 15 entries verify. [V]
4. The system archive is opened with the derived password. Not a real barrier: it comes from the public version string.
5. Images are copied to the internal staging partition; the three micoms are flashed by the app.
6. Reboot to recovery, which checks the package's **whole-file signature against one Hyundai Mobis key** and runs the install script. [V for which key] Recovery then writes the bootloader, snapshot and voice image without checking them again. [I]

```mermaid
flowchart TD
    A["1 · model matches"] --> B["2 · version is newer"]
    B --> C["3 · every file in the manifest<br/>RSA-2048 signed · Hyundai key one"]
    C --> D["4 · open the system archive<br/>password from the version string"]
    D --> E["5 · stage images<br/>flash the three micoms"]
    E --> F["6 · recovery checks the whole package<br/>Hyundai Mobis key two"]
    F --> G["install script runs<br/>bootloader, snapshot, voice written"]
    class C,F closed
    class D unknown
    classDef closed fill:#b71c1c,stroke:#7f0000,color:#fff
    classDef unknown fill:#f9a825,stroke:#c17900,color:#000
    classDef read fill:#1565c0,stroke:#0d47a1,color:#fff
    classDef ok fill:#2e7d32,stroke:#1b5e20,color:#fff
```

Red: needs a private key Hyundai holds. Amber: a password, but derived from public text.

What a repacked package would have to satisfy:

- **On E543:** two private keys Hyundai holds (the manifest-signing key and the recovery key). Nothing in the package or firmware yields them. Closed. [V for the checks, I for "closed"]
- **On a unit without the newer scheme:** the same code falls back to unsigned checksum files, the fixed forum password, and the test-key-signed package. Every gate then rests on material that is public or recomputable. That includes the test key: its certificate is byte-identical to the one in the chip vendor's published Android source tree, where the private half sits beside it. [R for the fallback code; V for the certificate match; I that the published private file pairs with it (not downloaded) and that E483 is such a unit] This is the likely explanation for the one forum report of a repacked package flashing from SD.

No package was built or modified.

## 8. What installing it would change for good

- Rewrites bootloader, kernel, system, recovery, boot snapshot, voice image, and all three micoms. Formats the data, log and one backup partition; settings and listed app data are carried over. [R]
- **No way back.** Single system and recovery partitions, no rollback slot, and the new update app refuses older versions and unsigned packages. [R][I]
- **Closes:** the new recovery trusts only the Mobis key, and the new update app demands the RSA-signed manifest. If E483 is on the legacy scheme, this update ends the only firmware route that needs no Hyundai secret. [V for E543's state, I for E483's]
- **Opens:** the always-on root console and ADB daemon, and the setuid helper. All need the unit on a bench or a cable to an internal connector. [R]
- **Loses:** E483 itself. The car's unit is the only copy we have and there is no way to read it out first.
- Needs a card of 32 GB or more. The original card can stay untouched in a drawer. [I]

```mermaid
flowchart LR
    E483["E483 · the car today<br/>probably the older update scheme"] -->|"Hyundai update<br/>on a 32 GB card"| E543["E543<br/>CarPlay · 2025 maps<br/>signed updates only"]
    E543 -.->|"no rollback slot<br/>older versions refused"| E483
    linkStyle 1 stroke:#b71c1c,stroke-width:2px
```

## What this means for the three roads in `the-unit.md`

1. **Hyundai's own update.** Works as advertised, and a second card can be used, so the original card need not be erased. But it is a one-way door on the unit: it trades the E483 firmware and its probable open update path for CarPlay and newer maps. The failed-update brick risk is unchanged. [I]
2. **Modified firmware.** On E543: closed without Hyundai's keys, though E543 is far easier to get a root shell on with the unit on a bench. On E483-era firmware: probably open, pending two facts we cannot read without a shell (which scheme its update app uses, which key its recovery holds). The test key is no obstacle: it is a published development key. A bench unit on old firmware is the place to find out. Never the car. [I]
3. **Replace the brain.** Strengthened. The panel is confirmed 800x480 LVDS, and the firmware names every part the replacement must talk to. It does not depend on which firmware the unit runs, so it is unaffected by the choice in road 1. [R][I]

## Not established

- Anything about E483 beyond what its screens show.
- RAM and eMMC size; the main micom's chip.
- Whether the chip enforces signed boot.
- Whether the front USB port can be put in device mode.
- Where the bulletin's "OE SD card" message comes from.
