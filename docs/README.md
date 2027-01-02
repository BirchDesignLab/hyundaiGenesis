# Docs

Reading order. Newer wins where two files disagree; dated files are kept as written.

```mermaid
flowchart TD
    REPO["front page<br/>../README.md"] --> UNIT["the-unit.md<br/>living page"]
    UNIT --> TEAR["update-teardown"]
    UNIT --> LEAN["lean-e543-study"]
    UNIT --> USB["usb-and-recovery-evidence"]
    UNIT --- LOG["../LOG.md"]
    WWK["what-we-know"] --> UNIT
    RES["research"] -->|"checked by"| FIND["findings"]
    FIND -->|"superseded by"| UNIT
    CHECK["first-look-checklist"] -.->|"led to"| UNIT
    REF["reference/9.2-inch-unit"] -.->|"neighbour, not this car"| UNIT
    classDef cur fill:#2e7d32,stroke:#1b5e20,color:#fff
    classDef old fill:#757575,stroke:#424242,color:#fff
    class UNIT,LOG,WWK cur
    class RES,FIND,CHECK old
```

Green: current. Grey: partly superseded.

## Start here

| File | What it is | State |
|---|---|---|
| [studio.md](studio.md) | Build the offline map editor, inspect software and media, and verify experimental skins. | **Current** |
| [compatibility.md](compatibility.md) | Assess the E483 to E543 update on a replacement card and distinguish G45 startup from rendering edited skins. | **Current** |
| [renderer-emulation.md](renderer-emulation.md) | Run the E543 system skin reader on the PC and inspect the actual road colours returned from memory. | **Current** |
| [head-unit-vm.md](head-unit-vm.md) | Open the interactive E543 panel, navigate the factory menus and compare four G45 palettes. | **Current** |
| [birch-home.md](birch-home.md) | Try Cabin, pin Media or CarPlay, edit saved stations, preview the player and climate display, follow G45 and time Menu. Includes the earlier factory grid comparison. | **Current** |
| [map-features.md](map-features.md) | Decode roads, street names and areas, trace feature lookups and measure road contrast. | **Current** |
| [the-unit.md](the-unit.md) | Living page on the car's head unit: identity, every way in, the decision, what is not known. | **Current** |
| [../LOG.md](../LOG.md) | Every session, newest first: done, learned, next. | **Current** |
| [what-we-know.md](what-we-know.md) | The owner's facts about the car, in their words. Added to, never rewritten. | **Current** |

## Deep dives

| File | What it is |
|---|---|
| [update-teardown-2026-12-03.md](update-teardown-2026-12-03.md) | Hyundai's April 2025 update (E543), taken apart offline: layout, signing, boot, engineering mode, the card check, the setuid helper. |
| [lean-e543-study-2026-12-03.md](lean-e543-study-2026-12-03.md) | What a leaned-out, lightly customized E543 would take: the boot snapshot, app dependencies, how changes could be applied. |
| [usb-and-recovery-evidence-2026-12-03.md](usb-and-recovery-evidence-2026-12-03.md) | USB mount and filesystems, the "USB Copy" rows, recovery and the bootloader, public photos of E483 menus. |

## Where it started

| File | What it is | State |
|---|---|---|
| [research-2026-12-03.md](research-2026-12-03.md) | Starting notes, before the unit was identified. | Partly superseded |
| [findings-2026-12-03.md](findings-2026-12-03.md) | Second web pass checking those notes; Hyundai bulletin and service-manual facts. | Partly superseded |
| [first-look-checklist.md](first-look-checklist.md) | Read-only checklist for the first trip to the car with a laptop. | Partly superseded |

## Reference

| File | What it is |
|---|---|
| [reference/9.2-inch-unit.md](reference/9.2-inch-unit.md) | The 9.2" LG/MeeGo unit in the same car line. Not this car's; kept because its people are the nearest neighbours. |

## Grades

Each file states its own grades at the top. The common ones: **[C]** read off the car, **[P]** primary source, **[T]**/**[R]** read in the update package, **[V]** verified by computation, **[F]** forum claim, **[M]**/**[I]** inference.

Some files point into `private/`. That folder holds what came from the car or from Hyundai's files and is not published.
