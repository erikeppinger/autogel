# Welcome

autogel finds the lanes and bands in a picture of a gel or blot, tells you how big each band
is and how much is in it, and saves the results as a table and a picture.

You go through the panel on the right from top to bottom:

1. **Image** – open your picture
2. **Lanes** – autogel marks the lanes
3. **Bands** – autogel marks the bands
4. **Marker** – tell autogel which lane holds your ladder
5. **Results** – save the table and the picture
6. **Figure** – a clean picture for your lab book or a talk, with names, texts and arrows

Each step opens when it is next. A finished step shows a green ✓ and a short summary (for
example *10 lanes*); the step that is next has a blue number. Click a step's title to fold it
away or open it again. The blue button in each step is the main action.

**Undo:** **↶ Undo** at the top (or Ctrl+Z, ⌘Z on a Mac) takes back the last change to lanes,
bands, the ladder or the figure labels, up to 50 steps. Opening or turning a picture starts
afresh.

You can correct anything autogel did, directly in the picture. Nothing is changed in your
original file.

**Easy and Expert:** Easy shows only what you need for most gels. Expert shows more settings.
Switch at the top of the panel; autogel remembers your choice.

**Your window layout is kept:** the size of the window and how wide you made the panels are
restored at the next start. If something ends up in the wrong place, choose
**Help ▸ Reset window layout** and start autogel again.

**Where am I?** The blue line at the top always says what autogel is doing or has just done.
**Log** lists every step for this gel.

# Good pictures

The better the picture, the better the numbers.

- **Use the original file from the imaging device** (usually a .tif file). Pictures saved as
  .jpg or .png, and screenshots, have lost detail and often have their brightness changed.
- **Avoid overexposed bands.** If a band is pure white in the middle, its amount is too low in
  the results. autogel marks the overexposed spots with **red dots** on the picture, and such
  bands are marked *saturated* and shown **red in Results**. Take a shorter exposure if you want to measure them. Two
  overexposed bands close together can also run into one another, so autogel cannot tell
  them apart.
- **Include the wells** (the pockets at the top) in the picture.
- autogel reads what the imaging device saved in the file (for example the exposure time) and
  puts it in the report. It warns you when a picture was converted and has lost detail.
- Straight, evenly run lanes give the best results. Smiling or crooked gels work too, but check
  the lanes.

# Step 1: Open your picture

- Click **Open image…** and choose your file. Dragging the picture onto the window or
  *File ▸ Open* works too.
- autogel turns the picture so the lanes run from top to bottom with the wells at the top, and
  straightens it if it is slightly tilted.
- **If it is the wrong way round**, use **Rotate 90°**, **Flip ↔** or **Flip ↕**.
- Dark bands on a light background (for example Coomassie-stained gels) are recognised
  automatically.
- **Show reversed** swaps dark and light on the screen only – handy if you are used to dark
  bands on a light gel. The analysis does not change, and autogel remembers your choice.
  (Don't use *dark bands (Coomassie)* in Expert mode for this: that changes the analysis, and
  on a gel with bright bands it makes the wells look like bands.)

Several pictures of the same gel or membrane (for example the marker under white light and the
bands in the dark) can be combined with **Add image…**.

# Step 2: Lanes

- Type the **number of lanes** (count your ladder lanes too), then click **Detect lanes**.
  If you leave it at *ask*, autogel counts them and asks you to check.
- Each lane is drawn as a box with its number at the top. Lanes can be different widths, for
  example a narrow ladder lane next to wide sample lanes.
- **Two gels in one picture** (side by side or one above the other): set **gels side by side**
  or **gel rows** first.
- **The picture also shows the tray?** Its edges can be mistaken for wells or bands. Click
  **Mark the gel area…** and drag a box around the gel itself, with the wells inside and the
  tray edges outside. autogel then looks for lanes and bands only in that box. If a lane is
  missing, drag a corner of the box. To analyse the whole picture again, untick
  **only the gel**.

**To correct a lane**, use the buttons under **Detect lanes**:
- **Move / resize**, then click a lane box in the picture and drag it, or drag its edges
  (Shift+click selects several).
- **Draw**, then drag a new box in the picture.
- **Delete selected** removes the selected box(es).

Changes take effect half a second after you stop.

**The white line under the wells** shows where autogel thinks the wells end: bands are looked
for below it, and positions are measured from it. If it sits in the wrong place (for example
in the middle of tall wells), drag it up or down. Bands above it disappear; if you moved it up,
click **Detect bands (all lanes)** again.

