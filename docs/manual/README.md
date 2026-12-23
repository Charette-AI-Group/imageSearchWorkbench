# Image Search Workbench — user manual

*For version 0.6.2. **Help > About** shows the version you have.*

Image Search Workbench finds images in your folders by date, camera, likeness, or a
description in words. The app is under development. Today a search applies the folders, the
file types, **File Name Contains**, a date range on the file's modified date, **Duplicates**,
**Like an Image** and **Describe It**. The other criteria can already be set, and the results
say which of them were not applied yet.

## Installing

The app runs on Windows 10 and 11 and needs nothing else installed. It comes in two forms, the
same app in each:

- **The installer**, *ImageSearchWorkbenchSetup* followed by the version, adds the app to the
  Start menu and, if you like, to the desktop. It installs for your Windows account only, so it does not ask for
  administrator rights. To upgrade, close the app and run the newer installer: it replaces the
  old version and keeps your settings. To remove the app, use Windows **Settings > Apps**.
- **The portable app**, *ImageSearchWorkbench.exe*, is one file with nothing to install. Put it
  anywhere, such as a USB stick, and double-click it. It takes a little longer to open.

**The first time, Windows may say it does not recognize the app**, as neither file is signed.
Choose **More info**, then **Run anyway**.

**Removing the app keeps your settings**, in the *Image Search Workbench* folder in *%APPDATA%*, and
the AI model and image index, in the folder of the same name in *%LOCALAPPDATA%*, so installing it
again later picks up where you were. Delete the two folders if you want nothing left; see
[Image Index](#image-index) for how much room the second one takes.

## Starting the app

While the app starts, a splash screen shows its name, version and what it is loading; it
closes as the window appears, about a second later.

The window opens where you left it, at the same size, including maximised. If it was last
used on a monitor that is no longer attached, it comes back on a screen you have.

**Help > User Manual** (F1) opens this manual in a window of its own beside the app. A
**Details** link beside a control, such as the one at the end of the line under **File Name
Contains**, opens it at the part that explains that control. Links within the manual take you to
the part they name. Keep the manual open while you work; asking for it again brings the same
window forward.

To make the manual's text larger or smaller, use **Larger Text** and **Smaller Text** at the top
of its window, or hold Ctrl and press + or -, or turn the mouse wheel. **Normal Size** (Ctrl+0)
goes back to the usual size. The page you are reading stays in view, and the size you choose is
kept for next time.

**Help > App Website**, just below, opens the app's website in your browser. The newest version is
there to download, with a quick start and a shorter manual.

## The two tabs

The tab you are on is shown in bold, with a coloured bar along its top.

### Search Parameters

Set up a search here, in three numbered steps from top to bottom. Only the first is needed: with
a folder chosen, and **File Name Contains** left empty, **Start Search** lists every image in
it. Everything else narrows the search down, and is in force once it says something; there is
nothing to tick on. As you fill in the steps, the status bar at the bottom of the window says
what the search will do, for example *Looks in Holidays and its subfolders (1,307 images) for
images whose name contains "Andy" or "Andie".* While something is missing, it says that instead,
such as *Add at least one search folder.* It says so again when you come back to this tab. When
two things happen at once, the status bar gives both on one line, separated by a semicolon:
*Search parameters reset to their defaults; add at least one search folder.*

| Step | What it does |
|------|--------------|
| **1 Where to Look** | The folders to search. **Add Folders...** adds them, **Remove Selected** and **Clear All** take them away. Removing a folder, or narrowing one to some of its subfolders, takes the images left outside off the **Search Results** tab too, unless a folder still in the list holds them (a parent folder, with **Include Subfolders** ticked for the search); the image you were looking at stays in view, or the next one if it went. Any other change, such as adding a folder or replacing one with another, clears the results altogether (see [Search Results](#search-results)), as does emptying the list (with **Clear All**, by removing the last folder, or with **Reset to Defaults**); a search still running is stopped. Click a folder to select it, Ctrl-click to select several, or Shift-click for a run of them; click an empty part of the list, or anywhere else in the window, to unselect them all. In the folder dialog, pick several folders at once: **Ctrl-click** each one you want, or click the first and **Shift-click** the last to take every folder between. **Double-click** a listed folder (or select it and press Enter) to change it: the folder dialog opens at that folder, so you can pick one or more of its subfolders to narrow the search, go up to a parent folder to widen it, or choose a different folder altogether. What you pick takes the old folder's place. The list is always kept in order by path, with numbers in number order (2 before 10), so folders you add later go where they belong rather than at the end. A folder already in the list is never listed twice. **Images Found**, next to each folder, says how many image files it holds by type, most numerous first, for example `100 jpg, 5 tif, 3 bmp`; hover over it for the total. It shows **Counting...** while a large folder is being counted (the app stays usable meanwhile), **None** when the folder has no files of the listed types, and **Not found** when the folder is not there. The counts follow **Include Subfolders** and **File Types**: change either and the folders are counted again. A long folder path is shortened in the middle to fit; hover over it to see it whole. **Include Subfolders** searches everything below them too. The folders are remembered for next time as soon as you change them. **File Types**, under **More Options**, lists the extensions that count as images, separated by commas; the usual image types are there already. |
| **2 What to Look For** | Optional, like step 3: left as it is, with the name box empty and **Also Search by What Images Show** unticked, the search lists every image in the search folders that step 3 keeps. **File Name Contains**, the large box at the top, keeps images whose file name contains the text you type, with `*`, `?` and `;` for the parts you do not know; see [File Name Contains](#file-name-contains). It works with every kind of search. Under the box, the check box **Also Search by What Images Show** is off at first: the search goes by the file name and the filters of step 3 alone, whatever the pictures show. Tick it to choose one of three kinds of search, one at a time; click a card to choose it, and only its options are shown. Untick it to go back to the file name and the filters alone. **Duplicates** finds images that are copies of each other, even resized or saved again; see [Duplicates](#duplicates). **Like an Image** finds the copies of one picture you choose with **Choose Image...**, or drop on the tab from File Explorer, or images like it; see [Like an Image](#like-an-image). For both, the slider sets how alike images must be, from **Loosely Alike** to **Nearly Identical**, and **More Options** holds the **Method** that compares them; for **Like an Image** it also holds **Maximum Results**, how many of the most alike are listed (5 until you change it), and one more **Method**, for finding [the original of a print](#finding-the-original-of-a-print). **Describe It** finds the images that best match words you type, in English, such as *a red canoe on a lake at sunset*; see [Describe It](#describe-it). Its **More Options** holds **Maximum Results**, how many of the best matches are listed (50 until you change it). Under the options of **Describe It**, and of **Duplicates** and **Like an Image** when their **Method** is **AI Image Embeddings**, the **Image Index** box gets the images ready for them; see [Image Index](#image-index). |
| **3 Narrow It Down** | Optional filters, each folded into one line that says what it is set to: **Date** (*Any date*), **Camera** (*Any camera*) and **Location** (*With or without a GPS location*). A filter that is set stands out in bold and colour, so you can see which ones are in force without opening any. Click a line to open it, and again to close it. In **Date**, **Filter by Date** keeps images from a date range, by the date they were taken (from the camera's EXIF data) or the date the file was last modified. In **Camera**, **Camera Make** and **Camera Model** keep images whose EXIF data contains that text. In **Location**, **Only Images with a GPS Location** keeps geotagged images. |

**Start Search** checks the search first. If something is missing, such as a search folder or
a description, the status bar at the bottom of the window says what to fix. Otherwise the app
remembers your settings for next time and moves to **Search Results**.

When the app opens, it checks that the remembered folders still exist. A folder that is gone,
such as a deleted folder or one on an unplugged drive or network share, stays in the list in
italics with a warning sign, and the status bar says how many were not found. Double-click a missing folder to choose another in its place; the dialog opens at the
closest folder that still exists. **Remove Missing** removes them all at once; leave them if the drive will be back. A search cannot start while a missing folder
is listed.

Everything on this tab is remembered when you close the app. **Add Folders...** and **Choose
Image...** each open where you last chose something with that same button, even after the app was
closed. The first time, they open next to the last folder listed and at the picture in the box;
if there is none, in your Pictures folder.

**Reset to Defaults** puts every step back the way it was when the app was first installed.

### File Name Contains

The large box at the top of step 2 keeps images whose file name contains the text you type: a
whole name such as *IMG_2041.jpg*, or any part of one such as *2041*. Upper and lower case count
as the same. It works with every kind of search.

**Leave it empty to see every image.** With nothing typed, the box keeps every image in the
search folders, so **Start Search** lists them all, narrowed only by any filter you set in
step 3.

Three symbols help when you know only part of a name. The line under the box keeps them in
view, each as a key followed by what it does; point at one for an example, or click **Details**
at the end of the line to come here.

| Symbol | Means | Example |
|--------|-------|---------|
| `*` | Any characters, or none | *Louise\*Francois* finds *Louise and Francois 1998.jpg*, but not *Francois and Louise.jpg* |
| `?` | Exactly one character | *Gr?y* finds *Gray* and *Grey* |
| `;` | Or: either name matches | *Andy;Andie* finds names containing *Andy* and names containing *Andie* |

The symbols can be combined: *IMG_20??;DSC\** finds *IMG_2041.jpg* and *DSC0012.jpg*. The
extension is part of the name, so *\*.png* finds PNG files. Everything else, brackets and dots
included, is matched as typed.

A moment after you stop typing, the right of the line under the box says how many images in the
search folders the name keeps, such as *Matches 2 of 1,307 images*, so you know before searching
whether it finds anything. With the box empty it says *Left empty: all 1,307 images*. Press
**Enter** to start the search. **Recent** lists the last ten names you searched for; pick one to
put it back in the box.

### Duplicates

**Duplicates** finds images in the search folders that are copies of each other: the same
picture saved twice, resized for an email, or saved again in another format. It looks only at
the images the rest of the search keeps, so **File Name Contains**, the file types and the date
filter narrow it as they narrow any search.

On **Search Results** the copies come one after the other, group by group, and images with no
copy are not listed. Under each image, before its name, it says which group and which copy it
is, such as *Group 5 of 120, copy 2 of 3*, and after its name, how big the file is, such as
*2,458 KB*: a copy saved smaller, or at a lower quality, is often the smaller file. Every other
group is shaded so you can see where one ends and the next begins. The status bar says the same of the image in view. A group's first
copy is simply the first in folder order: it is not necessarily the original. The app deletes
nothing by itself. Open, compare and rename the copies as usual, and to delete one you do not
want, right-click it and choose **Delete (Move to Recycle Bin)**. Once only one image of a group
is left, it has no copy any more, so it goes off the list too; its file stays where it is.

The slider sets how alike copies must be; the **Method**, under **More Options**, how they are
compared:

| Method | Finds | What it takes |
|--------|-------|---------------|
| **Perceptual Hash** (the default) | Copies of a picture: resized, saved again at another quality, or in another format such as PNG. A copy cropped even a little is often missed, and one in other colours is not found. | Each image is read once, several hundred a second on a recent computer: under a minute for 10,000 photos. What is read is kept, so the next search reads only new or changed images. |
| **AI Image Embeddings** | The same picture, even edited: cropped a little, or in other colours. Toward **Loosely Alike**, pictures of the same scene, such as shots taken one after another. | No images are read during the search, but they must be indexed first; see [Image Index](#image-index). Images not indexed yet are left out, and the summary says how many. |

- **Start at the default, 90 %.** With **Perceptual Hash** it finds copies and very little else.
  If a group holds pictures that are not copies, move the slider toward **Nearly Identical**.
- **Pictures that differ only in a small detail on the same background**, such as a number or a
  line of text, look like copies to **Perceptual Hash**: a series of scanned forms or of title
  slides may come out as one group. Look at a group before acting on it.
- **A small copy saved at a low quality** can fall short of 90 % with **AI Image Embeddings**;
  **Perceptual Hash** finds it.
- **There is nothing to type** with **AI Image Embeddings**: like **Perceptual Hash**, it
  compares the pictures with each other, by what they show. Finding pictures from words you
  type is **Describe It**.
- **Copies cut to another shape, or prints that were scanned**, are found one picture at a
  time, with **Like an Image**: see
  [Finding the original of a print](#finding-the-original-of-a-print).
- **While it reads**, the summary and the status bar say how far it has got. Starting another
  search stops it; what was read by then is kept.
- **Files that cannot be read as pictures** are left out and counted in the summary.

### Like an Image

**Like an Image** answers *is this picture in my folders already?* Choose the picture with
**Choose Image...**, or drag it from File Explorer and drop it anywhere on the **Search
Parameters** tab, which ticks **Also Search by What Images Show** and chooses **Like an
Image** for you. The picture can be anywhere, such as
a new photo in your downloads; it is compared with the images in the search folders that the
rest of the search keeps, so **File Name Contains**, the file types and the date filter
narrow it as they narrow any search.

On **Search Results** the most alike come first, and under each image, before its name, it says
how alike it is, such as *98 % alike*. When there is none, the summary says so plainly: *No
image at least 90 % like Beach.jpg among the 6,234 images compared.* If the picture itself is
in the search folders it is not listed, or every search would find it; the summary says so.

**Maximum Results**, under **More Options** below the **Method**, sets how many of the most
alike are listed: 5 at first. Set it higher to see more of them, or to 1 for only the closest;
it is remembered for next time. When more images are alike enough than it lets through, the
summary says how many there were, for example *Found 7 images at least 90 % like Beach.jpg;
the 5 most alike are listed*, and a note under it says how many more are not listed.

The slider works as for [Duplicates](#duplicates). The **Method**, under **More Options**, is
chosen apart from the one for **Duplicates**, and each is remembered:

| Method | Finds | What it takes |
|--------|-------|---------------|
| **Cropped or Printed Copy** (the default) | The picture's copies, resized, saved again or in another format, and also the photo it was cropped or printed from, even in other colours. | The first search reads every image, which can take several minutes. What is read is kept; after that, each picture takes a few seconds. |
| **AI Image Embeddings** | The same picture, even edited. Toward **Loosely Alike**, pictures of the same scene. | The images must be indexed first; see [Image Index](#image-index). If the picture itself is not, the AI model looks at it, which takes a second or two. |
| **Perceptual Hash** | The picture's copies, resized, saved again or in another format. One cropped even a little is often missed. | Each image is read once, and what is read is kept; after that, the answer is immediate. |

- **Leave the slider at the default, 90 %.** With **Cropped or Printed Copy**, an exact copy is
  100 % alike and a small one saved at a low quality about 98 %. Shots taken one after another
  can pass 90 % too, so look before you delete.

- **Right-click an image on Search Results** and choose **Find Copies of This Image** to look
  for its copies straight away: it sets **Like an Image** to that image and starts the search,
  with the slider raised to 90 % if it was lower. After a **Duplicates** search it is not
  offered, as each image's copies are listed with it already.
- **A picture the app cannot read** stops the search, and a message says why.

#### Finding the original of a print

A scanned print, or any picture cut from a larger one, no longer has its original's shape, and
its colours have often shifted, so **Perceptual Hash** misses it. **Cropped or Printed Copy**,
the **Method** that **Like an Image** starts with, looks for the picture *inside* each image, at
different sizes and places, whatever its colours, and also turned a quarter in case the print
was scanned sideways. **Duplicates** does not offer it: it takes one picture at a time.

- **Leave the slider at 90 %.** A print and its original usually come out at 93 to 99 % alike;
  other photos stay below about 80 %, even of the same person or place. If nothing is found and
  you expected something, try 85 %, and compare what is listed yourself.
- **The first search reads every image** in the search folders, which takes minutes: about 13
  for 30,000 photos on a hard drive. The summary and the status bar say how far it has got.
  What it has read is kept, even if you close the app or start another search meanwhile, so it
  carries on from there; after that, each picture takes a few seconds.
- **It finds images that show as much as the picture, or more.** Starting from the whole photo,
  it does not find a print cut from it: start from the print instead.
- **It does not find** a print scanned upside down, in mirror image or at a slant, a very tight
  crop (less than about half the photo's width and height), or a picture cut from a very wide
  panorama.

### Describe It

**Describe It** finds pictures from words: type what is in the picture, in English, such as
*a red canoe on a lake at sunset*, *a birthday cake with candles* or *a snowy mountain*, and
press **Start Search** or **Enter**. The AI model that indexes the images reads the words and
compares them with what it saw in each image, so the images must be indexed first; see
[Image Index](#image-index). It compares the whole picture and each of its nine parts, so a
canoe in a corner of a lake photo counts as much as a close-up of one. Like every search, it
looks only at the images that **File Name Contains**, the file types and the date filter keep.

On **Search Results** the best match comes first, then the next best, down to the number
**Maximum Results** sets: 50 at first, under **More Options**, and remembered for next time.
The summary says how many were compared, for example *The 50 images that best match "a red
canoe", of 6,234 compared, the best first.*

- **The list is always full.** **Describe It** does not decide which images show what you
  typed: it puts them in order of how well they match. The first few are the ones to look at;
  the last ones may not show it at all, more so when few of your images do.
- **Describe it as a caption would.** A few plain words about what is in view work best:
  *two children on a beach*, *an old black and white photo of a house*. Names of people or
  places it cannot know, such as *Louise* or *our cottage*, do not help.
- **Write in English.** The model learned from English captions; words in other languages
  match poorly. A sentence or two is plenty: words past about the sixtieth are not read.
- **Images not indexed yet are left out**, and a note in the summary says how many; **Index
  Images** indexes them.
- **The first time**, **Describe It** needs a part of the AI model that reads words, its text
  half (255 MB), on top of the part that looks at pictures. With **Describe It** chosen, the
  **Image Index** box says when it is not downloaded yet, and **Index Images** asks before
  downloading it. Until then, a search says what to do.
- **Your words stay on your computer**, as your images do: the model runs here.

### Image Index

**AI Image Embeddings** and **Describe It** compare what images show, not their names. For
that, an AI model that runs on your computer first looks at each image and keeps a
fingerprint of what it shows: a list of numbers, not words. It looks at the whole picture and
at nine overlapping parts of it, so something that fills only part of a photo, such as a car
or a face, can still be found. The fingerprints are kept in the image index, so an image is
looked at only once; later, only new or changed images are indexed.

- **Duplicates** and **Like an Image**, when their **Method** is **AI Image Embeddings**,
  compare the fingerprints of the images with each other: there is nothing to type.
- **Describe It** compares them with the words you type; see [Describe It](#describe-it).

When one of these is chosen in step 2, the **Image Index** box under its options says how
many images in the search folders are indexed, for example *4,812 of the 6,242 images in the
search folders are indexed.* **Index Images** indexes the rest.

- **The first time**, the app asks before downloading the AI model, CLIP ViT-B/32 (352 MB),
  from huggingface.co. It is downloaded once, and checked to be exactly the published file.
  From then on it works offline. Your images are never sent anywhere. With **Describe It**
  chosen, the box also says when the model's text half (255 MB) is not here yet, and **Index
  Images** downloads it in the same way, first.
- **While it works**, the box shows how many images are done and about how long is left. You
  can go on using the app meanwhile, on either tab. Expect about 5 images a second on a recent
  computer, so roughly 20 minutes for 6,000 images; a large collection is best indexed
  over a few sittings, with **Stop** in between.
- **Stop** stops once the image in hand is indexed. Nothing done is lost: **Index Images**
  carries on from there, today or another day. Closing the app stops it the same way.
- **A file that is not a picture**, or is damaged, is passed over and counted apart; it is
  tried again only once the file changes.

The model and the index are kept in the *Image Search Workbench* folder in
*%LOCALAPPDATA%*: 352 MB for the model, 255 MB more for its text half once **Describe It** has
asked for it, and about 10 KB for each image indexed (about 1 GB for 100,000 images).
Deleting that folder frees the room; the model is downloaded again, and the images indexed
again, the next time **Index Images** is pressed.

### Search Results

The summary of the last search is at the top: what it asked for, how many images it found, and
anything it could not apply yet. Below it, the images it found, in folder order; a
**Duplicates** search lists them group by group instead (see [Duplicates](#duplicates)), and
a **Like an Image** search the most alike first (see [Like an Image](#like-an-image)), and
a **Describe It** search the best match first (see [Describe It](#describe-it)).
Right-clicking an image offers **Open Image Location in File Explorer**, **Rotate Left**,
**Rotate Right** and **Delete (Move to Recycle Bin)**, all described below, and **Find Copies of
This Image** unless the search was **Duplicates** (see [Like an Image](#like-an-image)).
The tab only ever shows the search that **Search Parameters** asks for. Change anything there
after a search, such as a folder, the name to look for or a filter, and the results are
cleared, summary and all; a search still running is stopped. The status bar adds *search
results cleared* to what it says the search will now do, and this tab says *The search
parameters have changed since the last search, so its results were cleared*. Click **Search
Again** under that line to search as **Search Parameters** is set now; if something is
missing, that tab comes forward and the status bar says what. Changing the form back does not
bring the results back: search again.

One change keeps them: asking for part of the same folders. Removing a search folder, or
narrowing one to some of its subfolders, takes the images left outside off this tab, and the
summary says how many went; after a **Duplicates** search, an image whose copies all went goes
too. When none is left, the tab clears all the same and says so, for example *None of the 1,717
images found are in the search folders now, so the search results were cleared*. Clearing the
search folders clears the tab too.

- **Every image is as wide as the panel**, one under the other, with its file name underneath.
  After a search by what images show (**Also Search by What Images Show** ticked: **Duplicates**,
  **Like an Image** or **Describe It**), the name is followed by the file's size, as File
  Explorer's **Size** column gives it, such as *IMG_2041.jpg · 2,458 KB*. Scroll down to go
  through them. Each image is fitted to a 4:3 frame, never taller than the
  panel, so a whole picture is always in view; portrait pictures sit in the middle of theirs.
  Widening the window widens the images.
- **Step through the images with the scroll bar.** Its up and down arrows move exactly one image,
  putting the top of the next (or previous) image at the top of the panel; clicking above or below
  the slider moves a page of whole images the same way. If you scrolled part-way into an image
  with the mouse wheel, the up arrow first brings that image's top back into place. The wheel
  and dragging the slider still scroll smoothly.
- **Pictures load as you scroll.** A file icon shows briefly until a picture has been read.
  Pictures far from where you are scrolled are let go again, so a long list of results never
  uses too much memory.
- **Hover** over an image to see its full path.
- **Rename** an image whose name does not match what it shows: select it, then click its name (or
  press **F2**). Only the name is edited; the extension, such as `.jpg`, stays as it is and is
  shown beside the box. As you type, the line above the box says whether the name can be used:
  if another file in the same folder already has it, that is shown in red, and **Enter** does not
  rename until you change it. **Enter** renames the file; **Esc** keeps the old name. Clicking
  elsewhere renames too, unless the name has a problem, in which case the old name stays and the
  status bar says why. Changing only capitals and small letters (`img` to `IMG`) is allowed. If
  Windows refuses the rename (the image is open in another program, say), a message explains why.
- **Double-click** an image, or select it and press Enter, to open it in the program Windows
  uses for that kind of file. Set that program in Windows Settings > Apps > Default apps.
- **Right-click** an image and choose **Open Image Location in File Explorer** to open the
  folder it is in, with the image selected, as File Explorer's own **Open file location** does:
  to move or copy it, for example. An image moved or deleted since the search cannot be shown,
  and a message says so.
- **Rotate** an image that lies on its side: right-click it and choose **Rotate Left** or **Rotate
  Right**, for a quarter turn. This changes the file on the drive, so the image is the right way up
  in other programs too. No quality is lost, however often you rotate, and the date taken and
  camera details stay. To undo a rotation, rotate the other way. **JPEG**, **TIFF**, **PNG** and
  **BMP** images can be rotated; for other types the two commands are gray, as saving a WebP again
  would lose quality, and the app cannot save GIF or HEIC. A few files are refused with a message
  that says why, such as a TIFF that is compressed or has several pages, or a file marked
  read-only.
  - A JPEG is turned by a note in the file that says which way up it goes, as cameras do it.
    File Explorer, Windows Photos and web browsers go by it; a few old programs do not, and show
    the photo as it was.
  - The file's **Date modified** becomes today, which matters if you search by that date. The
    image also has to be indexed again for **Describe It** and **AI Image Embeddings**: click
    **Index Images**.
  - Rotating one copy but not the other can keep **Duplicates** from matching them next time.
- **Delete** an image: right-click it and choose **Delete (Move to Recycle Bin)**. It goes at once,
  without asking, as you can bring it back: open the **Recycle Bin**, right-click the image and
  choose **Restore**. The next image takes its place here. The app never deletes an image for good:
  where there is no Recycle Bin, as on a network drive or a USB stick, it leaves the image alone
  and a message says so. An image open in another program has to be closed there first.
- **Many results come in pages of 500**, like the results of a web search. Under the images, a
  row of page buttons says which images the page holds (*Images 501–1,000 of 2,345*) and takes you
  to another page: click a page number, or **‹ Previous** and **Next ›**. The page you are on is
  the pressed button. With many pages, the first and last are always there with the pages around
  the one you are on, and `…` stands for the pages in between. A new search starts at page 1.
  With 500 images or fewer there are no page buttons.
- **The status bar says which image you are looking at**, counted in all the images found rather
  than in its page: *Currently viewing image 602 of 1,298*. It changes as you scroll, and when you
  go to another page. (With the images in a row across the panel, it gives the ones on screen:
  *Currently viewing images 601–612 of 1,298*.) After a **Duplicates** search it counts by
  group instead: *Currently viewing group 5 of 120, copy 2 of 3*.
- Up to 100,000 images are listed. If more matched, the summary says how many, and that only the
  first 100,000 are listed; narrow the search to see the rest.
- Images the app cannot preview (HEIC, for example) show a plain file icon, and still open on
  a double-click.
- A folder that could not be read is named in the summary, since its images may be missing.
