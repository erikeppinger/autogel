# autogel

Automatic lane and band detection and quantification for **agarose and SDS-PAGE gels**, with an
interactive **napari** editor for corrections. Built on numpy/scipy, no GPU needed.

- Automatic orientation, lane and band detection (incl. curved lanes), using the lane count you confirm
- Background correction (rolling ball / lane edges), dust rejection, automatic noise floor,
  saturation flags; touching bands split by peak fitting
- Sizes from one or two marker lanes; ng estimates from ladder band masses with a
  size-dependent response curve
- Ladder library (curated + ApE + your own): ladder suggestion from the band pattern,
  import/export, "suggest for library" via GitHub, in-app library update
- Edit lanes and bands directly on the image (Move / Draw / Delete buttons, Undo); every step is
  logged and replayable
- Several gels per image (side by side and/or stacked)
- Batch processing; a sample sheet (Excel/CSV) gives each gel its own lanes, ladder and names;
  compare gels through a reference sample on every gel
- "Next band to check" walks through doubtful bands; "Mark the gel area" when the photo shows
  the tray; exposure and edit history read from the imager's TIFF
- Export: CSV / XLSX tables, lane profiles (CSV + PDF), annotated image, lab-book report
  (Markdown), JSON Lines log, session file; lane graphs copied or inserted into Word, PowerPoint
  or Excel
- Figure for the lab book or a paper: movable, rotatable lane names, texts and arrows with
  their own size, colour and bold, one font; ladder sizes and size labels for chosen bands, dark
  bands on white; saved as PNG and as an editable SVG (PowerPoint, Inkscape), copied, or inserted
  straight into Word, PowerPoint or Excel

**Windows, no command line:**
1. Download **[autogel-main.zip](https://github.com/erikeppinger/autogel/archive/refs/heads/main.zip)**
   (or on this page: green **<> Code** button → **Download ZIP**). It lands in *Downloads*.
2. Right-click the ZIP → **Extract All…** → **Extract**. (Don't start the installer from inside
   the ZIP without extracting; it needs the whole folder.)
3. Open the extracted folder `autogel-main` (Windows shows it one level deeper:
   `autogel-main\autogel-main`) and double-click **`install_windows.bat`**. If Windows asks
   whether to run it, click **Run** (or **More info → Run anyway**).
4. Wait a few minutes (about 300 MB download). Then start autogel from the new desktop icon
   *autogel*.

**macOS, no command line:**
1. If you don't have it yet, install **Python 3.12** from
   [python.org/downloads/macos](https://www.python.org/downloads/macos/) (the *macOS 64-bit
   universal2 installer*).
2. Download the same [autogel-main.zip](https://github.com/erikeppinger/autogel/archive/refs/heads/main.zip);
   Safari unzips it into *Downloads* (otherwise double-click the ZIP).
3. In the folder `autogel-main`, double-click **`install_mac.command`**. The first time, macOS
   blocks it because it isn't from the App Store: click **Done**, open **System Settings →
   Privacy & Security**, scroll down and click **Open Anyway** (macOS 14 and older: right-click
   the file → **Open** → **Open**).
4. A Terminal window shows the progress (a few minutes). Then start **autogel** from Launchpad or
   Spotlight, or drag it from *your home folder → Applications* to the Dock.

**Linux:** see the developer install below (`pip install -e .[gui]`).

```bash
pip install -e .[gui]                                     # developers
autogel gui                                               # interactive
autogel run gel.tif --lanes 20 --marker-lanes 1 20        # one gel, no GUI
autogel batch gels/ --template gel_session.json --out results/   # many gels
autogel batch --sheet samples.xlsx --template gel_session.json --out results/   # own layout per gel
```

Documentation:
- In the app: **Help ▾** (next to Easy/Expert) → *Quick tour* and *User guide* (F1, works
  offline, plain language; source: [autogel/help/guide.md](autogel/help/guide.md))
- [docs/USER_MANUAL.md](docs/USER_MANUAL.md) — how to use it, every setting in detail
- [docs/LABBOOK.md](docs/LABBOOK.md) — idea, design decisions, change log

Tests: `pip install -e .[dev] && pytest`

## License

BSD 3-Clause, see [LICENSE](LICENSE). The dependencies keep their own licenses (mostly BSD/MIT;
the Qt binding PyQt6, installed with the GUI, is GPL-3). Ladder sizes come from vendor
datasheets and from ApE by M. Wayne Davis (credited in the library files).