# Step 3: Bands

- Click **Detect bands (all lanes)**.
- Each band gets a box. **Yellow**: a band. **Grey**: autogel is unsure about it – have a look.
  **Green**: suggested by the AI. **Pink**: drawn by you.
- **Next band to check ▸** takes you to each grey box in turn (the most doubtful first), then
  to the AI's suggestions. Keep the box, move it, or press Delete, then click again.
- **AI second opinion** lets a trained helper check the bands and suggest ones that were
  missed (shown in green). It runs on your computer; the picture is not sent anywhere. The
  first time, it asks before downloading what it needs.

**To correct a band:** use **Move / resize**, **Draw** and **Delete selected** in this step, as for
lanes. A band's box height is the part that is measured.

**The lane graph** at the bottom shows the brightness along the lane (summed across its width)
against the position down the gel; each peak is a band. Hover over a peak to see which band it
is. Use the arrow keys or the mouse wheel over the graph to go from lane to lane.
**Copy graph** puts it on the clipboard; **Word**, **PowerPoint** and **Excel** beside it put
it straight into the open file. Select several lanes in the picture (Shift+click) to get their
graphs one below the other.

# Step 4: Marker (ladder)

With a ladder, autogel can tell you the size of every band – and, if the ladder's datasheet
lists the amount per band, roughly how much is in each band.

- Choose your **ladder** from the list. **Suggest ladder** compares the bands in your marker
  lane with the ladders autogel knows and proposes the best matches.
- Enter the **marker lane(s)**, for example `1` or `1, 12`. With a ladder at both sides, sizes
  in the middle are more accurate.
- Click **Calibrate & quantify**. If you change the ladder, the sizes or the marker lanes
  afterwards, autogel calibrates again by itself: the picture, the table and the figure all
  show the new sizes.
- autogel matches the ladder bands with the sizes, even if a band is missing or an extra spot
  was detected. It tells you what it assumed – check that the sizes look right.
- For protein ladders, choose the entry for your gel type (for example *Bis-Tris MOPS*): the
  same ladder runs differently in different gels.

**Your ladder is not in the list?** Click **Ladders…** to add it from its datasheet. You can
also share it so it is included for everyone.

# Step 5: Results

- **Export…** saves:
  - a table with every band (lane, size, amount, brightness) that opens in Excel
  - the picture with lanes and bands drawn on it
  - a short report of everything that was done, so you can repeat it later
  - a ready-made methods paragraph (see below)
- **Copy methods text** puts a paragraph on the clipboard that describes how this gel was
  analysed, for your lab book, thesis or paper. It uses the settings and numbers autogel really
  used, names the program versions that calculated them, and mentions what you changed by hand. Paste it with Ctrl+V and adjust the wording.
- **Save session…** keeps your work including all corrections, so you can open it again with
  **Open session…**.
- **Batch** analyses more pictures with the same settings. Every picture gets the same number
  of lanes and the same marker lanes, so put only gels with the same layout in one batch.
  **Cancel** stops after the gel that is running; the gels done so far are kept.
- **Gels with different layouts:** click **Make sample sheet…** and choose the pictures.
  autogel saves an Excel sheet with one row per gel, already filled in with the current
  settings. Change the rows of gels that differ (number of lanes, marker lanes, ladder, lane
  names), save it, then click **Batch with sample sheet…**.

