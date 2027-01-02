# Gen4 offline studio

The build reads the complete 2014–2016 Genesis 8-inch U.S. download, software `ST.DH.USA.E543.250408` and map `NAM.19.47.47.461.001.3`. The editor targets the four 7200 skins under `Data/Nation/NA/Res/SKIN`. Other releases need separate format checks.

## Build a snapshot

Use Python 3.9 or newer from the repository root. No dependencies or server are required. Replace `UPDATE` with the folder holding the single `.ver` file. The second command shows the optional inputs for a lab with a previous manifest and an extracted E543 system.

```text
python -I scripts/gen4.py build "UPDATE" --example
python -I scripts/gen4.py build "UPDATE" --reference "ORIGINAL.ver" --system "private/firmware/work/system" --roads
```

The build checks the complete file list, lengths and CRC32 values. The optional reference must match the supplied manifest byte for byte. The build replaces its previous generated page. **Keep the page, recipes and experiments private.** The page contains original skin bytes, navigation artwork, geometry and street names from the selected area.

Open `private/gen4/index.html` locally in Chrome or Edge. The page is a snapshot. Export edits before reloading or closing it.

The [read-only compatibility check](compatibility.md#reproduce-the-read-only-checks) uses the same download without building a page. It checks the E543 target and G45 startup path. Supply an existing experiment's recipe to compare its file checksums and colours with stock.

The separate [ARM test](renderer-emulation.md) uses PyGhidra to run the older E543 system renderer with the same stock and edited resources. Its HTML report shows measured colour fields from the native style objects. The studio itself simulates the scene.

## Compare real roads

With `--roads`, the page opens on a Chicago interchange with the four road palettes loaded in memory. Drag the divider, or choose **800 × 480** and alternate between **Original** and **Edited** at the panel’s pixel count. Switch to **Simple Night** in the main editor to check the same location in the dark palette. Selecting a different scene preserves pending edits.

The selector at lower left offers the interchange, the Loop, the Chicago River and **Test town**. The Chicago views share the same [four downloaded tiles](map-features.md#roads-from-the-download). Pan and zoom to inspect another crossing. The counts at left cover the entire sample and the current skin.

- **Find road** searches the first display names in the sample. Try `E Wacker Dr`. Its class 3 and class 4 sections have separate rows. Select a row to centre on a long segment, highlight that name and class, and open the shared road colour. Searching for a class 2 road switches to level 14 if needed.
- **Trace** highlights the whole style. A colour edit applies to all paths that use it. Use the × beside the road name to dismiss the narrower search highlight. Neither highlight enters the panel preview.
- **Water**, **Land**, **Buildings** and **Names** control the desktop drawing. Turn all four off to isolate the roads. Click a polygon or label to select its paint. The name style has a text colour and a halo. The second RGB field is unused in this preview.
- In **800 × 480**, choose **Measure road contrast**. The result compares the median contrast across fully covered road pen pixels before and after your edits. It also gives the counts that improved or declined. [Method and limits](map-features.md#contrast-at-panel-resolution).

Supply a latitude followed by a longitude to centre the four tiles somewhere else. West longitude is negative. For example, this builds a sample in Manhattan.

```text
python -I scripts/gen4.py build "UPDATE" --roads --location 40.750 -73.9855
```

The reader needs coverage in this release. If the area has no supported roads, the build stops before replacing the previous page. Custom locations replace the Chicago views with **Local roads**. The recipe and skin files contain no coordinates, names or geometry from the sample.

The drawings use downloaded geometry with estimated strokes, area fills and label placement. They omit traffic, bridge ordering, guidance, 3D models and vehicle controls. They cannot predict sunlight readability, physical brightness, frame time or memory use. Each road-only skin has the original length and differs in 54 RGB bytes. Hyundai's published CRCs match the stock files only. The normal update and use of an edited skin are separate, unverified questions on this car.

## Explore features

**Boost roads** changes the selected skin's road pens and shadows as one undoable action. Drag the comparison divider or switch **Compare** off to see the full result. Append `#roads` to open the comparison on any build, or `#town` to start with the unedited test town. The **Try Birch Day** and **Try Birch Night** actions include changes to other map features.

In **Test town**, choose **Main avenue**, then use **Level** to switch between levels 5, 6 and 13. Watch the inspector move from #723 to #722 to #721. Choose **Shadow** to trace the second field. View zoom and the draw-level selector operate independently. **Side streets** appear at 14–17 in this synthetic scene.

Select **Inspect** beside a field or open **Feature guide**. Search by role, feature code or global style ID such as `#1445`. **Show all** clears the filters. The evidence filter distinguishes specific E543 lookups from colour candidates and broad types. Choose a numbered level to inspect its slots, then click a swatch to edit it. Lookups and limitations are documented in [Reading a Gen4 map style](map-features.md).

The road preset uses four colour schemes to keep the road network distinct from each skin’s stock background. The ratio compares opaque RGB values. The guide's stock and preset columns use the original background. The edited column includes pending changes to that field.

## Check map colour and illumination

Open **Map modes** or append `#modes` to the local page URL. Choose Milk, Caffé Latte or Mocha. The images come from the downloaded G45 menu and always show the original artwork. The swatches show the three most common opaque colours in the selected image. The [evidence notes](the-unit.md#map-colour-and-illumination) explain how each preview was matched to a skin.

Try **Daylight** with the vehicle illumination signal **On**. The predicted file stays on the chosen daytime palette. Switch to **Auto**. The app uses the saved signal and requests night. Selecting **Off** in Auto returns to the chosen daytime palette. **Open in Map studio** selects the predicted file without changing any RGB values.

The build with `--system` checks `app/HKMC_Navi.odex` and `framework/com.windriver.odex` from the E543 system extraction. Without that input, the lighting controls show an illustrative model. The original previews and palette comparisons still come from the download. Neither build observes the native renderer opening files.

## Edit a skin

1. In **Test town**, select **Simple White** and **Try Birch Day**. Drag the comparison divider. Click a road or a label to select its field, then use **Trace** to highlight that feature. Zoom with the map controls and drag to pan.
2. Adjust the RGB sliders or enter a six-digit hex value. Inspect the original colour, absolute byte offsets, preserved alpha and key information in the inspector. Undo and redo operate across themes.
3. Select **Simple Night** and **Try Birch Night**. The other themes keep their pending edits. Selecting a theme preserves the current key only when the full 28-byte body, type, number of references and slot match.
4. **All records** exposes each skin’s 1,509 style records and 1,827 candidate colour fields. Search by global style ID, RGB hex or offset. A field without a test feature has a swatch preview. A transparent field remains transparent in the skin.
5. Open **Changes** to review all themes. **Export recipe** saves a JSON change list. **Open recipe** replaces pending edits after validation. Undo restores the previous set.

The synthetic town assigns class 8 to the main avenue, class 5 to cross streets and class 3 to the street grid. Street categories, widths and visibility on the head unit remain unverified. **Junctions** shows the embedded WebP artwork indexed separately in the three rendering archives.

## Compile and check a recipe

Use the downloaded JSON file for `RECIPE.json`. Both commands read the original download. The first writes a new experiment inside the repository’s ignored `private/gen4/experiments/` directory. The second only reads and checks the result.

```text
python -I scripts/gen4.py stage "UPDATE" "RECIPE.json"
python -I scripts/gen4.py check "UPDATE" "RECIPE.json"
```

The compiler checks the supported package, map, skin checksums, source SHA-256 and original RGB values. It computes offsets from the original tables. Recipes cannot supply paths, offsets or arbitrary bytes. The compiler reparses each output and reverses the edits in memory. It requires exact restoration before publishing the test files. A receipt records source and result hashes, RGB offsets and every changed byte position.

Each directory is named from the recipe. Repeating a recipe verifies the existing bundle. A mismatch stops the command and preserves the evidence. The `--example` build stages the two complete example palettes. Use `--roads` instead to stage the road-only experiment for all four skins and measure the compiled colours. Both options print their output folder. Use that folder’s `recipe.json` to check it later.

These are isolated data files. The tool leaves the stock update, manifest and card untouched. It creates no installation media. Acceptance by a head unit has not been demonstrated.

## Inspect the other inputs

**Software** reads Android manifests directly from APKs in the optional matching system extraction. File sizes include corresponding ODEX files. Shared receiver actions indicate common subscriptions. Runtime dependencies, startup cost and removable components remain unmeasured.

**Media** records the time of the last full build and the manifest contents. Expand **Skin resources** to see the [shared texture checks](the-unit.md#g45-resource-checks-2026-12-30). Build, stage and check all require the matching G45 version and verify the texture library and candidate image references. Only build verifies every payload.

**Check a copy** reads a selected folder locally. Choose the directory directly containing the manifest. The browser checks the manifest SHA-256, sizes and CRC32s against the snapshot. It sees only files exposed by the folder picker. It reports extra files separately. To check a copy through Python, use the original manifest as a reference.

```text
python -I scripts/firmware/verify_update.py "COPY" --reference "ORIGINAL.ver"
```

A match establishes file consistency. It cannot establish hardware compatibility, update eligibility or firmware recovery. See [media evidence](the-unit.md#current-download-and-media-2026-12-30).

## Regression tests

The tests use synthetic data. The JavaScript tests use Node 24’s built-in test runner and CRC32 implementation as an independent reference. Node is optional for normal use.

```text
python -I -m unittest discover -s tests
node --test tests/copy.test.js tests/roads.test.js
```
