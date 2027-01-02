# Genesis documentation

The [project overview](../README.md) covers the 2016 Genesis sedan with the 8-inch Mobis Standard Gen4. **E483** is the software in the car. **E543** is the downloaded release used on the PC. [PR #4](https://github.com/BirchDesignLab/hyundaiGenesis/pull/4) added Birch Home to the virtual board. The factory launcher remains the default.

## Start here

| Question | Where to look |
|---|---|
| What does the owner want to preserve or change? | [Owner’s notes](what-we-know.md) · [Project rules](../CLAUDE.md) |
| What runs in the car? | [Hardware and software](the-unit.md#identity-2026-12-03) · [What remains unknown](the-unit.md#not-known) · [Update compatibility](compatibility.md) |
| How do I run the system on a PC? | [Set up the E543 board](head-unit-vm.md#repeat-locally) · [Open the live panel](head-unit-vm.md#open-the-live-panel) · [Build Birch Home](birch-home.md#try-it) |
| What does Birch look like? | [Render both finishes with a JDK](../README.md#see-both-finishes) · [Compare day and night](birch-home.md#day-and-night) |
| What can I do in Birch? | [Choose a page during startup](birch-home.md#first-touch) · [Control audio on Map](birch-home.md#map-and-audio) · [Use the knob and wheel](birch-home.md#keys-and-motion) · [Try a call or source change](birch-home.md#try-an-interruption) |
| How fast is it? | [Full-screen map](birch-home.md#opening-the-full-map) · [Band changes](birch-home.md#faster-band-changes) · [Control timings](birch-home.md#control-timings) · [Boot schedules](birch-home.md#cold-start) · [Artwork size](birch-home.md#smaller-artwork) · [Repeat the test](birch-home.md#repeat-the-comparison) |
| How do the map tools fit together? | [Offline studio](studio.md) · [Roads, names and areas](map-features.md) · [ARM renderer](renderer-emulation.md) · [Four palettes in G45](head-unit-vm.md#four-palette-test) |
| What has been tested over time? | [Factory Home drive](head-unit-vm.md#long-drive-with-fm) · [Android restart and stall](head-unit-vm.md#traced-stock-failure) · [Session log](../LOG.md) |

## Reading the results

The [Birch comparison](birch-home.md#cold-start) times two service schedules on the same PC. The early dock, full Android control and first map preview are separate milestones. An earlier Bluetooth check still found the radio off. The [phone and climate preview](birch-home.md#try-an-interruption) uses simulated data. Physical reconnection, clock movement and vehicle startup remain unmeasured.

The [current findings](the-unit.md#current-work-2027-01-02) and [log](../LOG.md) supersede older conclusions where they differ. The dated studies below preserve the evidence available at the time.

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