**Comparing gels with each other:** load the same reference sample on every gel and enter its
lane as **reference lane** (under *Compare lanes*, or in the sample sheet). Every band is then
shown relative to the same band in the reference sample. Because each gel is compared with its
own reference, differences in staining or exposure between gels cancel out. A batch puts all
gels side by side in one table (page *compare across gels* of the batch's Excel file).

# Step 6: Figure for the lab book

Turn the analysed gel into a clean picture for your lab book, a talk or a paper.

- **Lane names** appear above the lanes (type them under *names* in step 2). Long names are
  slanted automatically so they don't overlap. To move one, click **figure labels** in the layer
  list and drag its yellow ring. To turn it, select it and set the **angle**,
  for example 45 for slanted names. To leave one out, select it and press Delete.
- **Add text:** type the text, click **Add text**, then drag it where it belongs. It can be
  turned like a lane name.
- **Add arrow:** click it, then drag from where the arrow starts to where it should point.
- **Size, colour and bold:** select a lane name or text (or an arrow, for its colour), then
  change **size**, **colour** or **bold**. The colours stay distinguishable for colour-blind
  readers; *automatic* means black on a white figure and white on the dark gel. A new text gets
  the settings shown when you add it.
- **Font:** one font for the whole figure (journals usually ask for Arial or Helvetica); only
  fonts installed on your computer are offered.
- Choose what to show: lane names, ladder sizes, band boxes, **dark bands on white** (as in
  most publications), **only the lanes** (leaves out the tray around the gel), the text size
  of the whole figure and the font.
- **Band sizes:** select bands in the picture (step 3: **Move / resize**, then click a band;
  Shift+click for several) and click **Size labels for selected bands**. Their sizes appear
  beside them in the figure and follow the ladder if you change it. **Remove** takes them all
  off again.
- **Preview** shows the figure exactly as it will be saved, with every angle.
- **Save figure…** saves a picture (.png, full resolution) and a second file (.svg) in which
  every name, size, text and arrow can still be changed. In PowerPoint: *Insert ▸ Pictures*,
  choose the .svg, then right-click ▸ *Convert to Shape*.

- **Copy figure** puts the figure on the clipboard: paste it with Ctrl+V (⌘V on a Mac) into
  Word, PowerPoint, Excel, OneNote or your electronic lab notebook.
- **Insert into Word, PowerPoint or Excel** (one button each) puts it straight into the open
  file: Word at the cursor, PowerPoint on a new slide after the current one, Excel at the
  selected cell. If that does not work (the program is not open, or your computer does not
  allow it), the figure is still on the clipboard, so you can paste it yourself.
- If another program is using the clipboard at that moment, autogel says so: just try again.

Your texts, arrows and moved names are kept when you save the session.

# Western blots and RNA gels

- **Western blots:** under **Compare lanes** (Expert) you can compare each lane with a
  loading control (for example actin or GAPDH) or with the total signal of the lane, and show
  every lane relative to a reference lane.
- **RNA gels:** tick **RNA integrity** to see the ratio of the two large ribosomal RNA bands and
  how much of the RNA is broken down.

# When something looks wrong

| What you see | What to do |
|---|---|
| Lanes run sideways | Click **Rotate 90°** |
| Too many or too few lanes | Type the right **number of lanes** and click **Detect lanes** again, or correct the boxes by hand |
| Lanes have the wrong width or place | **Move / resize** under **Detect lanes**, then drag the box or its edges |
| Tray edges or wells marked as bands | Drag the **white line under the wells** below the wells, or click **Mark the gel area…** and drag a box around the gel only |
| Wells marked as bands after ticking *dark bands (Coomassie)* | Untick it: it is meant for gels whose bands are darker than the gel. To only see the picture reversed, use **show reversed** |
| Spots or dust found as bands | Select them (**Move / resize**) and click **Delete selected**, or in Expert mode raise **min. height vs. gel** to ignore weak bands |
| A faint band is missing | **Draw** in step 3 and drag a box around it, or try **AI second opinion** |
| You changed something by mistake | **↶ Undo** at the top, or Ctrl+Z (⌘Z on a Mac) |
| Many grey boxes | Click **Next band to check ▸** and go through them one by one |
| Gels in a batch have different layouts | Use **Make sample sheet…** and **Batch with sample sheet…** |
| Sizes look wrong | Check the chosen ladder and marker lanes; read the message after **Calibrate & quantify** |
| Red dots on bright bands, red rows in Results | Those spots are overexposed (*saturated*): the amount is too low – take a shorter exposure if you need it |
| Two ladder bands came out as one | They are probably overexposed and run into each other. Take a shorter exposure, or draw the two boxes yourself (**Draw**) |
| You can draw on a layer such as *highlight* but nothing happens | Some layers only show things. autogel switches back to moving the view there; pick *lanes*, *bands* or *figure labels*, or use the Edit buttons in the panel |
| The menus at the top (File, View, Layers…) look different from the panel | They belong to napari, the viewer autogel runs in, so autogel cannot change how they look. Everything you need for an analysis is in the autogel panel on the right |
| The numbers changed while scrolling the panel | Not any more: the mouse wheel changes a field only after you clicked it |
| autogel feels slow | Close other programs; very large pictures are reduced automatically. With background *none* (Expert), untick **split touching bands by peak fit** if it is still slow |

# More help

- **Quick tour:** Help ▸ Quick tour shows each part of the panel.
- **Full manual:** Help ▸ Full manual (online) has every setting and how accurate autogel is.
- **Something does not work, or an idea?** Help ▸ Report a problem opens a form on the
  autogel website. Nothing is sent without you seeing it first.
