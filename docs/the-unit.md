# The unit in this car

Living page. What is known about the head unit actually in the car, as of the date on each line. Identifiers themselves are in `private/ids.md`.
Grades: **[C]** read off the car, **[P]** primary source, **[F]** forum claim, **[M]** my inference.

## Identity (2026-12-03)

- The **8" standard navigation unit**, Hyundai Mobis, "Standard-class Gen4". Not the 9.2" LG/MeeGo unit. [C: S/W VER `ST.DH.USA.E483.150924`, navi app `ST4.NAM.HMC...`]
- **Android 2.3.4** (Gingerbread). [F, several owners of Gen4 units incl. a 2015 Genesis] Navigation is an APK on the map card. [P]
- Software is the factory 2015 build. Hyundai's Android Auto / CarPlay build for this car is `ST.DH.USA.E509.160420`; later map updates go further (a Tucson sibling is on `E543.250408`). **This car has never been updated.** [C][P][F]
- Wi-Fi present, module by eSSys (Korean module maker). [C: MAC prefix]
- Modem reports a MEID, so it is CDMA. That network is gone in the US, so Blue Link likely cannot be activated at all now. [C][M]
- Free space: about 6 GB media, 3.3 GB application. [C]
- Screen is a separate module; touch returns to the head unit on its own CAN pair; audio leaves as SPDIF to the amp, with nav voice on a separate analog pair. Pinout in `findings-2026-12-03.md`. [P]

## Ways in, as reported for Gen4 Mobis

- **Engineering mode:** Setup > System Info > Storage, tap the bottom-left corner 5 times, then bottom-right once. Small targets. Reported on a 2015 Genesis with this unit. [F: andrewia, XDA p.36] On firmware as old as ours it may open with no password; later builds ask for one that rotates by year (table in `private/gen4-access.md`). [F]
- What it is good for: looking. Owners report changes made there do not persist, and that Mobis Gen4 offers **no APK install** from it, unlike the LG and Gen5 units the famous guides cover. [F] One Santa Fe owner says ADB can still be switched on from it. [F, single report]
- **Update package:** `update_encrypted.zip` with a known password. [F] The OTA signing key is private, but one modder reports a repacked, re-encrypted package flashes from the SD card on his build. No one reports ADB shell or root; "the only way in is via a direct UART or Ethernet connection". [F: espectro7844, Nov 2026]
- A commercial team flashes custom Gen4 firmware through an "engineering connector" with the unit out of the car. [F]
- Map card is authenticated against the car. [P] Mechanism not known; one post says the unit looks for a unit ID written on the card.
- Brick report: a Gen4 update that failed at stage 2 of 5 left the unit stuck on "Update failed" through resets and other firmware versions. [F]

## What this means [M]

- The lag is a 2011-era Android on slow hardware, not a worn SSD. There is no cheap hardware fix.
- Three roads, in rising effort:
  1. **Hyundai's own update**, for Android Auto / CarPlay. Biggest gain per hour. Costs: it rewrites the original map card and reflashes the unit, it may close the passwordless engineering mode, and a failed update is the one documented brick. Downgrade is not known to be possible.
  2. **Modified Gen4 firmware.** Feasible in principle, bench only. What it buys on Gingerbread is small.
  3. **Replace the brain, keep the screen.** A small computer feeding the factory 8" panel, touch read from the monitor's CAN pair, audio out by SPDIF to the factory amp, amp control on Multimedia-CAN. Every interface it needs is now named in the service manual. This is the road that ends with something of our own on that screen, and nobody has published it.
- Before road 1 is ever taken: image the card, and photograph the engineering mode as it is on E483. Neither can be redone afterwards.

## Not known

SoC, RAM, flash size. The video link to the panel (LVDS assumed). How the card is authenticated. Whether the newest build still has engineering mode. Whether the SD flash route accepts a repacked package on this car's builds. What else the head unit does for the car (climate pop-ups, camera guidelines, chimes).
