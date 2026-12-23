"""Application configuration — paths, defaults, and metadata."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from imageSearchWorkbench import __version__

appName = "Image Search Workbench"
# Under the name on the splash screen.
appTagline = "Desktop Tool for Custom Image Search"
# Set this to 1 to start straight into the window, with no splash screen.
noSplashEnvVar = "IMAGE_SEARCH_WORKBENCH_NO_SPLASH"
appVersion = __version__
organizationName = "Charette-AI-Group"

# Help > About contents
editorName = "Francois Charette, PhD"
aiAgentName = "Claude - Opus 5"
copyrightHolder = "Charette AI Group, LLC"
# createNewApp rewrites the package name throughout, so this follows the repo
# it actually creates without anyone having to remember to edit it.
repoUrl = "https://github.com/Charette-AI-Group/imageSearchWorkbench"
# Help > App Website: docs/index.html, served by GitHub Pages.
websiteUrl = "https://charette-ai-group.github.io/imageSearchWorkbench/"

# Donate button, shared across the Charette AI Group applications so they look
# like they come from the same place.
donateUrl = "https://www.paypal.com/donate/?hosted_button_id=FEM4WLD7LHY36"
donateColour = "#f0b232"
donateTextColour = "#1f1e1b"
donatePressedColour = "#d9991f"

# Where docs/ is: the checkout or, in the packaged app, the folder PyInstaller
# puts its files in. The resources sit beside this file in both.
projectRoot = (Path(sys._MEIPASS) if getattr(sys, "frozen", False)
               else Path(__file__).resolve().parents[2])
resourcesDir = Path(__file__).resolve().parent / "resources"
# Drawn by tools/makeIcons.py. The app runs without one if it is missing.
iconFile = resourcesDir / "imageSearchWorkbench.ico"
# Windows files a window's taskbar button under this. Without its own, a window
# started by pythonw.exe (as runApp.cmd does) is filed under Python and shows
# Python's icon, not this app's.
appUserModelId = f"{organizationName}.ImageSearchWorkbench"

# Help > User Manual. The copy in the checkout is what a new app has, and it is
# enough: the menu item works from the first run rather than being a promise.
manualPath = projectRoot / "docs" / "manual" / "README.md"
# Publishing is opt-in. Set this once the manual is pushed somewhere that
# renders markdown - GitHub shows screenshots that a local .md opened in an
# editor does not - and the published copy becomes the preferred one, with the
# local copy as the offline fallback. Left empty it stays local and no network
# request is made at all, which is the honest default: a new app has nothing
# published yet, and deriving a URL from repoUrl would hand most apps an
# address that 404s and a wait to discover it.
#     manualUrl = f"{repoUrl}/blob/main/docs/manual/README.md"
manualUrl = ""
# How long to wait for the published copy before falling back to the local one.
manualTimeoutSeconds = 3.0
# The manual's text size in points, when it is shown by the app. The app's own
# 9 pt is fine for labels but small for reading pages of it, so it starts
# larger; the reader can change it, and the size chosen is remembered.
manualTextSize = 13
manualTextSizeRange = (9, 28)

appDataDir = Path(os.environ.get("APPDATA", str(Path.home()))) / appName
settingsFile = appDataDir / "settings.ini"
# Where settings lived under the app's earlier names, newest first. On the
# first start under this name the newest one found is copied over once.
legacySettingsFiles = [appDataDir.parent / "Images Search Tool" / "settings.ini"]
# Large files made or fetched on this computer, kept out of the roaming profile:
# the AI models, and the image index built with them.
localDataDir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / appName
modelsDir = localDataDir / "models"
imageIndexDir = localDataDir / "imageIndex"
windowTitle = appName
defaultWindowWidth = 1000
defaultWindowHeight = 760

# How long closing the app waits for the startup folder check to end. A
# vanished network share can stall that check; closing must not hang on it.
folderCheckWaitMilliseconds = 5000

# Search Results film strip. "vertical": the summary on top and every image as
# wide as the tab, scrolling down through them. "horizontal": the summary on the
# left and a row of thumbnails that share its width, scrolling once they reach
# the minimum size.
filmStripOrientation = "vertical"
imagesPerPage = 500  # images in the film strip at once; page buttons under it reach the rest
# Images listed at most, in pages; the summary says how many matched. Only their
# paths are kept, but a search of a whole drive must not take all the memory.
maxListedResults = 100_000
thumbnailLoadSize = 192  # px, the largest square thumbnail in a horizontal row
filmStripMinThumbnail = 80  # px
# Pictures are read as they come on screen and let go when scrolled far away;
# this caps the memory the decoded ones may take at once.
thumbnailMemoryMegabytes = 256
resultsSummaryWidth = 320  # px, the summary's column beside a horizontal row

# File Name Contains. Its count of matching names waits for typing to pause; the
# names it counts are listed once and reused while the search folders stay the
# same, for this long, so a rename or a new file shows up soon enough.
recentFileNames = 10  # names remembered for the Recent button, the latest first
nameCountPauseMilliseconds = 400
nameListLifetimeSeconds = 60.0

# Image index: what each image shows, as the numbers an AI model gives for it,
# kept so Like an Image and Describe It can compare every image without reading
# it again. Each image is described whole, then as a grid of half-size tiles
# overlapping by half (3 gives 3 x 3), so an object filling only part of a
# picture is still found. Pictures are read with their shortest edge at
# indexReadEdge px, twice the model's 224, so a half-size tile keeps its detail.
indexTileGrid = 3
indexReadEdge = 448
# Cores the model runs on. It gains little past 8 (measured on 32 cores: 5 images a
# second at 8 threads, 5.5 at 31), so more would only slow the rest of the computer.
indexThreads = max(1, min(8, (os.cpu_count() or 2) - 1))
indexSaveEveryImages = 20  # a stopped job loses no more than this
indexProgressSeconds = 0.5  # how often the progress line is brought up to date
# How long closing the app waits for describing or downloading to stop. Either
# stops within a second, unless the network has stalled mid-download: then the
# wait outlasts the download's own timeout, so the thread ends before the app.
indexStopWaitMilliseconds = 20000
modelDownloadTimeoutSeconds = 15
