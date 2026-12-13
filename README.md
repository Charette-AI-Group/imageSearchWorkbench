# Images Search Tool

Desktop tool for custom image search

## One-time setup

```powershell
cd W:\projects\26imagesSearchTool
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Daily workflow

```powershell
cd W:\projects\26imagesSearchTool
.\.venv\Scripts\Activate.ps1
images-search-tool
```

Or without the script entry point:

```powershell
python -m imagesSearchTool.main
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
| Entry | `src/imagesSearchTool/main.py` | Start `QApplication`, show main window |
| Config | `src/imagesSearchTool/appConfig.py` | Paths, defaults, app metadata |
| UI | `src/imagesSearchTool/ui/` | Widgets and dialogs only |
| Services | `src/imagesSearchTool/services/` | Business logic (no Qt widgets) |
| Models | `src/imagesSearchTool/models/` | Plain Python data types |

See `AGENTS.md` for architecture and naming conventions (for you and AI agents).

## The two main tabs

The window is a `FullWidthTabWidget` (`ui/widgets/`), with the open tab highlighted
by `ui/widgets/tabStyling.py`: the open tab is bold, has an accent bar along its top
in the palette's highlight colour, and opens into its page.

- **Search Parameters** (`ui/searchParameters/searchParametersView.py`): one section per
  kind of search. **Start Search** checks the parameters (`services/searchParametersService.py`),
  remembers them for the next launch, and hands them to the results tab.
- **Search Results** (`ui/searchResults/searchResultsView.py`): shows what was asked for.
  The search engines themselves are not built yet.

## Adding a search option

The app is a development platform, so each option is self-contained:

1. **Model**: add a dataclass with an `enabled` field to `models/searchParameters.py`,
   and a field for it on `SearchParameters`.
2. **Service**: add its checks to `problemsWith`, its summary line to `describe`, and a
   converter in `fromJson` for any field that is not a plain JSON value.
3. **UI**: write a `SearchSection` subclass under `ui/searchParameters/`, with `loadFrom`
   and `applyTo`, and add it to `SearchParametersView.buildSections`.
4. **Tests**: extend `tests/searchFixtures.py::everythingSet`; the round-trip tests then
   cover the new controls and their persistence.

---
*Created from the Qt App Template.*
