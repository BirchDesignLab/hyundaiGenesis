# Reading a Gen4 map style

**Scope · 2026-12-30** — We decoded the keys in the four U.S. 7200 skins and compared them with graphics functions in the extracted E543 system. The renderer in that system copy predates the G45 navigation download. The car is still on E483. This work establishes how the older code uses particular keys and where the same keys occur in the current files. We have no runtime trace from either car build.

Each current skin has **1,271 feature families, 1,376 keys and 1,509 style records**. A family can have several variants for different draw levels. One variant can reference multiple slots. The [Feature guide](studio.md#explore-features) gives every family a row and provides the relevant function name for each identified lookup.

| Evidence | Families | Interpretation |
|---|---:|---|
| E543 lookup | 101 | A specific renderer call, input classification or controller table identifies the code. A reference can describe a fallback or just one slot. |
| Palette | 11 | Colours match a set of blue or green candidate keys across the three [menu previews](the-unit.md#map-colour-and-illumination). Several keys share identical colours. |
| Type only | 1,159 | We know the table, e.g. text or symbols. The individual feature remains unresolved. |

The [dictionary](../scripts/gen4lab/features.py) records the static research. Building the studio decodes the supplied skins and attaches these annotations. It does not run a decompiler, execute the renderer or establish which regional controller runs in a vehicle.

## How the lookup works

The on-disk key starts with a two-byte reference count, a 28-byte body and that many global style IDs. Offsets below are relative to the start of the body. Integers are little endian.

| Offset | Field | Check |
|---|---|---|
| +0 | Variant number | Starts at 1, consecutive in each family |
| +1 | Table type | Agrees with the header's key counts |
| +2–3 | Feature code | Unsigned. The type is part of its identity. |
| +4–5 | Reference count | Matches the count just before the body |
| +20, +21 | First and last draw level | Both inclusive. Ranges in a family are disjoint. |

In E543, `CM3DStyle::LoadKeyStyleList` copies the level bytes to offsets 14 and 15 in a runtime key. `GetKeyObjByID` combines the feature code, table type and variant into a 32-bit lookup value. It first checks a cached match, then searches in variant order. A missing next variant leads to a lookup of variant 1. Other code can still hide the feature. The studio models the complete, consecutive families observed in this pack. Its guide displays the file's full 0–21 range. The map sample covers 1–17. Neither control predicts real-world distances or which levels a particular unit exposes.

All four files have the same set of type, feature and variant numbers. Fifteen keys have different level ranges or reference counts in at least one skin. The editor resolves by feature separately for each theme and still requires an exact 28-byte body, count and slot for its **Same key** shortcuts.

## Roads

The E543 `CM3DBgRoad::Add` call goes through the North American controller's `DetermineRoadClass` method before the type 2 lookup. The classifier `IsRoad` also maps block inputs 0x17–0x1E to class numbers 0–7. This is evidence about the inputs to a drawing path. It cannot assign a local street or freeway label to a given key. The hero street in our synthetic town is deliberately assigned class 8 to demonstrate its three variants.

| Incoming class on this path | Type / feature | Global style IDs and declared draw levels |
|---|---|---|
| 0 | `2/0000` | #708 at 1–17 |
| 1 | `2/0001` | #709 at 1–17 |
| 2 | `2/0002` | Day #710 at 14–16, #711 at 17. Night #710 at 14, #711 at 15–17. |
| 3 | `2/0003` | #712 at 1–17 |
| 4, 5, 6 | `2/0005` | #716 at 1–12, #715 at 13–17 |
| 7, 8 | `2/0008` | #723 at 1–5, #722 at 6–12, #721 at 13–17 |

`DrawRoad` selects pass 0 and `DrawRoadShadow` selects pass 1. In the untextured polygon path, `DrawRoadPolygon_Obj` reads the road pen at +4 and the shadow at +16. The fourth byte of each field is alpha. `GetPenfThick` reads the float at +8. The shadow calculation also uses the float at +20, along with view and scale data. The studio draws a simplified outline and uses its own widths. The road preset leaves both floats and all alpha bytes intact.

The preset changes 10 pen and 8 shadow fields per file. It leaves the shadows on #708 and #709 alone. The night skin’s #709 shadow is opaque. The other seven shadows on those two IDs across the four skins are transparent. The preset skips the extra records for classes 4, 6 and 7 and keeps special keys 0009, 000A, 13D0 and CCCC untouched. Other drawing paths could still use those records.

## Roads from the download

The [reader](../scripts/gen4lab/roads.py) takes four neighbouring tiles from the existing map. It runs locally after full input verification. The current release has a 4,096 by 4,096 grid at map data level 7. This data level and the style draw levels in the preceding table serve different purposes.

| Stage | What the reader checks |
|---|---|
| Locate | Use the bounds of `VIT_NA.hafp`. Longitude advances 1/32 degree per column and latitude 1/48 degree per row. The block, section and page directories lead to a record in one of eight parts. |
| Expand | Read one length-prefixed zlib stream per tile. Require an exact end and decoded byte count, with a 4 MiB limit per tile. Empty parcels can lack a road frame. |
| Classify | Follow the road frame pointer at byte 7. Read the number of display classes from bits 10–13 of the frame header. Skip optional entries, then read each class offset and 13-bit path count. |
| Decode | The first 32 bits of a path contain its word length in bits 14–29. The low 15 bits at +4 count vertices. The word offset at +6 locates three-byte pairs of 12-bit X and Y. Each axis runs from 0 to 4,000. |
| Check | Enforce the group boundaries. In the observed records the final six bytes bound the **last segment**. Check this independently for every line. Compare the sets of vertex positions on each shared edge. Retain unmatched positions without connecting them. |

Flat grid coordinates, directory layout and final-segment bounds were inferred from this pack. The E543 system copy of `libiEngine2.so` independently explains the road frame, display-class index, lengths, counts and vertex offset. Useful reference points in the private listing are `ParcelGetRoadFrame` at 0x2FC588, `ROADDISTHEADER_DISPCLSMANRECPTR` at 0x2FD228, and `CRoadUnit` methods Next at 0x2F7D5C, GetClass at 0x2F7DF0, GetCount at 0x2F7DF4, Reset at 0x2F7F7C and pGetPts at 0x2F8080.

The default Chicago window contains **3,194 paths and 23,936 vertices**. There were 125 distinct shared edge positions and zero unmatched positions. That is a check of geometric continuity. It says nothing about permitted turns, grade separation, lane connections or routing. Other areas can have one-sided vertices. The panel reports both counts.

The [desktop view](../scripts/gen4lab/map.js) draws north up with a local cosine correction for longitude. It uses the stored display classes as inputs to the E543 controller mapping. For example, class 7 in the interchange uses key 0008. The G45 runtime handoff is unobserved. Widths in this view use +8 as CSS pixels and add +20 to estimate the outer stroke width. The synthetic town uses its own widths. The 800 × 480 canvas rasterizes the same roads without the editor overlays. Neither view simulates the vehicle camera or display.

## Street names and areas

The [road reader](../scripts/gen4lab/roads.py) also follows the first name pointer on each named road record. In the Chicago sample **1,008 of 3,194 paths** have a display name. The 304 different strings form 383 name and class pairs. The finder groups by both fields. It never infers connectivity from a shared name.

| Example in the four Chicago tiles | Paths with this name and class | Stored class | E543 key in the preview |
|---|---:|---:|---|
| Lakefront Trl | 5 | 2 | `2/0002` |
| E Wacker Dr | 1 | 3 | `2/0003` |
| E Wacker Dr | 8 | 4 | `2/0005` |
| S DuSable Lake Shore Dr | 10 | 6 | `2/0005` |
| Eisenhower Expy | 6 | 7 | `2/0008` |

These are examples from one sample. A road can change class along its length. The new evidence identifies real inputs without resolving the newer engine's choice of key. Label layout uses long segments and nearly straight runs from a single path. The desktop chooses the type 7 road name key `2100`, its first RGB field for text and its third for a halo. The placement, collision rules, font and halo are approximations.

The string directory follows the optional parcel headers. The name pointer in each multi-link record follows optional attributes, an optional link ID and the list of route numbers. The length of the first display string is in bytes. The reader handles the observed single-byte English, Spanish and French tags 2, 47 and 52 using Windows-1252. Unsupported tags and unreadable text stay unlabelled. No pronunciations or alternate names enter the page.

The [area reader](../scripts/gen4lab/areas.py) follows the low 24 bits of the word pointer at +4. A parcel can have a single sector or a directory of 25. Each class has groups with separate vertex pools. Type 2 groups include triangle indices. A graphic record gives its own length in words, a point range, a triangle range for polygons and a feature code. The reader checks group boundaries, point and triangle totals and every triangle's indices. The desktop fills the outlines and omits line-only groups and any polygon without a matching style. It does not reconstruct 3D meshes or use a routing graph.

The four tiles contain **2,444 polygons with 21,287 vertices**. All 43 class and code combinations have a corresponding key in every skin. The desktop treats class `21` (hex) as building footprints (2,352), `22` as water (46) and the other classes as land (46). Building codes use type 0. The other polygons use type 1, including water. The separate type 12 water surface in the synthetic town is a different rendering path.

| Point inside a decoded polygon | Latitude, longitude | Class (hex) | Desktop key |
|---|---|---|---|
| Chicago River | 41.8873, −87.632 | 22 | `1/6110` |
| Grant Park area | 41.878, −87.620 | 12 | `1/7130` |
| Lake Michigan | 41.885, −87.611 | 22 | `1/6210` |

Point containment and the skin colours support these assignments. They do not establish universal land-use categories or the renderer's surface order. The feature guide keeps its original evidence grades.

In the private E543 `libiEngine2.so` listing, check `ParcelGetBackgroundFrame` (0x2FC5A8), `CBgUnit::Reset` (0x2FB980), `Next` (0x2FB838), `pGetObj` (0x2FBC3C) and `GRAPHICDATA_TYPE` (0x300AB4). For the name path see `MAINMAPDISTHEADER_TEXTPTR` (0x2FC538), `ParcelGetStringData` (0x2FC720), `MULTILINKHEADER_NAMEOFFSETPTR` (0x2FDF08) and `MULTILINKHEADER_NAMEOFFSET` (0x2FE030).

## Cost on the unit

An independent read-back of the road experiment found precisely 54 differing bytes per 105,654-byte skin. All were RGB bytes inside the 18 requested type 2 fields. Record counts, alpha, widths, textures and all other bytes stayed identical. Each edited file reversed exactly. The changed files all have different CRC32 values from the stock manifest.

The proposed change adds no code, geometry, texture, layer or drawing pass to the head unit. If the stock engine loads these colours, similar rendering cost is a reasonable expectation. The offline checks cannot measure frame time, memory use or startup latency on a vehicle. They also cannot establish whether the updated software will accept changed files or which files it will open.

## Other useful lookups

| Role in the reference code | Type / feature | Current records | Evidence |
|---|---|---|---|
| Clear colour | `1/0999` | #372 | `PreDraw` calls `GetClearColor`. The original demo associated this blue field with water. |
| Background | `1/1411` | #374–379 | `DrawBaseMap` calls `GetBlockBGcode`. 1410 is an alternate branch. |
| Water | `12/6110`, `12/6120` | #1507–1508 | `CM3DBgWater::Add` requests both. `Draw_Class` reads the colour of 6110 in the untextured path. Type 1 contains the same two numbers in a different table. |
| Building fallback and roof | `0/2110`, `0/2111` | #20–21 | `SetPatBldkey` and `SetRoofBgData` distinguish the two. |
| Default label and road name | `7/0001`, `7/2100` | #1359, #1445 | `GetDefaultFontStyle` and the road-name managers' `GetFontStyle`. |
| Traffic | `5/0000`–`0005` | #1267–1325 | Regular traffic requests groups 1–4. Both TMC initializers set six entries and their reset loops start at 0. No speed thresholds recovered. |
| Forward route | `9/0010`–`0013` | #1450–1477 | `SetRouteStyle` assigns slots 0 and 1. The forward path uses either slot according to a flag. The studio uses 0011, slot 1. |
| Passed route | `9/0014` | #1478, slot 0 | Normal passed-segment branch of `GetColorByType`. An alternate condition uses 0102. |
| Route arrow | `9/0019` | #1493 | `CRouteArrow::MakeSetting`. |
| Start and destination | `4/0100`, `4/0102` | #810, #815 | `DrawStartSymbol` and `DrawGoalSymbol`. Texture use can limit the effect of an RGB edit. |

## Measuring road visibility offline

The [road experiment](../scripts/gen4lab/scene.py) compares the original and compiled RGB fields. For each pen whose declared range includes a draw level from 1 to 17, it resolves the North American background key 1411 at that level. For 1–4 the background uses the variant 1 fallback. Channel values are converted from sRGB to linear light and weighted 0.2126, 0.7152 and 0.0722. The ratio is (lighter luminance + 0.05) / (darker luminance + 0.05).

| Skin | Minimum stock | Minimum road preset | Higher contrast |
|---|---:|---:|---:|
| Simple White | 1.47∶1 | 3.32∶1 | 89 / 89 |
| Simple Night | 1.29∶1 | 3.99∶1 | 89 / 89 |
| Simple Brown | 1.40∶1 | 3.01∶1 | 89 / 89 |
| Smart Brown | 1.24∶1 | 3.32∶1 | 89 / 89 |

These 356 comparisons reuse the same 40 pen records across levels. The ratios describe two opaque colour fields. They exclude antialiasing, texture, actual surrounding land uses, screen behaviour, shadows and line width. Actual visibility and guidance legibility remain unmeasured.

## Contrast at panel resolution

The **Measure road contrast** button compares the visible road pens with the land, water, buildings or plain background underneath. For each palette the browser draws the full 800 × 480 view and a second copy without roads or labels. A fifth pass draws white road pens over black with black shadows and text. Only white mask pixels with opaque backgrounds in both copies enter the comparison. That excludes label and shadow pixels and most antialiased edges. A crossing is compared with the ground beneath all the roads there. Each sample uses the same sRGB calculation as the field comparison above.

| Chicago interchange, level 14, reset zoom | Pen pixels | Stock median | Road preset median |
|---|---:|---:|---:|
| Simple White | 24,220 | 1.49∶1 | 4.42∶1 |
| Simple Night | 21,705 | 1.70∶1 | 8.23∶1 |
| Simple Brown | 24,220 | 1.54∶1 | 4.55∶1 |
| Smart Brown | 24,220 | 1.47∶1 | 4.20∶1 |

On 2026-12-30 the [browser survey](../tests/preview_survey.js) measured eight centres, four themes, three zooms and six draw levels. The median rose in **576 of 576 views**. A negative control set the Simple White class 7 pen to the background colour at the interchange. Contrast declined at 7,899 sampled pixels. Undo restored the original result.

To reproduce the survey, use a fresh [road build](studio.md#compare-real-roads) with all context layers on. Evaluate the test file as a function in that page using a browser test runner. It checks the preset, exercises the controls, returns the per-view results and checks the recipe again. Use the three default Chicago views, then one `--location` build per row below. The zooms are reset, two clicks out and two clicks in. Draw levels are 5, 6, 13, 14, 15 and 17.

| Additional centre | Latitude, longitude | Road paths | Areas drawn | Distinct names |
|---|---|---:|---:|---:|
| Manhattan | 40.750, −73.9855 | 1,889 | 7,640 | 393 |
| Seattle | 47.607, −122.336 | 2,383 | 2,151 | 263 |
| Montréal | 45.510, −73.560 | 2,803 | 4,941 | 494 |
| Mexico City | 19.430, −99.130 | 3,644 | 9,122 | 1,223 |
| Wisconsin | 44.080, −89.286 | 281 | 4 | 95 |

Montréal had two unmatched road edge positions. All other samples had zero. The views overlap and reuse styles. Pixel counts can vary with the viewport, text metrics and rasterizer. These measurements describe the desktop drawing. They cannot measure driver legibility, vehicle performance or acceptance of a modified file.

## Rechecking the sources

The [key reader](../scripts/gen4lab/features.py) and [studio build](studio.md) use Python alone. For a manual review with the existing private E543 extraction, the two graphics libraries are `system/lib/libredEngine3D.so` and `system/lib/libredRelay_2.so`. The private headless Ghidra listings use image base 0x10000. These locations identify functions in that extraction only.

| Library | Reference functions and addresses |
|---|---|
| Renderer | LoadKeyStyleList 0xF859C, GetKeyObjByID 0xF7F9C, GetKeyObjByKey 0xF8058 |
| Renderer | Road Add 0xC73B8, DrawRoad 0xE251C, DrawRoadShadow 0xE2594, DrawRoadPolygon_Obj 0xC6B08 |
| Renderer | DrawBaseMap 0xE185C, PreDraw 0x6D704, water Draw_Class 0xCCAAC, roof SetRoofBgData 0xBEE30 |
| Renderer | GetRouteStyleKey 0x8DEDC, SetRouteStyle 0x8F284, GetColorByType 0x8DDBC, route arrow MakeSetting 0x91360 |
| Relay | North American DetermineRoadClass 0x2CD9C, IsRoad 0x2CB9C, GetBlockBGcode 0x2CB88, GetNameStyleKey 0x2C83C, GetTrafficTypeCnt 0x2C7CC |
| Relay | Inherited GetClearColor 0x2A1E8. North American virtual method offsets from the address point include 0xAC for road class, 0x26C for clear colour and 0x2C0 for background. |

The factory card copy of the relay has a different virtual table. These offsets do not transfer to it. The reference results also cannot establish how the later G45 renderer selects or caches files.
