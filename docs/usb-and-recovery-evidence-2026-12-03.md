# USB diagnostics and recovery evidence, 2026-12-03

The car has the US 8-inch standard navigation unit on E483. The available update is E543. The strongest new finding is that E543 has a built-in log exporter separate from its image-dump mechanism. There is still no demonstrated way to restore the car's E483 software and settings after a failed modification.

## USB mount and filesystems

E543's Android volume table maps `/mnt/udisk` to the Freescale EHCI USB host and gives the map card a separate MMC entry at `/mnt/extsd`. Its `auto` field selects the first usable partition. Android's media software also opens the external UDisk for scanning. Together with Hyundai's description of the cabin multimedia port, this strongly identifies the front media socket. The mount table does not identify a dashboard connector or prove its wiring. Local sources are `work/system/etc/vold.fstab` and the extracted MediaProvider bytecode under `private/firmware/`.

Hyundai's US 2015 Genesis navigation manual documents FAT12, FAT16 and FAT32 on the multimedia port and excludes NTFS for USB media. FAT32 has the clearest support for this car. The E543 volume daemon contains exFAT and NTFS detection code, and the boot script requests both drivers. Recovery lists USB as VFAT in its fstab, but its binary also contains exFAT and NTFS mount diagnostics and its ramdisk ships both drivers. Actual read/write support for each filesystem on E483 remains unmeasured. [2015 Genesis navigation manual, printed page 2-22](https://freshmanuals.com/manuals/owners.hyundaiusa.com/2015/genesis/2015-Genesis-Navigation-Manual.pdf#page=46)

## What the three E543 rows do

| Engineering-mode row | Evidence from the factory software |
| --- | --- |
| Copy Logs to USB | The app calls the framework log dumper. The service starts the built-in `export_log` program with Android's diagnostic DropBox directory and the USB mount as arguments. The binary contains a timestamped tar archive filename. Its internal staging and cleanup writes have not been audited. |
| Copy Gang Image to USB | The app writes a local request marker and starts a root helper that expects a script on USB. The archive listings and extracted files searched yielded no factory imaging script. A service stick is one possible source. Hyundai's distribution method, the storage regions captured, the output format and any restore procedure remain unknown. |
| Copy Hib Image to USB | The app writes a different local request marker and starts the same helper. Its name indicates a hibernation image. The shipped update contains a 128 MiB hibernation image, but that file does not establish the export format or prove a restore path. |

```mermaid
flowchart LR
    EM["engineering mode<br/>USB Copy tab"] --> LOGR["Copy Logs to USB"]
    EM --> GANG["Copy Gang Image to USB"]
    EM --> HIB["Copy Hib Image to USB"]
    LOGR --> EXP["export_log<br/>DropBox directory to USB<br/>timestamped tar"]
    GANG --> MK1["local request marker"]
    HIB --> MK2["a different marker"]
    MK1 --> HELP["root helper"]
    MK2 --> HELP
    HELP --> SCRIPT["expects a script on USB<br/>none found in the update"]
    SCRIPT --> VER{"signature check<br/>may fail open · untested"}
    class EXP read
    class SCRIPT,VER unknown
    classDef closed fill:#b71c1c,stroke:#7f0000,color:#fff
    classDef unknown fill:#f9a825,stroke:#c17900,color:#000
    classDef read fill:#1565c0,stroke:#0d47a1,color:#fff
    classDef ok fill:#2e7d32,stroke:#1b5e20,color:#fff
```

The relevant files under `private/firmware/work/` are `dex/HKMC_EngineerMode.odex.txt` (CopyToUSBLog), `dex/com.windriver.odex.txt` (LogDumper and MiscService), `boot/ramdisk/init.ibox.rc` (the log service), and `system/bin/export_log`. The archive search covered the member listings in the navigation update copy, including the system update archives, and filenames in the extracted trees. Separate service media may contain additional files.

The E543 shell has NetBSD ash provenance. Static analysis suggests the signature check may fail open. Its behavior on a unit remains untested.

The [diagnostic report script](../scripts/diagnostics/stick-report.sh) runs manually in an existing shell. It reads four kernel status files and requests up to 200 lines from the main Android log, then writes the report to standard output. Its partition section lists device sizes. The script reads neither partition contents nor map-card assets and does not invoke the factory USB helper. The desktop tests covered this report only.

## Recovery, bootloader and snapshot

**Emergency mode.** In E543's recovery program, the routine identified by its log tag as `readCmdline` reads the kernel command line. It selects emergency update handling if the bootloader requested forced recovery. In the other branch it checks for a saved emergency marker and otherwise logs normal update mode. The forced branch can itself fail when the update partition cannot be mounted. The recovery program's messages name both USB memory and the card as emergency update sources. This describes a decision inside a running recovery program. It does not show that disabling an Android app brings up recovery or that recovery will restore old settings. Evidence is in `work/ghidra-snap/recovery.asm`, around addresses `0xe450` through `0xe54c`, with string targets checked against `work/recovery/ramdisk/sbin/recovery`.

