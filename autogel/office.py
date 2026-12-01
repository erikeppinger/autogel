"""Put the figure straight into the open Word document, PowerPoint presentation or Excel sheet.

Windows: Office's own automation interface (COM, package ``pywin32``): Word inserts at the
cursor, PowerPoint on a new blank slide after the current one, Excel at the selected cell.
macOS: the figure is put on the clipboard and the Office app is told to paste it (AppleScript);
Office for Mac is sandboxed and cannot read arbitrary files, pasting avoids that.

If the app is not open, has no document, or automation is not available, ``OfficeError`` explains
it in plain words; the figure is then still on the clipboard (the panel copies it first), so the
user can paste it by hand.
"""
from __future__ import annotations

import contextlib
import os
import subprocess
import sys

APPS = {"word": "Word", "powerpoint": "PowerPoint", "excel": "Excel"}
MAX_WIDTH_PT = 480.0          # Excel: a figure wider than this is scaled down (about 17 cm)


class OfficeError(RuntimeError):
    """Plain-language reason why the figure could not be inserted automatically."""


def _fit(width: float, height: float, max_w: float, max_h: float | None = None) -> tuple[float, float]:
    """Scale (width, height) down to fit, keeping the aspect ratio; never scaled up."""
    f = min(1.0, max_w / max(width, 1e-9), (max_h / max(height, 1e-9)) if max_h else 1.0)
    return width * f, height * f


# ------------------------------------------------------------------ Windows (COM)
def _active(prog_id: str, name: str):
    try:
        import win32com.client  # pywin32
    except ImportError as e:
        raise OfficeError(f"Inserting into {name} needs the package pywin32, which is not installed. "
                          "Paste the figure instead (Ctrl+V).") from e
    try:
        return win32com.client.GetActiveObject(prog_id)
    except Exception as e:  # noqa: BLE001 - COM raises its own error types
        raise OfficeError(f"{name} is not open. Open the document you want the figure in, then try "
                          "again - or paste it (Ctrl+V).") from e


def insert_windows(app: str, png: str, office=None) -> str:
    """Insert ``png`` into the open document of ``app`` ('word', 'powerpoint', 'excel').
    ``office`` (the application object) can be given for testing."""
    name = APPS[app]
    png = os.path.abspath(png)
    if app == "word":
        w = office or _active("Word.Application", name)
        if w.Documents.Count == 0:
            raise OfficeError("Word has no open document. Open or create one, then try again.")
        doc = w.ActiveDocument
        shape = w.Selection.InlineShapes.AddPicture(FileName=png, LinkToFile=False, SaveWithDocument=True)
        ps = doc.PageSetup
        usable = float(ps.PageWidth - ps.LeftMargin - ps.RightMargin)
        shape.LockAspectRatio = True
        if shape.Width > usable:
            shape.Width = usable
        return f"Figure inserted into {doc.Name} at the cursor."
    if app == "powerpoint":
        p = office or _active("PowerPoint.Application", name)
        if p.Presentations.Count == 0:
            raise OfficeError("PowerPoint has no open presentation. Open or create one, then try again.")
        pres = p.ActivePresentation
        try:
            after = int(p.ActiveWindow.View.Slide.SlideIndex)
        except Exception:  # noqa: BLE001 - no slide selected (e.g. empty presentation)
            after = int(pres.Slides.Count)
        slide = pres.Slides.Add(after + 1, 12)                 # 12 = ppLayoutBlank
        pic = slide.Shapes.AddPicture(png, False, True, 0, 0, -1, -1)
        sw, sh = float(pres.PageSetup.SlideWidth), float(pres.PageSetup.SlideHeight)
        pic.LockAspectRatio = True
        w_, h_ = _fit(float(pic.Width), float(pic.Height), 0.92 * sw, 0.92 * sh)
        pic.Width = w_
        pic.Left, pic.Top = (sw - float(pic.Width)) / 2, (sh - float(pic.Height)) / 2
        with contextlib.suppress(Exception):       # showing the new slide is a convenience
            p.ActiveWindow.View.GotoSlide(slide.SlideIndex)
        return f"Figure inserted into {pres.Name} on a new slide {slide.SlideIndex}."
    if app == "excel":
        x = office or _active("Excel.Application", name)
        if x.Workbooks.Count == 0:
            raise OfficeError("Excel has no open workbook. Open or create one, then try again.")
        ws, cell = x.ActiveSheet, x.ActiveCell
        pic = ws.Shapes.AddPicture(png, False, True, cell.Left, cell.Top, -1, -1)
        pic.LockAspectRatio = True
        if float(pic.Width) > MAX_WIDTH_PT:
            pic.Width = MAX_WIDTH_PT
        return f"Figure inserted into {x.ActiveWorkbook.Name}, sheet {ws.Name}, at cell {cell.Address}."
    raise ValueError(app)


# ------------------------------------------------------------------ macOS (AppleScript)
MAC_SCRIPTS = {
    # the figure is on the clipboard; each app pastes it where the user is working
    "word": 'tell application "Microsoft Word"\nactivate\nif (count of documents) is 0 then error '
            '"no document"\npaste object selection\nend tell',
    "powerpoint": 'tell application "Microsoft PowerPoint"\nactivate\nif (count of presentations) is 0 '
                  'then error "no presentation"\npaste object active window\nend tell',
    "excel": 'tell application "Microsoft Excel"\nactivate\nif (count of workbooks) is 0 then error '
             '"no workbook"\npaste worksheet active sheet\nend tell',
}


def insert_mac(app: str, run=subprocess.run) -> str:
    """Paste the clipboard (the figure, copied by the caller) into the Office app on macOS."""
    name = APPS[app]
    try:
        r = run(["osascript", "-e", MAC_SCRIPTS[app]], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise OfficeError(f"Could not reach {name}. The figure is on the clipboard: paste it with ⌘V.") from e
    if r.returncode != 0:
        err = (r.stderr or "").lower()
        if "no document" in err or "no presentation" in err or "no workbook" in err:
            raise OfficeError(f"{name} has no open file. Open one, then try again - or paste with ⌘V.")
        if "not authori" in err or "not allowed" in err or "-1743" in err:
            raise OfficeError(f"macOS did not allow autogel to control {name} (System Settings > Privacy "
                              "& Security > Automation). The figure is on the clipboard: paste it with ⌘V.")
        raise OfficeError(f"{name} did not accept the figure ({(r.stderr or '').strip()[:120]}). "
                          "It is on the clipboard: paste it with ⌘V.")
    return f"Figure pasted into {name}."


def insert(app: str, png: str) -> str:
    """Insert the figure on this computer's system: Windows (COM) or macOS (paste)."""
    if app not in APPS:
        raise ValueError(app)
    if sys.platform == "win32":
        return insert_windows(app, png)
    if sys.platform == "darwin":
        return insert_mac(app)
    raise OfficeError("Inserting directly works with Office on Windows and macOS. "
                      "The figure is on the clipboard: paste it with Ctrl+V.")
