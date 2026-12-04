# The first look: a read-only checklist

Copied here from `C:\git\futureResearch\briefs\09-head-unit-first-look.md` on 12-03-26. This is the live copy from now on; change it here.

Written 12-03-26 for the developer's first trip to the car with a laptop. Their words that day: "yes the car thing is involved but i love the vehicle and want to drive it until the wheels fall off. i just crossed 100k miles in it. i can go take my laptop to the car and plug up to it later to see what we can find".

So idea 82 is not a "later" one. This first look needs no purchase and changes nothing in the car. It is a session's checklist, not checked against the car; steps marked (unverified) rest on owner posts or general Hyundai practice. Revised the same day after an adversarial review (Opus) found four faults in the first version: the order of steps, the USB line, the Bluetooth step, and the update download.

## The one rule

Read, never write. Nothing on this list sends anything to the car or changes a file the car reads. Do not run an update, do not reset anything, do not format a card, do not pair anything.

## What a laptop alone can and cannot do

- **Do not connect the laptop to the car's USB port.** Both are hosts. A cable with the same plug on both ends joins two 5 V supplies and can damage a port.
- **Cannot** read the car's buses; that needs an adapter (below).
- **Can:** read the map card, read the screens, and pull apart Hyundai's own update download at home.

## At the car, about 30 minutes. Radio on first, card last.

```mermaid
flowchart TB
    R["radio on"] --> U1["1 · which unit"] --> U2["2 · version screen"] --> U3["3 · Bluetooth name<br/>no pairing"]
    U3 --> U4["4 · Wi-Fi offered?"] --> U5["5 · ports and labels"] --> U6["6 · hidden menus<br/>look only"]
    U6 --> OFF["ignition off<br/>door open, wait a minute"] --> U7["7 · map card out, last"]
```

1. **Which unit.** Measure or photograph the screen: 8" or 9.2". Note whether there is a control knob on the console (the 9.2" has one, per owner posts) and whether Android Auto or CarPlay is already there.
2. **The version screen.** Setup, then System Info (wording may differ). Photograph every line: software version, firmware version, map version, any model code. Hyundai's bulletin names the 8" unit's update `ST.DH.USA.E509.160420`; a string of that shape is what every later search hangs on.
3. **Bluetooth, without pairing.** Pairing writes an entry into the radio, so do not pair. With the radio discoverable, read its name and address from a scanner app on a phone (Windows does not show the address of a device it has not paired with). The first half of the address names whoever registered that block, usually the maker of the unit or its radio module.
4. **Wi-Fi.** See whether the unit offers any Wi-Fi setting at all. Note yes or no.
5. **Ports and labels.** Photograph every USB and AUX port, and any label visible without taking trim off. Do not pull the unit yet.
6. **Hidden menus.** Hyundai units of this age have a dealer or engineering screen reached by a touch pattern on the setup screen (unverified for this car; no code was found for it). Look, photograph, change nothing. If a screen offers "update", "reset" or "variant coding", leave it.
7. **The map card, last.** Hyundai warns that pulling the card while the system runs can damage the card or the system.
   - Ignition off. Open the driver's door so the radio shuts down. Wait a minute.
   - Take the card out. On this car it is a micro SD in the middle of the dash (the developer found it 12-03).
   - **A micro SD has no lock tab.** Windows can write a hidden folder to an unlocked card as soon as it mounts. Put the card in a micro-to-full-size SD adapter and slide the adapter's tab to locked before it goes in the laptop. The reader enforces the lock, not the card, so check it took, right after inserting and before opening the drive:

     ```powershell
     Get-Disk | Where-Object BusType -in 'SD','USB','MMC' | Select-Object Number, FriendlyName, Size, IsReadOnly
     ```
     `IsReadOnly` should say True. If it says False, do not browse the card: eject it and try another reader or adapter.
   - If Windows offers to "Scan and fix" the card, say no.
   - List it (use the card's drive letter for `E:`). It goes in the project's own folder, `C:\git\hyundaiGenesis\private\`, which must be gitignored before that folder is ever pushed:

     ```powershell
     New-Item -ItemType Directory -Force C:\git\hyundaiGenesis\private | Out-Null; Get-ChildItem E:\ -Recurse -Force | Select-Object FullName, Length, LastWriteTime | Export-Csv C:\git\hyundaiGenesis\private\sd-tree.csv -NoTypeInformation
     ```
   - Copy it whole to the laptop, under that same `private\` folder. Map data is licensed; it stays private. The copy is a reference, not a working backup: these cards are reported to be tied to the unit.
   - Take the card out of the adapter and put it back in the car before starting it. Navigation can be lost without the car's own card.

```mermaid
flowchart TD
    A["micro SD into a full-size adapter"] --> B["slide the adapter tab to locked"]
    B --> CC["insert in the laptop"]
    CC --> D{"Get-Disk says<br/>IsReadOnly True?"}
    D -->|no| E["eject · try another reader"]
    D -->|yes| FF["list it, then copy it whole<br/>into private"]
    FF --> G["card back in the car<br/>before starting it"]
```

As it happened, the card was imaged on the Linux box instead, read-only with its CID (see `../LOG.md`, 2026-12-03).

## At home

8. **Hyundai's own update, and a warning.** The official Navigation Updater (update.hyundai.com) lists updates by model and year. Whether the 2016 Genesis is listed could not be confirmed, nor whether the file is encrypted. **Never let the updater see the car's card.** Hyundai's process for this car (bulletin 20-BE-008H) wants the car's original card in the PC, unlocked, and its steps include deleting everything on it. For this look, point the updater only at a blank spare card or a USB stick, and stop if it will not go on without the original. The download is the developer's own to make; a session can then read it.
9. **Bring back to a session in `C:\git\hyundaiGenesis`** (this folder)**:** the photos, `sd-tree.csv`, the Bluetooth name and address, and the update download if there is one. From those a session can say what the unit runs, and whether a spare unit on the bench is worth its price.

## What to buy, only after the first look

Nothing yet. The first purchase would be a CAN adapter to listen at the radio's connector (about $30 to $60 for an open one such as a CANable). Three cautions for that trip, so they are not lost:

- The adapter must be in listen-only (silent) mode. A listener at the wrong speed that is allowed to talk puts error frames on the bus, and the speed of this bus is not known.
- No ready-made tap harness for this car's radio connector was found, so that is part of the work.
- The plug under the dash (OBD) most likely carries the driving-side bus, not the radio's (unverified). On many Hyundais the steering wheel buttons are not on a bus at all but a resistor ladder.

Which adapter depends on the unit found in step 1, so it waits.

## Not on this list, on purpose

- Any write to the head unit, the card or the car, pairing included.
- Pulling the unit out. That is a later trip, with trim tools and the connector diagram in hand.
- Anything while driving.

## Source for the bulletin

TSB 20-BE-008H: https://static.nhtsa.gov/odi/tsbs/2020/MC-10177130-0001.pdf (read by the reviewer, not re-opened by the session).
