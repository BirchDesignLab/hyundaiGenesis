# E483, a new SD card and the G45 skins

**2016 U.S. Genesis DH, 8-inch non-DIS · 2026-12-30**

I would expect the official E543 package on a new, full-size 32 GB SD card to work. I would only take that update if its stock features are worth keeping. Getting the custom road colours remains an experiment. Hyundai [rules out a software downgrade](https://owners.hyundaiusa.com/us/en/resources/technology-and-navigation/frequently-asked-questions-about-your-vehicles-map-update) and the factory card image only backs up the card.

| Question | Best answer today | What would settle it |
|---|---|---|
| Did we get the right update? | **Yes.** The public model, internal target, software and map agree. [P][T][V] | All 680 payloads matched the earlier manifest. |
| Will factory E483 recognize and install it directly? | **Likely.** No documented E509 prerequisite found. The installer running on this car has not been examined. [P][F][M] | Hyundai confirmation for this starting version, or an observed E483 → E543 installation. An update offer alone only establishes recognition. |
| Will navigation work on the replacement card afterwards? | **Likely on the recommended media with the stock files.** [P][F][M] | E543 and current maps reported on System Info, followed by working map display and route calculation after a normal restart. |
| Will E543 select G45? | **Yes in the PC VM.** The app used the G45 version path and Dalvik added all five requested libraries in a stock run. [T][V] | The physical unit's running navigation version would confirm what started there. |
| Can the older system renderer load our edits? | **Yes in [ARM emulation](renderer-emulation.md).** The reader loaded all eight test files and the texture directory. [V] | All 356 paired road pen lookups returned the expected changes. |
| Will G45 render our four edited files? | **Visual result unverified.** The [Android VM](head-unit-vm.md) fetched all of SIMPLEWHITE on both inputs, including every changed byte on the edited one. No reads of the other three skins were measured. [V] | Matching stock and edited captures of the same roads on that G45 release, or a supported runtime trace of the selected data and resulting draw. |

Grades follow the [project key](../README.md#reading-this-repo). None of these checks changed a card or the vehicle.

## Why the stock update looks viable

- The vehicle's System Info photo shows `ST.DH.USA.E483.150924`, navigation `ST4.NAM.HMC.150612.74634` and map `NAM.08.47.44.552.004.1`. [C] The [U.S. catalog](https://update.hyundai.com/US/EN/updateNoticeView/software-version) lists the 2014–16 Genesis 8-inch touchscreen as `DHAS.S4AMC.US`, software `ST.DH.USA.E543.250408` and map `NAM.19.47.47.461.001.3`. [P]
- The updater log records a selection by model. Its old software and map fields were blank. This download was never a test of an E483-specific lookup. The selected model, target software and package number 635 agree with the local manifest. [V]
- The stock system image gives that same vehicle code, product `st_dh_na` and manufacturer Hyundai. Its public build uses `USA` and its internal description uses `NA`. The latter matches `update.ini`, `version.ini` and `version.000`. The installer includes complete system and recovery images. I found no source-build prerequisite in those metadata files or the included install script. These are destination files. E483 makes the initial decision. [T][V]
- The car reports main controller `5147.150625` and subcontroller `1046.150413`. The package lists `2121.210825` and `1049.190416` respectively and enables main, sub and monitor updates. Those labels alone cannot establish which components the old installer would apply. This is a firmware change even if the immediate goal is newer maps. [C][T]
- [Hyundai's U.S. FAQ](https://owners.hyundaiusa.com/us/en/resources/technology-and-navigation/frequently-asked-questions-about-your-vehicles-map-update) describes eligibility across multiple map releases. A [2015 DH owner](https://genesisowners.com/genesis-forum/threads/hello-i-found-this-site-while-researching-a-software-upgrade-for-my-2015-g80.41484/) reported E443 → E540, with no intermediate installation described. Their later comments conflict on card size. A [separate 8-inch owner](https://genesisowners.com/genesis-forum/threads/software-update.40015/page-4) reports success with a new 32 GB card. Neither report documents this exact version pair. [P][F]

### Media and the earlier authentication error

[Hyundai 20-BE-010H](https://static.nhtsa.gov/odi/tsbs/2020/MC-10180990-0001.pdf) permits aftermarket media. The [Gen4 guide](https://update.hyundai.com/US/EN/updateGuide/wZZR9v?pfmCd=PFM14) and that bulletin point to **full-size 32 GB SDHC, FAT32, Class 10, UHS-I**. Both advise against a microSD adapter. Reserve the spare adapter for computer checks. The download is 24,938,755,386 bytes including its manifest. Its largest file is 1,887,436,800 bytes. The factory 16 GB card cannot hold it. Keep that card untouched. [P][V]

The December 4 clone ran the old navigation data on different media and produced “Failed to authenticate navigation”. The original worked again. [C] In Hyundai's earlier [20-BE-008H, page 7](https://static.nhtsa.gov/odi/tsbs/2020/MC-10177130-0001.pdf#page=7), the exact warning could appear before a software update began. That procedure was for E509, required the original card on [page 3](https://static.nhtsa.gov/odi/tsbs/2020/MC-10177130-0001.pdf#page=3) and treated persistent failures separately on [page 13](https://static.nhtsa.gov/odi/tsbs/2020/MC-10177130-0001.pdf#page=13). The old warning cannot tell us whether E483 recognizes the new installer. An error during installation or after restart needs its own diagnosis. [P][M]

**Question prepared for [Hyundai support](https://update.hyundai.com/US/EN/cs/qna), unsent**

> For a U.S. 2016 Hyundai Genesis DH with the 8-inch non-DIS navigation unit on ST.DH.USA.E483.150924 and map NAM.08.47.44.552.004.1, does the current DHAS.S4AMC.US package support a direct update to ST.DH.USA.E543.250408 on a new full-size 32 GB FAT32 SDHC card? Is any intermediate release or dealer step required for initial installation or for navigation to work on that same replacement card afterwards?

## Where the G45 evidence ends

1. **Software selection.** The stock framework takes the product from `ro.product.name` and maps the Hyundai manufacturer to the Hyundai branch. In `HKMC_Navi.odex`, `ProductInfo.getProductRegion` maps `na` to 101. `NaviGLThread.run` checks SD presence and calls `NaviLoading.loadNaviLibrary`. Its Hyundai branch for region 101 requests five libraries including `libredEngine3D` and `libvitnavijni_45`. Seven library pairs are distributed. Counting the distributed files alone would overstate this request. [T][V]
2. **Version selection.** `NaviFileUtil.libCheckUpdateNew` uses external `BIN/G45/Navi_Version_New.txt` and the app's internal BIN directory. The comparison uses the fourth dot-separated field for different versions and can reuse a local copy. The card says `STD4.NAM.HMC.260811.e7025f2`. This is a navigation runtime date, separate from the E543 system build date. It tells us nothing about caching individual skins. [T]
3. **Resource selection.** The [three preview matches and day/night messages](the-unit.md#map-colour-and-illumination) support the four stock palettes. The [older system renderer loaded the new skins](renderer-emulation.md) when given their paths in emulation. Its companion uses older names. The E543 navigation app's Java string table has no literal `.skn`, `/SKIN/`, `STD4_THEME` or `.ver` match. Native code and constructed paths are outside that search. We have no observed file open or draw from the current G45 renderer. [T][V]
4. **File checks.** The firmware indexes `update/checksum` and `update/checksum.md5` list 13 and 12 paths respectively, all under `update/`. The separate download manifest lists every skin under `Data/Nation/NA/Res/SKIN`. The road preset preserves each 105,654-byte layout and all shared texture references. Each file changes by 54 RGB bytes and fails its original CRC32 comparison. The indexes establish neither acceptance nor rejection by the running renderer. [V]

### A visible test for an actual G45 capture

For the existing [road experiment](studio.md#compare-real-roads), use **Eisenhower Expy** in the Chicago sample as the comparison subject. Six paths with this name have display class 7. The desktop model maps them to key `2/0008`. The edited pen is identical across all three level ranges. [T][V][M]

| Likely selection | Skin | Stock pen at levels 6–17 | Experimental pen |
|---|---|---|---|
| Milk | Simple White | `#C3C2BB` | `#BB5319` |
| Caffé Latte | Simple Brown | `#B0ABB0` | `#9D3F11` |
| Mocha | Smart Brown | `#D3D0CE` | `#6A230B` |
| Night | Simple Night | `#2A3848` | `#EFB062` |

The 40 distinct edited colours occur in none of the 594 distinct stock colours across the decoded style fields. All 40 remain distinct and absent after truncating to six bits per channel. In an RGB565 simulation there are 39 distinct edit colours and two overlap stock. This is a check of colour separation, independent of the car's actual output format. [V]

**Desktop control.** In the existing 800 × 480 interchange PNG pairs, count opaque pixels at the same coordinates across the two images. In daylight 8,241 changed from `#C3C2BB` to `#BB5319`. At night 7,158 changed from `#2A3848` to `#EFB062`. Both edited pen colours were absent from both stock images. The counts cover the entire view, including other class 7 roads. All four images came from the studio. [V]

A matched pair should show the same stretch of road, zoom, orientation and forced day/night mode, with route and traffic overlays absent. Look for repeatable changes on several road interiors and stable water, land and text. Menu thumbnails are separate artwork. A phone photo can shift colours, and a matching pixel alone proves little. One positive comparison would establish that palette in that mode. A blank map or unchanged road could also reflect an inactive style, cached data or an overlay. No vehicle test is implied by these criteria.

## Reproduce the read-only checks

Run from the repository root with the stock download. The optional second form uses a saved manifest and the recipe from an **existing** studio experiment.

```text
python -I scripts/gen4.py compatibility "UPDATE"
python -I scripts/gen4.py compatibility "UPDATE" --reference "ORIGINAL.ver" --recipe "private/gen4/experiments/e192891167fa6782/recipe.json"
```

The [reader](../scripts/gen4lab/compatibility.py) checks every payload, reads the relevant app and properties directly from the stock system image, checks selected instruction sites, and compares an existing experiment with its reconstruction in memory. The file ranges were verified against the separate ext4 extraction of this release. It never runs vendor code or stages a card. A successful exit means the offline checks completed. It gives no installation approval.
