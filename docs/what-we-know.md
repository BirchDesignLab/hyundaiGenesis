# What we know about this car

Facts from the developer, in their words, with the date. Add to it; do not rewrite what is here.

## 12-03-26

- The car: a 2016 Hyundai Genesis sedan. "i love the vehicle and want to drive it until the wheels fall off. i just crossed 100k miles in it."
- Options: "i have every single feature but the 5.0 v8 and heads up display". They think it is the big screen. Not measured: "still unsure my monitor size".
- The complaint: "the infotainment system sucks and is very laggy. i'd love to look into bascially flashing it and putting something custom on there."
- Blue Link: "never had bluelink activated in 5 years".
- The map card: a micro SD "in the middle of the dash". Found 12-03 and taken out: "also have the micro sd next to me. had no idea there was one in the middle of the dash this entire time".
- The card itself: "this is the factory 16gb hyundai branded sd card". Spares on hand: "i have microsd with adapters up to 64 maybe even a 128 gb lying around if needed".
- A second machine: "i have a linux computer that we can use if need be. it actually has an sd card slot on it unlike this one".
- Photos: "i got photos of all my versions and stuff". Not yet seen by any session. They go under `private/`.

- Photos of the screens arrived (five, now in `private/photos/`): Blue Link "not active", modem MEID, Wi-Fi settings with MAC, System Info storage and software versions. The developer on seeing them: "i think that actually might be the 8\"".
- It is the 8" unit. The software version begins `ST.DH.USA`, the standard-navigation naming in Hyundai's bulletin. Identifiers are in `private/ids.md`.

## What those facts change (a session's reading, not the developer's)

- Blue Link never activated: losing it costs nothing in daily use, and the subscription carve-out in the law note matters less. The telematics module is still inside the head unit.
- A micro SD has no lock tab. It must go in a full-size adapter with the adapter's tab locked before a PC reads it. See the checklist.
- The spare cards have two uses. One: the only card Hyundai's updater is ever pointed at (32 GB or larger, blank). Two: a place to try a copy of the factory card, though cards are reported to be tied to the unit by the card's own ID, so a copy may not be accepted (unverified). Before either, take a whole-card image of the factory 16 GB card, read-only, into `private/`: a file copy misses anything outside the visible files.
- The Linux machine is the better place to read the card. A built-in SD slot (the card shows up as `/dev/mmcblk0`, not `/dev/sdX`) can read the card's own ID, which a USB reader hides, and that ID is what a head unit would check a card against. Linux can also mark the device read-only and take a whole-card image with tools it already has. Steps, written 12-03 and not run:
  1. Lock the adapter's tab. Insert. If the desktop offers to open the card, decline.
  2. `lsblk` to find the device. The lines below assume `/dev/mmcblk0`; use what `lsblk` shows.
  3. `sudo blockdev --setro /dev/mmcblk0`
  4. `grep -H . /sys/block/mmcblk0/device/{cid,csd,name,manfid,oemid,serial,date}` and save the output. These are identifiers: keep them under `private/`.
  5. `sudo dd if=/dev/mmcblk0 of=genesis-sd.img bs=4M status=progress`
  6. `sha256sum genesis-sd.img` and `sudo fdisk -l genesis-sd.img` (the second shows every partition, hidden ones included).
  7. Eject, card back in the car. Move the image, the hash and the ID lines to `private/` here.
- To settle the screen size without a tape measure: measure the lit picture corner to corner (8" or 9.2"), or read the unit's model and version strings in the photos.

## At a glance (a session's drawing, 2026-12-04)

```mermaid
mindmap
  root((2016 Genesis sedan))
    The owner
      just crossed 100k miles
      drive it until the wheels fall off
    Options
      every feature but the 5.0 V8 and HUD
    Head unit
      8-inch standard navigation
      very laggy
      Blue Link never activated
    Map card
      factory 16 GB Hyundai micro SD
      in the middle of the dash
    Machines
      Windows box without an SD slot
      Linux box with a built-in SD slot
```

## Owner update (2026-12-29)

The owner downloaded the U.S. update again and has a 32 GB microSD with an SD adapter for testing. They want to work with the factory system and rule out a teardown or buying a spare bench unit. The priority is getting it working. A Birch Design Lab write-up can wait until there is a result.

## Owner update (2027-01-01)

> faster, more personal, and more enjoyable is the minimum viable solution/product here.

> the brown and green fit the leather, wood, stone, glass, nature, quiet luxury thing i'm into. i do like the ability to switch themes on a tap.

> then i want that level of polish applied everywhere. let's tackle the rest of the menus, media, climate, and carplay. if carplay requires usb, let's make bluetooth audio the default and let me swap the carplay button for media. i want it to remember that along with my theme, clock and favorites between starts.

## Owner update (2027-01-02)

> i want every interaction to feel instant and seamless from the moment i start the car, whether i'm using the touchscreen or the physical controls.

> i will say there's already some delays on the version i have now. the warning splash screen that i'd either like gone or completely customized, the manual clock spinning around to catch up to the current time, my phone to connect to bluetooth. there's realistically a 15-30 second warmup of the head unit on every single startup today

> i want my phone connected by the time i put it in drive.

> as long as the startup sequence, use of the screen, and any new features we build in are at least equivalent in time this is a massive win. trimming any time at all is great to me.

> ultralean, ultralightweight, ultrastylized, and as fast as we can get it

### Success criteria

> ultralean, ultralightweight, ultrastylized, and as fast as we can get it are my bar for success. anything short of that is a failure

### Finishes and lighting

> forest and walnut are great. emerald can go in the garbage. if we want to keep 3 we need something new and fitting. if we're only going with 2 then we need to crank up the stylization on the 2. also be cognizant there's essentially a light/dark mode. the map changes but i think everything else at least slightly adjusts as well

### Map and radio response

> let's keep going. get rid of that half second blackout when opening the full screen map and figure out why switching bands got slower. i want this thing to feel instantaneous.
