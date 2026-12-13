# Image Search Workbench — user manual

Image Search Workbench finds images in your folders by date, camera, likeness, or a
description in words. The app is under development. Today a search applies the folders, the
file types, **File Name Contains**, and a date range on the file's modified date. The other
criteria can already be set, and the results say which of them were not applied yet.

The window opens where you left it, at the same size, including maximised. If it was last
used on a monitor that is no longer attached, it comes back on a screen you have.

## The two tabs

The tab you are on is shown in bold, with a coloured bar along its top.

### Search Parameters

Set up a search here. The sections are ticked on and off independently. A section that is
ticked off is greyed out and plays no part in the search.

| Section | What it does |
|---------|--------------|
| **Search Folders** | The folders to search. **Add Folders...** adds them, **Remove Selected** and **Clear All** take them away. In the folder dialog, pick several folders at once: **Ctrl-click** each one you want, or click the first and **Shift-click** the last to take every folder between. **Double-click** a listed folder (or select it and press Enter) to change it: the folder dialog opens at that folder, so you can pick one or more of its subfolders to narrow the search, go up to a parent folder to widen it, or choose a different folder altogether. What you pick takes the old folder's place in the list, in the same order. A folder already in the list is never listed twice. **Include Subfolders** searches everything below them too. The folders are remembered for next time as soon as you change them. **File Types** lists the extensions that count as images, separated by commas. |
| **Date and EXIF Data** | **Filter by Date** keeps images from a date range, by the date they were taken (from the camera's EXIF data) or the date the file was last modified. **Camera Make** and **Camera Model** keep images whose EXIF data contains that text. **File Name Contains** keeps images whose file name contains the text you type: a whole name such as *IMG_2041.jpg*, or any part of one such as *2041*. Upper and lower case count as the same. Leave it empty to accept any name. **Only Images with a GPS Location** keeps geotagged images. |
| **Similar or Duplicate Images** | Finds duplicates within the search folders, or images that look like a reference image you choose. **Method** picks how images are compared, and **Similarity** sets how alike they must be. |
| **Search by Text Description (AI Model)** | Finds images matching a description such as *a red canoe on a lake at sunset*, using the AI model you pick, keeping the best matches up to **Maximum Results**. |

**Start Search** checks the search first. If something is missing, such as a search folder or
a description, the status bar at the bottom of the window says what to fix. Otherwise the app
remembers your settings for next time and moves to **Search Results**.

When the app opens, it checks that the remembered folders still exist. A folder that is gone,
such as a deleted folder or one on an unplugged drive or network share, stays in the list in
italics with a warning sign, and the status bar says how many were not found. Double-click a missing folder to choose another in its place; the dialog opens at the
closest folder that still exists. **Remove Missing** removes them all at once; leave them if the drive will be back. A search cannot start while a missing folder
is listed.

Everything on this tab is remembered when you close the app.

**Reset to Defaults** puts every section back the way it was when the app was first installed.

### Search Results

The summary of the last search is at the top: what it asked for, how many images it found, and
anything it could not apply yet. Below it, the images it found, in folder order.

- **Every image is as wide as the panel**, one under the other, with its file name underneath.
  Scroll down to go through them. Each image is fitted to a 4:3 frame, never taller than the
  panel, so a whole picture is always in view; portrait pictures sit in the middle of theirs.
  Widening the window widens the images.
- **Pictures load as you scroll.** A file icon shows briefly until a picture has been read.
  Pictures far from where you are scrolled are let go again, so a long list of results never
  uses too much memory.
- **Hover** over an image to see its full path.
- **Double-click** an image, or select it and press Enter, to open it in the program Windows
  uses for that kind of file. Set that program in Windows Settings > Apps > Default apps.
- At most 1000 images are listed. If more matched, the summary says how many and that the first
  1000 are shown.
- Images the app cannot preview (HEIC, for example) show a plain file icon, and still open on
  a double-click.
- A folder that could not be read is named in the summary, since its images may be missing.
