# Image Search Workbench

Desktop tool for custom image search

## One-time setup

```powershell
cd W:\projects\26ISWB
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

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

## Structure

| Layer | Folder | Purpose |
|-------|--------|---------|
| Entry | `src/imageSearchWorkbench/main.py` | Start `QApplication`, show main window |
| Config | `src/imageSearchWorkbench/appConfig.py` | Paths, defaults, app metadata |
| UI | `src/imageSearchWorkbench/ui/` | Widgets and dialogs only |
| Services | `src/imageSearchWorkbench/services/` | Business logic (no Qt widgets) |
| Models | `src/imageSearchWorkbench/models/` | Plain Python data types |
| Resources | `src/imageSearchWorkbench/resources/` | The app icon (`.ico`, `.png`), drawn by `tools/makeIcons.py` |
| Tools | `tools/` | Developer scripts, not part of the app |

See `AGENTS.md` for architecture and naming conventions (for you and AI agents).

## The two main tabs

The window is a `FullWidthTabWidget` (`ui/widgets/`), with the open tab highlighted
by `ui/widgets/tabStyling.py`: the open tab is bold, has an accent bar along its top
in the palette's highlight colour, and opens into its page.

- **Search Parameters** (`ui/searchParameters/searchParametersView.py`): three numbered
  steps, each a `SearchSection` card - **1 Where to Look** (`folderSection.py`), **2 What to
  Look For** (`lookForSection.py`) and **3 Narrow It Down** (`narrowSection.py`). Step 2 opens
  with File Name Contains (`fileNameBox.py`), the one field every kind of search uses, then
  one `ChoiceCard` (`ui/widgets/choiceCard.py`) per `SearchKind`: Anything, Duplicates, Like an
  Image (`similarityPanel.py`) and Describe It (`descriptionPanel.py`); only the chosen card's
  options show. Options a first search does not need, and each filter of step 3, fold away in
  a `FoldingSection` (`ui/widgets/foldingSection.py`); a filter's folded line says what it is
  set to (`services/searchSummaryService.py`). Beside **Start Search** a sentence from
  `searchSummaryService.summarize` says what the search will do or what it still needs. Under
  File Name Contains, `NameCounter` (`services/nameCountService.py`) counts the matching
  images on a thread once changes pause, reusing the folders' names for
  `nameListLifetimeSeconds`; Enter starts the search, and **Recent** offers the names last
  searched for (`services/recentNamesService.py`). **Start Search** checks the parameters
  (`services/searchParametersService.py`), remembers them for the next launch, and hands them
  to the results tab. A save from the earlier form of ticked sections loads as the search it
  ran (`fromTickedSections`). Search folders
  are picked with `ui/dialogs/folderPicker.py`, which takes several at once (Ctrl-click,
  Shift-click). On Windows it opens the system's own folder dialog through COM (`ctypes`),
  since Qt's native folder dialog returns only one folder; elsewhere, or if that fails, it
  uses Qt's own dialog with extended selection. The folders are listed in a two-column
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
  system's default viewer. Names can be edited (click the selected image's name, or F2):
  `ui/widgets/filmStripDelegate.py` draws the cells and hosts a `FileNameEditor`
  (`ui/widgets/fileNameEditor.py`) that edits the name without its extension and checks it
  live against the folder's names (`services/renameService.py`, read by a `TaskRunner`
  from `services/backgroundTask.py`). The results view does the rename itself in the
  background and reports a refusal in a dialog.

`imageSearchService` applies the folders, file types, File Name Contains and the
file-modified date today; the kinds other than Anything are not applied yet. File Name Contains takes `*`, `?` and `;` alternatives;
`fileNamePatternService` turns them into regular expressions, everything else literal. Criteria it cannot apply yet are listed in
`notAppliedYet`; take a criterion off that list when its engine lands.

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

---
*Created from the Qt App Template.*
