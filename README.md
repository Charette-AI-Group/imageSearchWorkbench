# Image Search Workbench

**[Image Search Workbench website and downloads](https://charette-ai-group.github.io/imageSearchWorkbench/)**:
what the app does, a quick start and a short manual, published from `docs/`.

Desktop tool for custom image search. Version 0.6.2.

The version is set in `src/imageSearchWorkbench/__init__.py` and `pyproject.toml`; a test
checks they agree. **Help > About** shows it.

## One-time setup

```powershell
cd W:\projects\26ISWB
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Run the `pip install` line again after pulling changes that add dependencies to
`pyproject.toml`.

## Daily workflow

```powershell
cd W:\projects\26ISWB
.\.venv\Scripts\Activate.ps1
image-search-workbench
```

Or without the script entry point:

```powershell
python -m imageSearchWorkbench.main
```

Or just double-click **`runApp.cmd`** in the project folder (needs the one-time setup done first).

## Tests and lint

```powershell
pytest
ruff check src tests
```

## Standalone app and installer

Two downloads need no Python: `ImageSearchWorkbench.exe`, a single file to run from anywhere,
and `ImageSearchWorkbenchSetup-<version>.exe`, an installer (Start menu entry, optional desktop
shortcut, a line in **Settings > Apps**, no administrator rights).

**On GitHub**, `.github/workflows/build.yml` tests every push and builds both; they are under
**Artifacts** on the run's page for three days. Pushing a version tag also publishes them, with
their checksums, as a release. Change the version first (`src/imageSearchWorkbench/__init__.py`,
`pyproject.toml`, and the line under the title of `docs/manual/README.md`) and push that, then:

```powershell
git tag -a v0.6.2 -m "What changed in this release"
git push origin v0.6.2
```

The tag's message becomes the release notes. A tag that is not the app's version is refused.

**On this computer**, install the build tools once, then build either:

```powershell
pip install -e ".[dev,build]"
python tools\buildStandalone.py
python tools\buildInstaller.py
```

or double-click **`buildStandalone.cmd`** or **`buildInstaller.cmd`**. Both files go to `dist\`. The
installer needs [Inno Setup 6](https://jrsoftware.org/isinfo.php)
(`winget install JRSoftware.InnoSetup`). `python tools\checkInstaller.py` then installs it to a
temporary folder, checks the installed copy and uninstalls it, as the workflow does.

- **`imageSearchWorkbench.spec`** is what PyInstaller packs, for both. It leaves out what Qt and
  onnxruntime bring along and the app never loads.
- **The self-test** (`selfTest.py`): `ImageSearchWorkbench.exe --selftest report.txt` has a
  packaged copy check that its icon, manual, picture formats, AI library, certificates and window
  are all there and work. Each build is made to pass it, as most of what packaging can lose fails
  quietly. A new library, plugin or bundled file deserves a check there.
- **The AI model is in neither**: the app downloads it when it is first needed. An installed copy
  and the one run from this folder share their settings, model and image index.

## Website

`docs/index.html` is the app's page, in the style of the NetScope and CloakClip ones: what the app is
for, a quick start, a manual shorter than `docs/manual/README.md`, and the downloads. GitHub Pages
serves it from the `docs` folder of `main`. For a new version, change the version and the sizes of the
downloads in it.

`python tools\makeSiteImages.py` takes its screenshots again, from the real app. They show pictures
drawn by `tools/samplePictures.py`, never anyone's own, and it touches neither the app's settings nor
its image index.

**Help > App Website** opens the page in the browser; its address is `appConfig.websiteUrl`.

## Structure

| Layer | Folder | Purpose |
|-------|--------|---------|
| Entry | `src/imageSearchWorkbench/main.py` | Start `QApplication`, show main window |
| Config | `src/imageSearchWorkbench/appConfig.py` | Paths, defaults, app metadata |
| UI | `src/imageSearchWorkbench/ui/` | Widgets and dialogs only |
| Services | `src/imageSearchWorkbench/services/` | Business logic (no Qt widgets) |
| Models | `src/imageSearchWorkbench/models/` | Plain Python data types |
| Resources | `src/imageSearchWorkbench/resources/` | The app icon (`.ico`, `.png`), drawn by `tools/makeIcons.py` |
| Tools | `tools/` | Developer scripts, not part of the app: the icons, the builds, the website's pictures |
| Website | `docs/index.html`, `docs/style.css`, `docs/img/` | One page, for GitHub Pages; see [below](#website) |
| Installer | `installer/imageSearchWorkbench.iss` | What the Windows installer does (Inno Setup) |

See `AGENTS.md` for architecture and naming conventions (for you and AI agents).

## The two main tabs

The window is a `FullWidthTabWidget` (`ui/widgets/`), with the open tab highlighted
by `ui/widgets/tabStyling.py`: the open tab is bold, has an accent bar along its top
in the palette's highlight colour, and opens into its page.

- **Search Parameters** (`ui/searchParameters/searchParametersView.py`): three numbered
  steps, each a `SearchSection` card - **1 Where to Look** (`folderSection.py`), **2 What to
  Look For** (`lookForSection.py`) and **3 Narrow It Down** (`narrowSection.py`). Step 2 opens
  with File Name Contains (`fileNameBox.py`), the one field every kind of search uses, then
  the check box **Also Search by What Images Show** over one `ChoiceCard`
  (`ui/widgets/choiceCard.py`) per kind that looks at the pictures: Duplicates, Like an Image
  (`similarityPanel.py`) and Describe It (`descriptionPanel.py`). Unticked, the kind is
  `SearchKind.anything` and the cards are greyed, the one chosen kept for when it is ticked
  again; ticked, only the chosen card's options show. Options a first search does not need, and each filter of step 3, fold away in
  a `FoldingSection` (`ui/widgets/foldingSection.py`); a filter's folded line says what it is
  set to (`services/searchSummaryService.py`). The status bar says what the search will do or what
  it still needs (`searchSummaryService.summarize`) after each change and on coming back to the
  tab; the room between **Reset to Defaults** and **Start Search** is left free. When the
  image count arrives the sentence is said again only if it is still the tab's last message,
  so it never covers a folder warning. Messages that arrive together are joined into one line
  with `services/statusText.joinStatus`: "Search parameters reset to their defaults; add at
  least one search folder." Under
  File Name Contains, `NameCounter` (`services/nameCountService.py`) counts the matching
  images on a thread once changes pause, reusing the folders' names for
  `nameListLifetimeSeconds`. The count is grey, not the blue of the Details link beside it,
  and says "Left empty: all N images" for an empty box: steps 2 and 3 are both marked
  Optional, as a form left as it is lists every image. Enter starts the search, and **Recent** offers the names last
  searched for (`services/recentNamesService.py`). **Start Search** checks the parameters
  (`services/searchParametersService.py`), remembers them for the next launch, and hands them
  to the results tab. A save from the earlier form of ticked sections loads as the search it
  ran (`fromTickedSections`). Search folders
  are picked with `ui/dialogs/folderPicker.py`, which takes several at once (Ctrl-click,
  Shift-click). On Windows it opens the system's own folder dialog through COM (`ctypes`),
  since Qt's native folder dialog returns only one folder; elsewhere, or if that fails, it
  uses Qt's own dialog with extended selection. Add Folders... and Choose Image... each open
  where that button was last used (`services/browseFolderService.py`): given no folder, Windows
  opens at the last one used by any dialog of the same `python.exe`. The folders are listed in a two-column
  `FolderTable` (`ui/searchParameters/folderTable.py`) whose Images Found column comes from
  `services/folderCountService.py`: `FolderCounter` counts each folder's files by type on
  a `FolderCountWorker` thread, and keeps the counts for the current File Types and
  Include Subfolders.
- **Search Results** (`ui/searchResults/searchResultsView.py`): runs the search on a
  thread (`services/searchWorkers.py`, `services/imageSearchService.py`) and shows the
  matches in a film strip (`ui/widgets/filmStrip.py`). `appConfig.filmStripOrientation`
  picks the direction: `"vertical"` (default) puts the summary on top and every image at
  the panel's full width, scrolling down; `"horizontal"` puts the summary on the left of a
  row of count-sized thumbnails. Either way the strip asks for the pictures it is showing
  (`thumbnailsWanted`) and `ThumbnailLoader` reads them on its own thread; pictures far off
  screen are released, within `thumbnailMemoryMegabytes`. The search lists up to
  `maxListedResults` paths; the strip shows `imagesPerPage` of them at a time, with a
  `PageBar` (`ui/widgets/pageBar.py`) under it whose buttons come from
  `services/resultPagesService.py`. Each page gets its own `ThumbnailLoader`. The strip's
  `viewChanged(first, last)` (`rowsInView`) puts the image in view, numbered across all
  pages, on the status bar. The scroll bar's arrow and page
  steps are snapped to the start of an image (`FilmStrip.onScrollAction`, `snappedStep`);
  the wheel and slider drags stay per-pixel. Double-clicking opens an image in the
  system's default viewer, and its right-click menu offers Open Image Location in File
  Explorer, Rotate Left, Rotate Right, Delete (Move to Recycle Bin) and, unless the results
  are listed by group (Duplicates), Find Copies of This Image
  (`ui/searchResults/imageActions.py`, which also renames). It runs each on a `TaskRunner`
  thread and tells the results view what became of the file (`renamed`, `rotated`,
  `deleted`), which keeps its list true and passes deletions and rotations on, so the counts
  on Search Parameters follow. Changing files is described
  [below](#rotating-and-deleting-images). Handing an image to Windows is
  `services/fileOpenService.py`: the viewer through `QDesktopServices`, File Explorer through
  the shell's `SHOpenFolderAndSelectItems` (by `ctypes`, on a `TaskRunner` thread with COM
  set up for the call; `explorer.exe /select` opened the folder with nothing selected);
  either says what it did or raises `OpenFailure`, whose message goes to a dialog. Names can
  be edited (click the selected image's name, or F2):
  `ui/widgets/filmStripDelegate.py` draws the cells and hosts a `FileNameEditor`
  (`ui/widgets/fileNameEditor.py`) that edits the name without its extension and checks it
  live against the folder's names (`services/renameService.py`, read by a `TaskRunner`
  from `services/backgroundTask.py`). A refused rename is reported in a dialog. The
  summary's layout is
  `ui/searchResults/resultsSummary.py`. Results belong to the search that found them:
  the Search Parameters view sends the form after every change (`parametersChanged`), and
  the window hands it to the results view (`setForm`). Unless the form asks for the same
  search, or the same in part of its folders (`keptResultsService.stillAnswers`, compared
  as the summary lists them), the view clears the results, summary and all
  (`emptyResults`), stopping a search still running, and the window joins *search results
  cleared* to what the form just put on the status bar. In their place the tab says why,
  with a Search Again link that the window runs as Start Search from the form's tab. When
  only folders were taken away, `keptResultsService.keepCovered` takes the images outside
  off instead; if none is left, the results are cleared all the same.

`imageSearchService` applies the folders, file types, File Name Contains and the
file-modified date today, and Duplicates, Like an Image and Describe It go on from the images
those keep (see their sections below). A kind of search still being built goes in
`kindsNotAppliedYet`, which also puts Coming Soon on its card, and has the other cards keep
that row empty so the row stays even (`ChoiceCard(keepBadgeRow=...)`). None is there today,
so each card is just its title and line. File Name
Contains takes `*`, `?` and `;` alternatives;
`fileNamePatternService` turns them into regular expressions, everything else literal. Criteria it cannot apply yet are listed in
`notAppliedYet`; take a criterion off that list when its engine lands.

## Image index

Describe It, and Duplicates and Like an Image by AI, compare what images show. For that, every
image is described once, in the background, and the description kept
(`services/imageIndex/`, shown by `ui/imageIndex/imageIndexBar.py` in step 2). The code says
*describe* for working out an image's vectors; the app says *index*: the **Image Index** box,
**Index Images**. It was **Image Descriptions** and **Describe Images**, which sent people
looking for where to type a description, when the vectors hold no words.

- **The model** is OpenAI's CLIP ViT-B/32 (MIT licence), the image half, as exported to
  ONNX by `Xenova/clip-vit-base-patch32` on Hugging Face. It is not shipped: the first
  **Index Images** asks, then downloads it (352 MB) to `%LOCALAPPDATA%\Image Search
  Workbench\models\`. Its text half, for Describe It, is fetched the same way, only once
  Index Images is pressed with Describe It chosen (see Describe It below). `modelFiles.py` pins one revision of the file by its commit and
  checks the download's size and SHA-256 before putting it in place. `onnxruntime` runs it on
  the CPU, on up to 8 cores (`appConfig.indexThreads`): measured on 32 cores, it describes
  about 5 images a second at 8 threads and gains almost nothing from more. The model is
  most of that time (175 ms of about 200 ms an image); reading and preparing the picture is
  the rest.
- **A description** is ten vectors: the whole picture, and a 3 x 3 grid of half-size tiles
  overlapping by half (`tiles.py`), so an object filling part of a picture is still found.
  `imagePixels.py` reads each picture once, scaled to a short side of 448 px and turned
  upright, then prepares each tile the CLIP way: shortest edge to 224, centre crop,
  normalised per channel.
- **The index** (`indexStore.py`) is one SQLite file per model in `%LOCALAPPDATA%\Image
  Search Workbench\imageIndex\`, keyed by the path as Windows compares it, with the file's
  modified time and size: a changed file is described again. Vectors are float16, of
  length 1, so comparing two is a dot product: about 10 KB an image. Files that are not pictures are noted
  too, and not retried until they change.
- **The job** (`indexWorkers.py`) lists the files, skips those already described, and
  saves every 20 images. `ImageIndexer` (`imageIndexer.py`) runs one job at a time, counts
  coverage, and is stopped and waited for when the app closes. Stopped, a job keeps what it
  did; the next carries on.

Tests never download the model: `tests/indexFixtures.py::ColourEmbedder` stands in for
it, describing a picture by its colour, and `conftest.py` points the models and index
folders into the test's temporary folder. `tests/testServices/testRealModel.py` runs the
real model where the app has downloaded it, and is skipped elsewhere;
`testRealTextModel.py` does the same for the text half.

## Duplicates

`SearchWorker` runs `services/duplicates/duplicateSearch.py` for a Duplicates search. It
walks the folders with `imageSearchService.matchingEntries`, so every other criterion still
applies, then compares the images it keeps, each with every other:

- **Perceptual Hash** (`perceptualHash.py`): the picture read at most 256 px on its long side
  (JPEG decodes scaled, cheaply), squeezed to 32 x 32 grey, and a DCT of that; the 8 x 8
  coarsest patterns against their median give 64 bits. Patterns are rounded to 0.01 first, or
  a plain picture's rounding noise sets its bits at random. The bits miss colour, so the
  average colour is kept beside them, and a copy must be within `colourTolerance` (16 levels
  a channel) too. Pictures are read on `indexThreads` threads (QImage reading releases the
  GIL; `pictureReading.py`, shared with Cropped or Printed Copy): about 460 full-size photos a
  second on 8 threads, 60 on one, once Windows has them in memory, but about 40 the first time
  from a hard drive. `hashStore.py` keeps
  each hash in `perceptualHashes.sqlite` beside the image index, with the file's modified time
  and size, so a second search reads only what changed.
- **AI Image Embeddings**: the whole-picture vector of each image from the image index
  (`IndexStore.wholePictureVectors`, which reads only the first vector of each row). Images
  not described are left out and counted.
- **Grouping** (`duplicateGroups.py`): pairs at least as alike as the slider, a block of rows
  at a time (`blockCells`, about 32 MB), 0.2 s for 6,000 images and 5 s for 30,000. Then each
  group is the first image not yet grouped and every later one alike to *it*: joining copies
  of copies would chain, and 6,220 numbered cards came out as one group. The slider means bits
  in common for hashes (90 % is 6 of 64 bits apart) and, for AI, a cosine scaled so 90 % is
  0.98 and 50 % 0.90: measured on CLIP, copies, crops and recoloured copies score 0.98 and up,
  different pictures in one style 0.97, one scene about 0.9 - but a copy at a third of the size
  saved at quality 40 can fall to 0.90, which the hash still finds at 0 bits.

The outcome lists the images group by group with `SearchOutcome.groupOf` beside them.
`SearchResultsView` keeps that list parallel to the images found, writes
`groupLabels.captionAt` before each name (`captionRole` in `filmStripDelegate.py`), shades
every other group (`shadedRole`), writes the file's size after each name (`detailRole`: for
every search by what images show, `SearchWorker` reads `SearchOutcome.fileSizes` with
`imageSearchService.fileSizes` once the search is done, and `sizeText` gives it in KB as
File Explorer does), counts by group in the status bar, and when folders are
removed keeps groups whole with `keepGroups` (an image left with no copy goes too). Its result
wording is in `services/searchOutcomeText.py`. While hashes are read, `searchProgress` puts
the count in the summary and status bar.

## Like an Image

`SearchWorker` runs `services/duplicates/likeImageSearch.py` for a Like an Image search: one
picture, anywhere, against the images the rest of the search keeps, with Duplicates' parts
(`matchingStamps`, the kept hashes, `describedVectors`). `duplicateGroups.alikeByHash` and
`alikeByVector` give each image a whole percentage on the grouping's own scale, so 90 % here
is 90 % there; the images at least as alike as the slider are listed most alike first, with
`SearchOutcome.alike` beside them, which `SearchResultsView` writes before each name. Only the
first `SimilarityCriteria.maxResults` are listed (**Maximum Results** under More Options, 5 by
default, saved with the rest of the form); `matchedCount` still counts them all, so the summary
and `leftOutNotes` say how many more there were. The
picture's own file is left out (`os.path.samefile`, asked only of files of its name), and
`referenceInFolders` says so in the summary.

By AI, the picture's vector is the index's if it is described there, and otherwise the model
describes the whole picture on the search thread, as `IndexWorker` would (`makeEmbedder` lets
the tests stand a fixed vector in for the model). A picture that cannot be read, or the model
not downloaded, sets `SearchOutcome.failure`, which the results tab shows in a dialog.

Each kind keeps a method of its own (`SimilarityCriteria.duplicatesMethod`, `likeMethod`).
`searchParametersService.methodsOffered` lists what each offers, in the menu's order; the first
is its default. A save from when they shared one method keeps only AI Image Embeddings
(`withMethodOfEachKind`), as Perceptual Hash was what everyone had who chose nothing.

### Cropped or Printed Copy

The first method, and the default, finds a picture's copies and also the image it was *cut
from*: a scanned print, or a crop, no longer has the original's shape and colours.
`services/croppedCopy/originalsSearch.py`
takes two looks, both sliding the picture over each image at several sizes and keeping the
best normalised cross-correlation (`placing.py` holds what they share):

- **By tone** (`toneFit.py`): grey thumbnails of every image, at 32 px and then, for the best
  60, at 64 px. Images of one size are compared together as a matrix product. Tone alone
  cannot tell whether the original is there: on 104 old scans without one, the best fits ran
  up to 0.96, and true originals start at 0.87. So it only ranks.
- **By fine detail** (`detailFit.py`): the best `closeLooks` (30) are read again at 128 px and
  band-passed, so light and dark areas no longer count, then compared in 2 % steps of size.
  This fit, in percent, is what the slider and the captions use.

Measured on 136 real scans against 30,436 photographs: all 29 whose original was there have it
first, at 93 to 100 %; no scan fits any other photograph at more than 82 %. A picture is not
laid where it would cover under `minShare` (10 %) of the image's square: at 5 %, a chance fit
reached 85 %. True ones cover 23 % and up.

As the default it must find plain copies too, as well as Perceptual Hash does:

- **`detailFit.wholeFits`** also lays all of the picture over all of each image of its shape.
  Sliding leaves out the edges, so an exact copy came out at 92 to 99 %; laid whole, it is 100 %.
  Of 128 copies made of real photographs, the 64 saved again at 120 px and quality 40 score 98 %
  and up, where the hash falls to 93 %.
- **`originalsSearch.alikeIfPlain`** compares a picture of hardly any contrast (a blank page,
  fireworks) by hash as well, with the images nearest it in brightness and contrast, as it has
  no detail to go by. Of the 84 plainest of the 30,436 photographs, it finds every copy that
  Perceptual Hash finds, and three more.

`thumbnailStore.py` keeps the 64 px thumbnails in `greyThumbnails.sqlite` beside the image
index, about 130 MB for 30,000 images, by the file's modified time and size. The first search
of 30,000 photos on a hard drive takes about 13 minutes of reading; after that, 5 s a picture.
That is why `methodsOffered` keeps it out of Duplicates, where every image
would take that long. When Perceptual Hash finds nothing, the summary suggests it (`cropNote`).

### Choosing the picture

Three ways in: **Choose Image...**; a picture dropped from File Explorer, on the box
(`ui/widgets/imagePathEdit.py`) or anywhere on the Search Parameters tab, which switches to
Like an Image (`services/droppedFiles.pictureAmong` takes exactly one file of a picture type);
and **Find Copies of This Image** on the strip's right-click menu, which `MainWindow` hands to
`SearchParametersView.findCopiesOf`: Like an Image for that image, the slider raised to the
default 90 % if lower, searched at once.

## Describe It

`SearchWorker` runs `services/describeIt/describeItSearch.py` for a Describe It search. It
reads the description with the text half of the image index's own model - the only one whose
vectors can be compared with the index's - and scores each image the rest of the search keeps
(`matchingStamps`) by its best part, the whole picture or a tile
(`IndexStore.bestPartScores`, one row at a time), so an object filling a corner counts. The
first `TextSearchCriteria.maxResults` (**Maximum Results**, 50 by default) are listed, the
best first, with no threshold and no caption: CLIP's text-to-picture cosines sit between
about 0.15 and 0.32, too close to set a cut-off people could use. Images not described are
counted in `notDescribed`; a missing text half or one that cannot start sets `failure`.

- **The text half** is `onnx/text_model.onnx` of the same pinned revision (254 MB),
  `input_ids` in, `text_embeds` out (`embeddingModel.OnnxTextEmbedder`). The 64 MB quantized
  export was tried on 1,190 family photos and 20 descriptions: it agreed with the full one
  on the best match for only 10, so the full one is used. `ImageModel.text` lists its three
  files; `modelFiles.missingFiles(model, withText)` says what a run still has to download, and
  `DownloadWorker` fetches them one after the other on one progress bar. The Image Index box
  is told when Describe It is chosen (`ImageIndexBar.setWanted(..., withText=True)`) and then
  mentions the text half and asks for it.
- **The tokenizer** (`services/imageIndex/clipTokenizer.py`) is CLIP's byte-pair encoding in
  plain Python, from the `vocab.json` and `merges.txt` downloaded with the model, so the app
  needs no tokenizer package. Python's `re` lacks `\p{L}`; `[^\W\d_]` stands in. Text is
  framed by the start and end tokens and cut at 77; it is not padded, as the model reads up to
  the end token.
- **English only**: CLIP learned from English captions, which the panel and the manual say.
- **Tests** stand a word-to-direction embedder in for the text half
  (`tests/testServices/testDescribeItSearch.py`), and check the tokenizer on a hand-made
  vocabulary (`testClipTokenizer.py`).

## Rotating and deleting images

`services/changeFile/` changes image files. `fileChange.py` is what every change shares,
renaming included: they take turns (`changing`), a file in use for a moment is tried again
(`whenFree`), new contents are written beside the file and swapped in whole
(`replaceContents`, with `ReplaceFileW`, which keeps the creation date and permissions), and
`describeFailure` words the dialog. Refusals are `ChangeRefused(reason, advice)`.

`rotateService.rotateFile(path, right)` loses nothing, so how depends on the format, read from
the file's first bytes:

| Format | How | Why |
|--------|-----|-----|
| JPEG | The EXIF orientation tag (`jpegOrientation.py`), and the XMP copy of it if there is one | Saving the pixels again would compress them again |
| TIFF | The pixels, inside the file (`tiffPixels.py`); only the entries about them change | Windows shows TIFFs without regard to the tag, and Qt would drop the EXIF data. Uncompressed, single-page only |
| PNG, BMP | Read, turned and saved again by Qt; a PNG's EXIF chunk is put back | Neither loses anything when saved |

`tiffDirectory.py` reads and sets tags in a TIFF, which is also what EXIF data is. Turned pixels
are read back and compared with the original's before the file is replaced. `canRotate` goes by
the extension alone, for the menu.

`recycleService.recycleFile` uses `QFile.moveToTrash`, which refuses, rather than deletes, where
there is no Recycle Bin. Tests never reach the real one: `conftest.py` stands a folder in for it.
Of a Duplicates group, an image left with no copy goes off the list, by the same rules as when a
folder is removed (`keptResultsService.keepAllBut`).

## Splash screen

`ui/splashScreen.py` puts up a frameless window drawn in code (the icon on its orange tile, the
name, `appConfig.appTagline`, the version) while the main window is imported and built - about
a second warm, longer from a cold disk. It is the same design as 26netScope's: its own window
rather than `QSplashScreen`, which was slow to appear, and `main.py` imports `MainWindow` only
after the splash is up, since that import is most of the wait. The icon and the text are
centred on one line measured in their fonts; placing the icon by the pixmap's height put it
high on a scaled display, where that height counts device pixels. Set
`IMAGE_SEARCH_WORKBENCH_NO_SPLASH=1` to start without it (screenshot tooling, or taste).

## The user manual

**Help > User Manual** opens the manual at the top; a view asks for part of it with
`ReportingView.showManual(section)`, the section named the way GitHub names a heading's anchor
(`file-name-contains`; `services/manualSections.py`). Either way the window opens the published
manual (at that anchor) when `appConfig.manualUrl` is set and answers; otherwise it shows the
copy on this disk in `ui/dialogs/manualViewer.py`, rendered from its Markdown and scrolled to
the heading. It is not handed to Windows: the program `.md` files open with may show the raw
markup, and cannot be sent to a heading. The **Details** link under File Name Contains is the
first view to ask for a section.

The viewer reads at `appConfig.manualTextSize` (13 pt, against the app's 9 pt), with lines
spaced at 125 %. **Smaller Text** / **Larger Text** (Ctrl+- / Ctrl++, Ctrl+wheel) change it by a
point within `manualTextSizeRange`, keeping the block at the top of the view there, and
`services/manualTextSize.py` remembers the choice under `manual/textSize`. Two orderings
matter when it changes: the symbols' emphasis is applied before the font, and the whole document
is laid out before scrolling; otherwise Qt's scroll range is still the smaller text's, and the
view stops short of the reader's place. Tests check that the manual has
the section each link names, and that every `#section` link inside the manual leads to a
heading.

## App icon

The icon is the app in one picture: a photograph, a sun over two hills, with a magnifying glass
over it that shows the far hill's peak larger inside the lens. It sits on a warm sunset-orange
tile, so it is not mistaken for the group's indigo apps or the blue-teal Active Control Beam &
Plate. It is drawn in code, the way 26activeControlBeam&Plate's is: `tools/makeIcons.py` paints
it separately at each size from 16 to 256 px - small sizes drop the close-up in the lens and the
photograph's shadow, and thicken the strokes, rather than shrinking them to mush - and packs them
into `src/imageSearchWorkbench/resources/imageSearchWorkbench.ico`, with a 1024 px PNG beside it.

Startup (`main.setAppIdentity`) sets it on every window and gives the app its own Windows taskbar
ID, `Charette-AI-Group.ImageSearchWorkbench`, so a window started by `pythonw.exe` (as
`runApp.cmd` does) is not filed under Python with Python's icon. To redraw it after changing the
design:

```powershell
.venv\Scripts\python.exe tools/makeIcons.py
```

A test fails if the drawing was changed and the icon not redrawn.

## Adding a search option

The app is a development platform, so each option is self-contained:

1. **Model**: add a field (or a dataclass) to `models/searchParameters.py`, on the criteria
   of the step it belongs to. A filter applies once it is set: give it a value that means
   "any". A new kind of search is a new `SearchKind`, with its label in `kindLabels`.
2. **Service**: add its checks to `problemsWith` (with `checkDisk` for any that touch the
   disk), its line to `describe`, its words to `searchSummaryService`, and a converter in
   `fromJson` for any field that is not a plain JSON value.
3. **UI**: add its control to its step under `ui/searchParameters/`, read and written in
   that section's `loadFrom` and `applyTo`, and connected to the section's `changed`. A new
   kind gets a card in `LookForSection` and, if it has options, a panel in its stack.
4. **Tests**: extend `tests/searchFixtures.py::everythingSet`; the round-trip tests then
   cover the new controls and their persistence.

## Licence

[MIT](LICENSE), © 2026 Charette AI Group, LLC. That covers this repository's own code. What the app
is built on (PySide6, onnxruntime, numpy) and the AI model it downloads have licences of their own.

---
*Created from the Qt App Template.*
