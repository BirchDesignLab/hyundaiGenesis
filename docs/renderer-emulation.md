# Running the E543 skin reader on a PC

**2026-12-30 · All four stock and all four edited 7200 skins loaded in the E543 system renderer under ARM emulation.** Every expected road pen change appeared in the style objects selected by that code. [V]

The downloaded card has a newer, separately packaged G45 runtime. We exercised the older executable inside the E543 system image. The [startup trace](compatibility.md#where-the-g45-evidence-ends) explains why the two builds matter. Nothing here shows whether the running G45 application will select or accept altered files.

## What ran

| Component | Treatment |
|---|---|
| `system/lib/libredEngine3D.so` | Ghidra emulated original ARM instructions from the 1,572,528-byte system library. The input came from the stock system image in `update/system/update.zip`. |
| Current maps | The actual four 7200 styles, their road-only experimental counterparts and the shared texture file from the release with navigation version `STD4.NAM.HMC.260811.e7025f2`. |
| Application environment | We supplied a fresh address space, a single thread, the requested filename, a virtual read-only filesystem and controlled draw levels. Allocators, a key sort, mutex initialization and basic C library services were modelled. |
| `BIN/G45/libredEngine3D.enc` | The separate 1,642,160-byte packaged component stayed untouched. Its size includes packaging. No comparison of executable contents is implied. |
| Outside this run | Android startup, Hyundai's navigation loader, SD acceptance, automatic palette selection, retained caches, texture decoding, GPU drawing and vehicle services. |

The PC already had Ghidra 12.2, PyGhidra 3.2 and a JDK. The [machine](../scripts/gen4lab/arm_style.py) uses Ghidra's `PcodeEmulator`. Guest code can request reads from an in-memory skin and texture file. A path from the guest never becomes a host filesystem path. No library is executed directly by Windows.

Google's [Desktop Head Unit](https://developer.android.com/training/cars/testing/dhu) tests Android Auto apps connected to a phone. It cannot supply this Genesis's built-in navigation runtime.

## What passed

For the previously staged road experiment `e192891167fa6782`, the [test runner](../scripts/gen4lab/renderer.py) ran eight independent positive cases and a missing-file control.

| Skin | Verified keys / styles per file | Changed bytes in memory | Changed pens | Changed shadows | Road key `2/0008` at level 14 |
|---|---:|---:|---:|---:|---|
| Simple White | 1,376 / 1,509 | 54 | 89 / 89 | 55 / 89 | `#C3C2BB` → `#BB5319` |
| Simple Night | 1,376 / 1,509 | 54 | 89 / 89 | 55 / 89 | `#2A3848` → `#EFB062` |
| Simple Brown | 1,376 / 1,509 | 54 | 89 / 89 | 55 / 89 | `#B0ABB0` → `#9D3F11` |
| Smart Brown | 1,376 / 1,509 | 54 | 89 / 89 | 55 / 89 | `#D3D0CE` → `#6A230B` |

The six road keys were 0000, 0001, 0002, 0003, 0005 and 0008. We set the variant search limit to 18 and supplied levels 1–17. Key 0002 has matching variants only at levels 14–17. That leaves 89 in-range queries per file across ten road styles. The preset leaves shadows alone for keys 0000 and 0001, accounting for the 34 unchanged shadow queries per skin. These queries repeatedly select the same styles at different levels. They do not represent 356 different styles or road segments.

### Evidence from native memory

1. `CheckThemeFile` read a 608-byte header and closed the file. A missing file produced zero from both the header check and a direct call to `LoadKeyStyleList`. [V]
2. `LoadTheme` reopened and consumed the full 105,654-byte skin. The wrapper can return 1 even when its reader fails. The test separately checked the stored reader result at object offset `0xA76`, file consumption and the populated tables. [T][V]
3. The renderer built the path to `VIT_NA_STD4_THEME_IMAGE_7200.bin` and opened it. Its texture object held an exact copy of all 630 directory entries. The loader read 40,336 bytes from the 25,940,953-byte file. The remaining texture payloads were outside the test. [V]
4. The test compared each native key's type and code, range and linked object pointers with the original skin. It then checked the bytes behind all 1,509 style objects. Each pair's changed offsets agreed exactly with the independently rebuilt edit receipt. [V]
5. `GetKeyObjByKey` and `GetFirstStyleObj` selected objects at each tested level. The report reads pen RGB at +4 and shadow RGB at +16 from the selected road payload. Every returned value was cross-checked against the corresponding input record. [V]

We passed a null optional model path to the earlier reader. It produced the fallback name `VIT_KOR_3D_MODEL_SYM.hafmma` in a separate model field. The only files opened in a positive case were the selected skin twice and the shared image library once. No 3D model was loaded. Do not infer full map compatibility from these results.

## Repeat locally

Run from the repository root. Use the stock download with a [previously staged road experiment](studio.md#compare-real-roads) and the Python environment that already contains PyGhidra. These PowerShell paths match the lab PC. Replace `UPDATE` with the local download folder.

```powershell
$env:JAVA_HOME = 'C:\git\ghidra\jdk-25.0.5.1+2'
$env:GHIDRA_INSTALL_DIR = 'C:\git\ghidra\ghidra_12.2_PUBLIC'
& 'C:\git\ghidra\venv\Scripts\python.exe' -I -u scripts/gen4_emu.py "UPDATE" --reference private/firmware/nau-copy/2014_16_Genesis_8_in_touch_USA.ver --recipe private/gen4/experiments/e192891167fa6782/recipe.json --save
```

The run checks the referenced archive and selected inputs against the manifest, compares the target properties and app with the known E543 layout, and reconstructs the experiment in memory before use. It uses release-specific file positions verified against a separate ext4 extraction. The [full download check](compatibility.md#reproduce-the-read-only-checks) covers every payload.

With `--save` the runner leaves a new private JSON measurement file and a companion HTML report. Open the latter, choose a key and draw level, then switch between Pen and Shadow. The swatches display measured RGB values. The [offline map studio](studio.md) remains a separate desktop approximation of the visual scene.

## What would establish G45 behaviour

**Follow-up.** The [Android VM](head-unit-vm.md) subsequently reached the actual G45 loader. The stock and edited disk traces both stopped short of reading any of the four skins.

A conclusive PC test needs the matching G45 software running through its normal loading path in a supported environment. A vendor test build with known provenance or a matched observation from that exact release could also supply new evidence. A stock screenshot alone cannot prove acceptance of edits. The four modified files still differ from their stock manifest entries. Keep the official update and experiments separate.