**Verification.** The E543 recovery installer contains a whole-file signature verifier for the OTA ZIP and a key set in the recovery ramdisk. The evidence reviewed does not establish exactly which components every emergency branch authenticates. The package on hand installs E543. No matching E483 restore package or successful E483 restore was identified.

**Bootloader.** The shipped U-Boot defaults specify a zero-second autoboot delay and try snapshot resume first, normal kernel and ramdisk boot second, then a DDR test if normal boot returns. The DDR test provides no firmware restore. The bootloader was later decompiled, and it has three ways into recovery. At start it reads one input pin (only on boards with a certain flag set); high means forced recovery, which is the flag recovery's emergency branch looks for. Otherwise it looks for a recovery command file on the cache partition. And if the kernel-boot command returns with an error outside recovery, it prints “boot failure, going to recovery mode”, loads the recovery image and tries again. In each case it skips snapshot resume. The fallback covers a kernel or ramdisk the bootloader cannot start. An Android that boots but misbehaves does not trigger it. Where the force pin goes on the board is not known. The binary contains USB fastboot support and a Mini-B connection message. That establishes compiled support only. No documented dashboard key combination, front-port download procedure or saved environment from the car was found. The USB fastboot protocol and Hyundai's “fastboot” name for snapshot resume refer to separate functions. Local source is `nau-copy/update/system/u-boot.bin` under `private/firmware/`.

```mermaid
flowchart TD
    PWR["power on · U-Boot<br/>zero-second autoboot"] --> PIN{"force pin high?<br/>flagged boards only"}
    PIN -->|yes| REC["recovery image"]
    PIN -->|no| CMD{"recovery command file<br/>on the cache partition?"}
    CMD -->|yes| REC
    CMD -->|no| SNAP{"snapshot resume"}
    SNAP -->|resumes| ANDROID["Android"]
    SNAP -->|returns| KERN{"normal kernel<br/>and ramdisk boot"}
    KERN -->|starts| ANDROID
    KERN -->|"returns with an error"| REC
    REC --> RMODE{"forced request or<br/>saved emergency marker?"}
    RMODE -->|yes| EMER["emergency update<br/>from USB or the card"]
    RMODE -->|no| NORM["normal update mode"]
    class REC,EMER read
    classDef closed fill:#b71c1c,stroke:#7f0000,color:#fff
    classDef unknown fill:#f9a825,stroke:#c17900,color:#000
    classDef read fill:#1565c0,stroke:#0d47a1,color:#fff
    classDef ok fill:#2e7d32,stroke:#1b5e20,color:#fff
```

An Android that boots but misbehaves reaches none of the recovery branches. Recovery installs E543; nothing here brings back E483.

**Cold boot.** The snapshot loader reports checks on its header, board and eMMC information, system partition geometry, decompression and a SHA-1 digest. When the snapshot attempt returns to the default boot sequence, U-Boot tries normal boot. The artifacts do not demonstrate that every fault returns cleanly. A change to an app's enabled state is not one of the identified checks. After Android starts on a cold boot, the vendor suspend script can create a fresh snapshot following a roughly 40-second stabilization loop. That requires snapshot creation to be enabled, the system not to be marked already hibernated, and no pending recovery update configuration. A successful cold boot reloads the system on disk with its current settings. It offers no rollback of a bad setting. See `private/firmware/notes-snapshot.md` and `private/firmware/work/system/vendor/bin/suspend`.

## Public visual evidence for E483

| Source | What it establishes |
| --- | --- |
| Kia PS506, June 2017 | Page 4 shows **USB Copy** on the engineering-mode home screen of a 2017 Niro UVO 3.0. The photo establishes the label existed by 2017. It does not show the contents of the tab. [Kia bulletin, page 4](https://static.nhtsa.gov/odi/tsbs/2017/MC-10116107-9999.pdf#page=4) |
| Hyundai Grandeur HG owner, June 2025 | A Hyundai Standard Gen4 owner documents engineering mode with photos. The author identifies the April 2025 Korean update. This is a same-generation visual reference with a much later build. The specific tab label could not be independently read in the linked photo. [Owner's photo sequence](https://hwsw00.tistory.com/42) |
| Genesis DIS owner, January 2016 | A period firsthand report describes a USB log export to a dated directory. The discussion concerns the premium DIS interface. It does not identify a standard-navigation E483 menu. [Genesis owner's report, post 14](https://genesisowners.com/genesis-forum/threads/dis-engineering-mode-on-2015-16-genesis.17755/) |

The search found no photo or video showing both the US Genesis standard-navigation E483 build and its USB Copy screen. The missing evidence is a pair of photos from the same unit showing its software version and the visible menu rows. No USB stick or selection of a dump row is needed to document the screen.
