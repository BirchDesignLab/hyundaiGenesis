# Log

Newest first. One entry per session: what was done, what was learned, what is next.

## 2026-12-03

Done
- Repo made. `private/` gitignored. `CLAUDE.md` holds the hard rules.
- Second web pass against the starting notes. Written up in `docs/findings-2026-12-03.md`.
- Nothing touched on the car or the card. Nothing downloaded except public READMEs and NHTSA bulletin PDFs (read, not kept).

Learned
- The 9.2" unit (LG "DHAVN", MeeGo on an Intel Atom, SATA SSD inside) has been opened in public since mid-2026: root through the stock SD updater, public image builder and patches, Android Auto running on stock 2015-16 hardware.
- The 8" unit is Android (Mobis), has an official Android Auto / CarPlay update, and authenticates its map card.
- Which unit this car has is not known. No HUD points at the 8", against the notes' guess.
- Head unit connector pinouts are in the online service manual. Hidden-menu entry and PINs are posted.

Next
1. Owner: copy the version-screen photos into `private/photos/`; say whether there is a rotary knob on the console.
2. Identify the unit from those. Everything forks there.
3. On the Linux machine: image the map card read-only with its CID (steps in `docs/what-we-know.md`). Card goes back in the car after.
4. Read swap-thread pages 4-15 (teardown photos, earlier GitHub link) and the three variant-coding TSBs.

Buy list (nothing bought; waits on step 2)
- Either unit: nothing needed for the card image.
- If 9.2": USB-to-SATA adapter (~$10) and a 2.5" SATA SSD, 128-256 GB (~$25-40). Purpose: read-only image of the unit's SSD as the backup, then a clone on a fresh SSD as the likely lag fix. Needs the unit out of the dash: trim tools (~$10) and the owner's yes.
- If 9.2" and going further: a used DH 9.2" unit for the bench. Price not checked.
- If 8": nothing yet. Compare S/W VER with `ST.DH.USA.E509.160420` first.
- CAN adapter: demoted. Only when a question needs it.
