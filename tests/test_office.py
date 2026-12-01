"""Insert the figure into Word / PowerPoint / Excel (autogel/office.py), with stand-ins for Office.

The real insert was also checked by hand on Windows with separate, hidden Word, Excel and
PowerPoint instances (lab book 0.5.2.dev1). macOS cannot be tested here: its AppleScript path is
checked with a stand-in for ``osascript``."""
import subprocess
from types import SimpleNamespace as NS

import pytest

from autogel import office
from autogel.office import OfficeError, insert_mac, insert_windows


class Shape:
    def __init__(self, w, h):
        self.Width, self.Height, self.Left, self.Top, self.LockAspectRatio = w, h, 0.0, 0.0, False


def word(n_docs=1):
    added = []

    def add_picture(FileName, LinkToFile, SaveWithDocument):  # noqa: N803 - Office's names
        added.append((FileName, LinkToFile, SaveWithDocument))
        return Shape(800.0, 600.0)
    w = NS(Documents=NS(Count=n_docs),
           ActiveDocument=NS(Name="Report.docx",
                             PageSetup=NS(PageWidth=595.0, LeftMargin=70.0, RightMargin=70.0)),
           Selection=NS(InlineShapes=NS(AddPicture=add_picture)))
    return w, added


def test_word_inserts_at_cursor_and_fits_the_page(tmp_path):
    w, added = word()
    png = str(tmp_path / "f.png")
    msg = insert_windows("word", png, office=w)
    assert added == [(png, False, True)]                      # embedded, not linked
    assert "Report.docx" in msg and "cursor" in msg
    with pytest.raises(OfficeError, match="no open document"):
        insert_windows("word", png, office=word(n_docs=0)[0])


def test_powerpoint_new_blank_slide_centred(tmp_path):
    slides = []

    class Slides:
        Count = 3

        @staticmethod
        def Add(index, layout):                               # noqa: N802
            pic = Shape(1400.0, 700.0)
            s = NS(SlideIndex=index, Shapes=NS(AddPicture=lambda *a: pic), pic=pic, layout=layout)
            slides.append(s)
            return s
    pres = NS(Name="Talk.pptx", Slides=Slides, PageSetup=NS(SlideWidth=960.0, SlideHeight=540.0))
    went = []
    p = NS(Presentations=NS(Count=1), ActivePresentation=pres,
           ActiveWindow=NS(View=NS(Slide=NS(SlideIndex=2), GotoSlide=went.append)))
    msg = insert_windows("powerpoint", "f.png", office=p)
    s = slides[0]
    assert s.SlideIndex == 3 and s.layout == 12               # after the current slide, blank layout
    assert s.pic.Width <= 0.92 * 960 + 1e-6
    assert abs(s.pic.Left - (960 - s.pic.Width) / 2) < 1e-6   # centred
    assert went == [3] and "new slide 3" in msg
    with pytest.raises(OfficeError, match="no open presentation"):
        insert_windows("powerpoint", "f.png", office=NS(Presentations=NS(Count=0)))


def test_excel_at_selected_cell_and_not_too_wide():
    placed = {}

    def add_picture(path, link, save, left, top, w, h):
        placed.update(left=left, top=top)
        return Shape(900.0, 450.0)
    shapes = NS(AddPicture=add_picture)
    x = NS(Workbooks=NS(Count=1), ActiveWorkbook=NS(Name="Data.xlsx"),
           ActiveSheet=NS(Name="Gels", Shapes=shapes), ActiveCell=NS(Left=120.0, Top=45.0, Address="$C$5"))
    msg = insert_windows("excel", "f.png", office=x)
    assert placed == {"left": 120.0, "top": 45.0} and "$C$5" in msg and "Data.xlsx" in msg


def test_windows_office_not_open_or_package_missing(monkeypatch):
    import builtins
    real = builtins.__import__

    def no_pywin32(name, *a, **k):
        if name.startswith("win32com"):
            raise ImportError(name)
        return real(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", no_pywin32)
    with pytest.raises(OfficeError, match="pywin32"):
        insert_windows("word", "f.png")


def test_mac_pastes_with_applescript_and_explains_problems():
    calls = []

    def ok(cmd, **k):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")
    assert insert_mac("powerpoint", run=ok) == "Figure pasted into PowerPoint."
    assert calls[0][0] == "osascript" and "Microsoft PowerPoint" in calls[0][2] and "paste" in calls[0][2]

    def fails(stderr):
        return lambda cmd, **k: subprocess.CompletedProcess(cmd, 1, "", stderr)
    with pytest.raises(OfficeError, match="no open file"):
        insert_mac("word", run=fails("execution error: no document (-2700)"))
    with pytest.raises(OfficeError, match="Privacy & Security"):
        insert_mac("excel", run=fails("Not authorized to send Apple events to Microsoft Excel. (-1743)"))
    with pytest.raises(OfficeError, match="clipboard"):
        insert_mac("excel", run=fails("something else"))

    def missing(cmd, **k):
        raise OSError("osascript not found")
    with pytest.raises(OfficeError, match="clipboard"):
        insert_mac("word", run=missing)


def test_other_systems_get_a_plain_message(monkeypatch):
    monkeypatch.setattr(office.sys, "platform", "linux")
    with pytest.raises(OfficeError, match="Windows and macOS"):
        office.insert("word", "f.png")
