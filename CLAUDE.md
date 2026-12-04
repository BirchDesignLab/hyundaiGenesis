# hyundaiGenesis

Getting inside the head unit of a 2016 Hyundai Genesis sedan (DH) and putting something custom on the screen. Exploration, months long.

## Hard rules

- The car stays whole and drivable. **Nothing is written to the car, its head unit, or its map card without the owner's yes to that specific thing.** A general go-ahead does not count. This includes pairing, resets, updates, variant coding, and confirming any "update" prompt.
- Risky work happens on a spare unit on a bench.
- Hyundai's updater and the TSB update procedure erase the original map card. Never let either see it.
- Ask before spending money, downloading tools or firmware, or pushing.
- Anything taken from the car (card images, firmware, VIN photos, device addresses, access codes) goes in `private/`, which is gitignored. The repo goes public one day: no Hyundai/LG firmware, keys, or protection-breaking tools in it.

## The car's unit

8" standard navigation, Hyundai Mobis "Standard Gen4", Android 2.3.4, software `ST.DH.USA.E483` (factory 2015, never updated). Not the 9.2" LG/MeeGo unit. Details: `docs/the-unit.md`.

## Where things are

- `README.md`: public front page. Keep its status line, doors table and timeline current when findings change.
- `docs/the-unit.md`: living page on this car's unit. Start here.
- `docs/README.md`: docs reading order.

- `LOG.md`: running log, newest first. Add an entry every session.
- `docs/what-we-know.md`: the owner's facts, in their words. Add, do not rewrite.
- `docs/findings-*.md`: session findings, graded by source. Newer wins.
- `docs/research-2026-12-03.md`, `docs/first-look-checklist.md`: the starting notes; partly superseded.
- `scripts/`: any one-off script, committed.
- Machines: this Windows box has no SD slot; the owner's Linux box does.
