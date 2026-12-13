# Images Search Tool — user manual

Images Search Tool finds images in your folders by date, camera, likeness, or a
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
| **Search Folders** | The folders to search. **Add Folder...** adds one, **Remove Selected** and **Clear All** take them away. **Double-click** a listed folder (or select it and press Enter) to change it: the folder dialog opens at that folder, so you can pick one of its subfolders to narrow the search, go up to a parent folder to widen it, or choose a different folder altogether. The new folder takes the old one's place in the list. **Include Subfolders** searches everything below them too. The folders are remembered for next time as soon as you change them. **File Types** lists the extensions that count as images, separated by commas. |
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

Shows a film strip of the images the last search found, in folder order, down the left side of
the tab, with what the search asked for beside it.

- **The strip sizes itself.** It runs the full height of the tab, and the thumbnails share that
  height, so a few images show large and many show smaller. Once they would get too small to
  recognise, they stop shrinking and a scroll bar appears beside the strip instead. Making the
  window taller, or maximising it, enlarges them and fits more in before it scrolls.
- **Hover** over an image to see its full path.
- **Double-click** an image, or select it and press Enter, to open it in the program Windows
  uses for that kind of file. Set that program in Windows Settings > Apps > Default apps.
- At most 1000 images are listed. If more matched, the summary says how many and that the first
  1000 are shown.
- Images the app cannot preview (HEIC, for example) show a plain file icon, and still open on
  a double-click.
- A folder that could not be read is named in the summary, since its images may be missing.
