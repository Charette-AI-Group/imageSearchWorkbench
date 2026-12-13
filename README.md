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

---
*Created from the Qt App Template.*
