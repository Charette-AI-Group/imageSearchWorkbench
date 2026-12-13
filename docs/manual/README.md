# Images Search Tool — user manual

Images Search Tool finds images in your folders by date, camera, likeness, or a
description in words. The app is under development: you can set up a search and start it,
but the searching itself is still being built, so the **Search Results** tab shows what you
asked for rather than a list of matching images.

The window opens where you left it, at the same size, including maximised. If it was last
used on a monitor that is no longer attached, it comes back on a screen you have.

## The two tabs

The tab you are on is shown in bold, with a coloured bar along its top.

### Search Parameters

Set up a search here. The sections are ticked on and off independently. A section that is
ticked off is greyed out and plays no part in the search.

| Section | What it does |
|---------|--------------|
| **Search Folders** | The folders to search. **Add Folder...** adds one, **Remove Selected** and **Clear All** take them away. **Include Subfolders** searches everything below them too. The folders are remembered for next time as soon as you change them. **File Types** lists the extensions that count as images, separated by commas. |
| **Date and EXIF Data** | **Filter by Date** keeps images from a date range, by the date they were taken (from the camera's EXIF data) or the date the file was last modified. **Camera Make** and **Camera Model** keep images whose EXIF data contains that text. **Only Images with a GPS Location** keeps geotagged images. |
| **Similar or Duplicate Images** | Finds duplicates within the search folders, or images that look like a reference image you choose. **Method** picks how images are compared, and **Similarity** sets how alike they must be. |
| **Search by Text Description (AI Model)** | Finds images matching a description such as *a red canoe on a lake at sunset*, using the AI model you pick, keeping the best matches up to **Maximum Results**. |

**Start Search** checks the search first. If something is missing, such as a search folder or
a description, the status bar at the bottom of the window says what to fix. Otherwise the app
remembers your settings for next time and moves to **Search Results**.

When the app opens, it checks that the remembered folders still exist. A folder that is gone,
such as a deleted folder or one on an unplugged drive or network share, stays in the list in
italics with a warning sign, and the status bar says how many were not found. **Remove Missing** removes them
all at once; leave them if the drive will be back. A search cannot start while a missing folder
is listed.

Everything on this tab is remembered when you close the app.

**Reset to Defaults** puts every section back the way it was when the app was first installed.

### Search Results

Lists the criteria of the last search. Matching images will be listed here once searching is
built.
