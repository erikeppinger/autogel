"""Every control in the napari panel must do something measurable.

Runs the real widget on a synthetic gel (known lanes/bands). File dialogs and message boxes
are answered automatically. Skipped if napari/Qt are not installed.
"""
import os
import time
from pathlib import Path

import numpy as np
import pytest

napari = pytest.importorskip("napari")
pytest.importorskip("qtpy")

from napari.qt import get_qapp  # noqa: E402
from qtpy.QtWidgets import QFileDialog, QInputDialog, QMessageBox  # noqa: E402

from .synth import ladder, make_gel, y_for_size  # noqa: E402

SIZES = [10000, 6000, 4000, 3000, 2000, 1500, 1000, 700, 500, 300, 100]


def pump(t=1.5):
    app = get_qapp()
    end = time.time() + t
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


@pytest.fixture
def ui(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTOGEL_HOME", str(tmp_path / "home"))
    from qtpy.QtCore import QSettings
    QSettings("autogel", "autogel").setValue("mode", "easy")
    QSettings("autogel", "autogel").setValue("view_reversed", "0")
    msgs = []
    for name in ("information", "warning", "critical"):
        monkeypatch.setattr(QMessageBox, name, lambda *a, _n=name, **k: msgs.append((_n, a[2] if len(a) > 2 else "")))
    get_qapp()
    from autogel.napari_widget import AutogelWidget
    lad, _ = ladder(sizes=SIZES)
    lanes = {0: lad, 9: lad}
    for k in range(1, 9):
        lanes[k] = [(y_for_size(2500), 6000, 5), (y_for_size(800), 3000, 5)]
    lanes[5] = lanes[5] + [(y_for_size(5000), 150, 5)]     # faint band (S/N ~ 16)
    path = make_gel(str(tmp_path / "gel.tif"), lanes=lanes)
    v = napari.Viewer(show=False)
    w = AutogelWidget(v)
    w.open_image(path)
    yield w, v, msgs, tmp_path
    w.shutdown()
    pump(0.2)
    v.close()
    pump(0.2)


def clip_image(timeout=2.0):
    """The clipboard's image; Windows shares the clipboard with other programs, so wait for it."""
    from qtpy.QtWidgets import QApplication
    end = time.time() + timeout
    img = QApplication.clipboard().image()
    while img.isNull() and time.time() < end:
        pump(0.1)
        img = QApplication.clipboard().image()
    return img


def open_all(w):
    """Unfold every step, so visibility checks test Easy/Expert and not folding."""
    for key in w.steps:
        w.open_step(key)


def ready(w, n=10):
    w.sp_lanes.setValue(n)
    w.detect_lanes()
    w.detect_bands()
    w.ed_marker_lanes.setText("1, 10")
    w.cb_preset.setCurrentText("custom")
    w.ed_sizes.setText(", ".join(map(str, SIZES)))
    w.ed_masses.setText(", ".join(["10"] * len(SIZES)))
    w.quantify()


# ----------------------------------------------------------------- panel
def test_mode_switch_hides_expert_controls_and_persists(ui):
    w, v, msgs, _ = ui
    from qtpy.QtCore import QSettings
    open_all(w)
    assert not w.cb_bg.isVisibleTo(w) and w.cb_preset.isVisibleTo(w)
    w.btn_expert.setChecked(True)
    assert w.cb_bg.isVisibleTo(w) and w.ed_sizes.isVisibleTo(w)
    assert QSettings("autogel", "autogel").value("mode") == "expert"
    w.btn_easy.setChecked(True)
    assert not w.sp_snr.isVisibleTo(w)
    # a wrong automatic orientation must be fixable in Easy mode too
    from qtpy.QtWidgets import QPushButton
    btns = {b.text(): b for b in w.findChildren(QPushButton)}
    assert all(btns[t].isVisibleTo(w) for t in ("Rotate 90°", "Flip ↔", "Flip ↕"))
    assert not w.sp_angle.isVisibleTo(w) and not w.chk_invert.isVisibleTo(w)


def test_steps_fold_advance_and_summarise(ui):
    # redesign: one step open at a time, the next one opens after each main action
    w, v, msgs, _ = ui
    sec = w.steps
    assert list(sec) == ["image", "lanes", "bands", "marker", "compare", "display", "results", "figure"]
    assert sec["image"].done and sec["lanes"].expanded
    assert sec["lanes"].current and "gel.tif" in sec["image"].text()
    assert not w.sp_lanes.isVisibleTo(w) or sec["lanes"].expanded
    sec["image"].header.click()                                    # the user folds and unfolds steps
    assert not sec["image"].expanded and not w.grp_image.isVisibleTo(w)
    sec["image"].header.click()
    assert sec["image"].expanded and w.grp_image.isVisibleTo(w)
    w.sp_lanes.setValue(10)
    w.detect_lanes()
    assert sec["lanes"].done and sec["bands"].expanded and sec["lanes"].expanded   # not folded by itself
    assert "10 lanes" in sec["lanes"].text() and sec["bands"].current
    w.detect_bands()
    assert sec["bands"].done and sec["marker"].expanded and "bands" in sec["bands"].text()
    w.ed_marker_lanes.setText("1, 10")
    w.cb_preset.setCurrentText("custom")
    w.ed_sizes.setText(", ".join(map(str, SIZES)))
    w.quantify()
    assert sec["marker"].done and sec["results"].expanded and sec["results"].current
    assert "lane(s) 1, 10" in sec["marker"].summary
    # main buttons stand out, the status line is a strip; the Display section is Expert only
    from qtpy.QtWidgets import QPushButton
    prim = {b.text() for b in w.findChildren(QPushButton) if b.objectName() == "primary"}
    assert {"Open image…", "Detect lanes", "Detect bands (all lanes)", "Export…", "Save figure…"} <= prim
    assert w.lbl_status.objectName() == "statusStrip"
    assert not sec["display"].isVisibleTo(w)
    w.btn_expert.setChecked(True)
    assert sec["display"].isVisibleTo(w)


def test_edit_buttons_for_lanes_and_bands(ui):
    # lanes and bands can be corrected in Easy mode without knowing napari's tool icons
    w, v, msgs, _ = ui
    ready(w)
    w.open_step("lanes")
    w.open_step("bands")
    for name in ("lanes", "bands"):
        for mode in ("select", "add_rectangle", "delete"):
            assert getattr(w, f"btn_{name}_{mode}").isVisibleTo(w)
    w.btn_lanes_add_rectangle.click()
    assert v.layers.selection.active is v.layers["lanes"] and v.layers["lanes"].mode == "add_rectangle"
    assert "Drag a new lane box" in w.lbl_status.text()
    w.btn_bands_select.click()
    bl = v.layers["bands"]
    assert v.layers.selection.active is bl and bl.mode == "select"
    n = len(w.ga.bands)
    bl.selected_data = set()
    w.btn_bands_delete.click()                                  # nothing selected: a hint, no change
    assert len(w.ga.bands) == n and "Select the band" in w.lbl_status.text()
    bl.selected_data = {0, 1}
    w.btn_bands_delete.click()
    pump()
    assert len(w.ga.bands) == n - 2
    ll = v.layers["lanes"]
    w.btn_lanes_select.click()
    ll.selected_data = {9}
    w.btn_lanes_delete.click()
    pump()
    assert len(w.ga.lanes) == 9


def test_lane_graph_has_axis_labels(ui):
    w, v, msgs, _ = ui
    ready(w)
    w.profile.btn_next.click()                         # the graph in the panel, as the user sees it
    ax = w.profile.ax
    assert "position down the gel" in ax.get_xlabel() and "brightness" in ax.get_ylabel()
    assert w.profile.lane == 1 and ax.get_title().startswith("Lane 2")


def test_status_line_and_log_panel(ui):
    w, v, msgs, _ = ui
    assert "Loaded gel.tif" in w.lbl_status.text()
    w.sp_lanes.setValue(10)
    w.detect_lanes()
    assert "Detected 10 lanes" in w.lbl_status.text()
    assert not w.txt_log.isVisibleTo(w)
    w.btn_log.setChecked(True)
    assert w.txt_log.isVisibleTo(w)
    assert "Detected 10 lanes" in w.txt_log.toPlainText()


# ------------------------------------------------------------ orientation
def test_rotate_and_flips(ui):
    w, v, msgs, _ = ui
    a0 = w.ga.data.copy()
    w._flip_lr()
    assert np.allclose(w.ga.data, a0[:, ::-1])
    w._flip_lr()
    w._flip_ud()
    assert np.allclose(w.ga.data, a0[::-1, :])
    w._flip_ud()
    w._rot90()
    assert w.ga.data.shape == a0.shape[::-1] and w.ga.gel.orientation["rot90_k"] % 4 != 0
    assert any(e["step"] == "orientation_change" for e in w.ga.log)


def test_flip_reverses_skew(ui):
    """A mirrored image tilts the other way: Flip must negate the skew, not keep it (a 2.5°
    tilted gel was left 5° crooked before 0.3.1)."""
    w, v, msgs, tmp = ui
    from .gallery import SCENARIOS, render
    path, _ = render({s.name: s for s in SCENARIOS}["agarose_tilted"], str(tmp))
    w.open_image(path)
    ang = w.ga.gel.orientation["angle"]
    assert abs(ang) > 1
    w._flip_lr()
    assert w.ga.gel.orientation["angle"] == pytest.approx(-ang)
    assert w.sp_angle.value() == pytest.approx(-ang)
    w._flip_ud()
    assert w.ga.gel.orientation["angle"] == pytest.approx(ang)
    w._rot90()                                  # rotation keeps the tilt, re-measured
    assert w.ga.gel.orientation["angle"] == pytest.approx(ang, abs=0.3)


def test_invert_and_skew(ui):
    w, v, msgs, _ = ui
    a0 = w.ga.data.copy()
    w.chk_invert.setChecked(True)
    assert w.ga.gel.orientation["invert"] is True
    assert np.corrcoef(w.ga.data.ravel()[::97], a0.ravel()[::97])[0, 1] < -0.9
    w.chk_invert.setChecked(False)
    w.sp_angle.setValue(1.5)
    w.sp_angle.editingFinished.emit()
    assert w.ga.gel.orientation["angle"] == pytest.approx(1.5)


# ------------------------------------------------------------------ lanes
def test_lane_count_given_and_asked(ui, monkeypatch):
    w, v, msgs, _ = ui
    w.sp_lanes.setValue(10)
    w.detect_lanes()
    assert len(w.ga.lanes) == 10 and len(v.layers["lanes"].data) == 10
    w.sp_lanes.setValue(0)       # 'ask': user corrects the estimate to 9
    monkeypatch.setattr(QInputDialog, "getInt", lambda *a, **k: (9, True))
    w.detect_lanes()
    assert len(w.ga.lanes) == 9 and w.sp_lanes.value() == 9


def test_lane_names(ui):
    w, v, msgs, _ = ui
    w.sp_lanes.setValue(10)
    w.detect_lanes()
    w.ed_names.setText("M, ctrl, s1")
    w.ed_names.editingFinished.emit()
    assert [l.name for l in w.ga.lanes[:4]] == ["M", "ctrl", "s1", "4"]
    assert list(v.layers["lanes"].features["name"][:2]) == ["M", "ctrl"]


# ------------------------------------------------------------------ bands
def test_band_detection_parameters_have_effect(ui):
    w, v, msgs, _ = ui
    ready(w)
    n0 = len(w.ga.bands)
    vol0 = w.df.volume.sum()
    w.sp_snr.setValue(60)
    w.detect_bands()
    assert len(w.ga.bands) == n0 - 1               # stricter S/N drops the faint band
    w.sp_snr.setValue(6)
    w.cb_bg.setCurrentText("none")
    w.detect_bands()
    assert w.df.volume.sum() > vol0 * 1.2           # no background subtraction -> larger volumes
    w.cb_bg.setCurrentText("lane_edges")
    w.detect_bands()
    assert w.ga.params.bg_method == "lane_edges" and len(w.ga.bands) > 0
    w.cb_bg.setCurrentText("rolling_ball")
    w.sp_radius.setValue(10)
    w.detect_bands()
    assert w.ga.params.bg_radius == 10
    w.sp_gelrel.setValue(0.1)                      # gel-relative floor drops the faint band
    w.sp_snr.setValue(6)
    w.cb_bg.setCurrentText("rolling_ball")
    w.detect_bands()
    assert w.ga.params.min_gel_rel == pytest.approx(0.1)
    assert any("below 10%" in e["result"] for e in w.ga.log if e["step"] == "detect_bands")
    w.sp_gelrel.setValue(0)
    w.sp_cov.setValue(0.99)
    w.detect_bands()
    n_strict = len(w.ga.bands)
    w.sp_cov.setValue(0.0)
    w.detect_bands()
    assert len(w.ga.bands) >= n_strict


def test_redetect_selected_lane(ui):
    w, v, msgs, _ = ui
    ready(w)
    keep = [b for b in w.ga.bands if b.lane != 3]
    w.ga.set_bands(keep)
    w._refresh_layers()
    v.layers["lanes"].selected_data = {3}
    w._redetect_selected()
    assert sum(b.lane == 3 for b in w.ga.bands) == 2
    v.layers["lanes"].selected_data = set()
    w._redetect_selected()
    assert any("Select a lane" in m[1] for m in msgs)


def test_viewer_edits_delete_add_move(ui):
    w, v, msgs, _ = ui
    ready(w)
    from autogel.napari_widget import _rect
    n = len(w.ga.bands)
    bl = v.layers["bands"]
    bl.selected_data = {0}
    bl.remove_selected()
    pump()
    assert len(w.ga.bands) == n - 1
    lane = w.ga.lanes[4]
    bl.add_rectangles([_rect(1000, lane.x0 + 2, 1015, lane.x1 - 2)])
    pump()
    assert len(w.ga.bands) == n and any(b.source == "user" for b in w.ga.bands)
    ll = v.layers["lanes"]
    d = list(ll.data)
    d[2] = d[2] + np.array([0, 6])
    ll.data = d
    pump()
    assert w.ga.lanes[2].x == pytest.approx(140 + 2 * 80 + 6, abs=4)


# ------------------------------------------------------------ calibration
def test_ladder_preset_fills_fields_and_info(ui):
    w, v, msgs, _ = ui
    from autogel.markers import DEFAULT_PRESET
    w.cb_preset.setCurrentText("GeneRuler 1 kb (SM0311)")
    assert w.ed_sizes.text().startswith("10000, 8000, 6000")
    assert w.sp_ref.value() == pytest.approx(0.5)
    assert "checked against vendor data" in w.lbl_ladder.text()
    w.cb_preset.setCurrentText(DEFAULT_PRESET)
    assert w.sp_ref.value() == pytest.approx(1.0) and "10002" in w.ed_sizes.text()


def test_calibration_sizes_masses_loads(ui):
    w, v, msgs, _ = ui
    ready(w)
    assert w.table.rowCount() == len(w.df) > 0
    s = w.df[w.df.lane == 3].sort_values("y_px")["size_bp"].tolist()
    assert s[0] == pytest.approx(2500, rel=0.05)
    m1 = w.df[w.df.lane == 3]["est_mass_ng"].iloc[0]
    w.sp_ref.setValue(1.0)
    w.sp_load.setValue(2.0)        # twice the reference amount loaded -> masses double
    w.quantify()
    assert w.df[w.df.lane == 3]["est_mass_ng"].iloc[0] == pytest.approx(2 * m1, rel=2e-3)
    w.ed_loads.setText("3:5, nonsense, 4:x")
    w.quantify()
    assert w.df[w.df.lane == 3]["conc_ng_per_ul"].iloc[0] == pytest.approx(2 * m1 / 5, rel=1e-3)
    assert "conc_ng_per_ul" in w.df and np.isnan(w.df[w.df.lane == 4]["conc_ng_per_ul"]).all()


def test_ladder_manager_dialog(ui, monkeypatch, tmp_path):
    w, v, msgs, tmp = ui
    from autogel import markers
    from autogel.ladder_dialog import LadderDialog
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    d = LadderDialog(w, select=markers.DEFAULT_PRESET)
    assert d.ed_name.text() == markers.DEFAULT_PRESET and "built-in" in d.lbl_origin.text()
    # editing a built-in ladder saves a copy, never the original
    d.ed_note.setText("our lot")
    d._save()
    assert markers.DEFAULT_PRESET + " (my copy)" in markers.PRESETS
    assert markers.PRESETS[markers.DEFAULT_PRESET]["verified"]
    # new ladder; sizes in any order, masses stay with them
    d._new()
    d.ed_name.setText("lab ladder")
    d.ed_sizes.setText("500 3000 1000")
    d.ed_masses.setText("10, 30, 20")
    d.sp_ref.setValue(0.06)
    assert d._save() and markers.PRESETS["lab ladder"]["masses"] == [30, 20, 10]
    assert markers.PRESETS["lab ladder"]["reference_load"]["amount"] == pytest.approx(0.06)
    d.ed_sizes.setText("1000, abc")
    assert not d._save() and "Not saved" in d.lbl_msg.text()
    # export, delete, import back
    out = tmp_path / "lab.json"
    d._show("lab ladder")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    d._export()
    assert out.exists()
    d._delete()
    assert "lab ladder" not in markers.PRESETS
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(out), ""))
    d._import()
    assert "lab ladder" in markers.PRESETS and "1 added" in d.lbl_msg.text()
    d._delete()                                     # deleting a built-in is refused
    d._show(markers.DEFAULT_PRESET)
    d._delete()
    assert markers.DEFAULT_PRESET in markers.PRESETS and "own ladders" in d.lbl_msg.text()
    # sharing opens a pre-filled issue (no network access here: the URL is captured)
    opened = []
    from qtpy.QtGui import QDesktopServices
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda u: opened.append(u.toString()))
    d.ed_source.setText("")
    d._share()
    assert not opened and "datasheet" in d.lbl_msg.text()
    d.ed_source.setText("https://example.org/ds")
    d._share()
    assert opened and "issues/new" in opened[0] and "template=ladder.yml" in opened[0]
    # update failure keeps the old library
    monkeypatch.setattr(markers, "update_library", lambda *a, **k: (_ for _ in ()).throw(OSError("offline")))
    d._update()
    assert "old library kept" in d.lbl_msg.text() and markers.DEFAULT_PRESET in markers.PRESETS
    # "use" with unsaved edits saves them and selects the ladder in the panel
    d._new()
    d.ed_name.setText("quick")
    d.ed_sizes.setText("2000, 1000, 500")
    d._use()
    assert d.chosen == "quick"
    w._refresh_presets(d.chosen)
    assert w.cb_preset.currentText() == "quick" and w.ed_sizes.text() == "2000, 1000, 500"
    for n in ("quick", "lab ladder", markers.DEFAULT_PRESET + " (my copy)"):
        markers.delete_user_ladder(n)


def test_suggest_ladder_button(ui, monkeypatch):
    w, v, msgs, _ = ui
    ready(w)
    w.ed_marker_lanes.setText("1")
    seen = {}

    def pick(parent, title, label, items, *a, **k):
        seen["items"] = items
        return items[0], True
    monkeypatch.setattr(QInputDialog, "getItem", pick)
    w._suggest_ladder()
    assert seen["items"] and any(e["step"] == "suggest_ladder" for e in w.ga.log)
    assert w.cb_preset.currentText() in [i.split("   (")[0] for i in seen["items"]]


def test_bad_marker_input_reports_instead_of_crashing(ui):
    w, v, msgs, _ = ui
    ready(w)
    w.ed_sizes.setText("10000, abc")
    w.quantify()
    assert any(m[0] == "critical" and "Could not read" in m[1] for m in msgs)


# ---------------------------------------------------------------- display
def test_palette_and_label_all(ui):
    w, v, msgs, _ = ui
    ready(w)
    edge0 = np.array(v.layers["lanes"].edge_color[1])
    w.cb_palette.setCurrentText("classic")
    assert not np.allclose(np.array(v.layers["lanes"].edge_color[1]), edge0)
    n_marker_only = len(v.layers["sizes left"].data) + len(v.layers["sizes right"].data)
    v.scene.camera.zoom = 5            # zoom in: no decluttering
    w.chk_all_labels.setChecked(True)
    pump(0.3)
    n_all = len(v.layers["sizes left"].data) + len(v.layers["sizes right"].data)
    assert n_all > n_marker_only


def test_profile_navigation_and_hover(ui):
    w, v, msgs, _ = ui
    ready(w)
    p = w.profile
    p.step(+1)
    assert p.lane == 1 and w._focus_lane == 1
    p.sp_lane.setValue(5)
    assert p.lane == 4
    for _ in range(20):
        p.step(+1)
    assert p.lane == 9 and not p.btn_next.isEnabled()
    p._on_key(type("K", (), {"key": "left"})())
    assert p.lane == 8
    k = p._band_ids[0]
    b = w.ga.bands[k]
    p._on_move(type("E", (), {"inaxes": p.ax, "xdata": (b.y0 + b.y1) / 2})())
    assert p._hover == k and len(v.layers["highlight"].data) == 2


# ----------------------------------------------------------------- output
def test_export_and_session_buttons(ui, monkeypatch):
    w, v, msgs, tmp = ui
    ready(w)
    out = tmp / "out"
    out.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a, **k: str(out))
    w.export()
    names = os.listdir(out)
    for suffix in ("_report.md", "_log.jsonl", "_bands.csv", "_annotated.png", "_session.json"):
        assert "gel" + suffix in names
    assert "Exported" in w.lbl_status.text()
    assert w.steps["results"].done and w.steps["results"].summary == "exported"
    sess = str(tmp / "s.json")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (sess, ""))
    w.save_session()
    assert os.path.exists(sess)
    n = len(w.ga.bands)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (sess, ""))
    w._open_session_dialog()
    assert len(w.ga.bands) == n and "Session restored" in w.lbl_status.text()
    assert w.ed_marker_lanes.text() == "1, 10"
    # a restored session opens at its first unfinished step
    cur = [k for k, sec in w.steps.items() if sec.current]
    assert w.steps["bands"].done and len(cur) == 1 and w.steps[cur[0]].expanded
    assert not w.steps["results"].done


def test_size_range_control(ui):
    w, v, msgs, _ = ui
    ready(w)
    n_cal = len(w.ga.calibrations[0].ys)
    w.cb_range.setCurrentText("agarose 1.5 %")            # 200-3000 bp
    assert (w.sp_rmin.value(), w.sp_rmax.value()) == (200, 3000)
    assert len(w.ga.calibrations[0].ys) < n_cal
    assert w.df[w.df.lane == 3]["size_in_range"].all()    # 2500 and 800 bp are inside
    w.sp_rmax.setValue(2000)                              # typing a value -> custom
    assert w.cb_range.currentText() == "custom"
    assert not w.df[w.df.lane == 3].sort_values("y_px")["size_in_range"].iloc[0]  # 2500 now outside
    assert w.ga.params.size_max == 2000
    w.cb_range.setCurrentText("automatic (whole ladder)")
    assert w.ga.params.size_min is None and len(w.ga.calibrations[0].ys) == n_cal
    assert any(e["step"] == "set_size_range" for e in w.ga.log)


def test_two_gel_rows_and_split_line(ui):
    w, v, msgs, tmp = ui
    from .gallery import SCENARIOS, render
    sc = {s.name: s for s in SCENARIOS}["agarose_two_combs"]
    path, _ = render(sc, str(tmp))
    w.open_image(path)
    w.sp_tiers.setValue(2)
    w.sp_lanes.setValue(12)
    w.detect_lanes()
    assert len(w.ga.lanes) == 24 and {l.tier for l in w.ga.lanes} == {0, 1}
    assert w.ga.lanes[12].name == "B1"
    lines = v.layers["gel splits"].data
    assert len(lines) == 1 and 880 < np.mean(lines[0][:, 0]) < 990
    # drag the split line down by 20 px -> lanes re-detected for the new rows
    v.layers["gel splits"].data = [lines[0] + np.array([20, 0])]
    pump()
    assert any(e["step"] == "set_tiers" and "moved" in str(e["params"]) for e in w.ga.log)
    assert len(w.ga.lanes) == 24


def test_batch_button(ui, tmp_path):
    w, v, msgs, tmp = ui
    ready(w)
    from .synth import make_gel
    lad, _ = ladder(sizes=SIZES)
    imgs = [make_gel(str(tmp_path / f"b{i}.tif"), lanes={0: lad, 9: lad, 4: [(y_for_size(2500), 6000, 5)]},
                     seed=i) for i in range(2)]
    bad = tmp_path / "bad.tif"
    bad.write_bytes(b"nope")
    out = tmp_path / "batch"
    summary = w.batch(images=[*imgs, str(bad)], out_dir=str(out))
    assert list(summary.status) == ["ok", "ok", "error"]
    assert (summary.lanes.iloc[:2] == 10).all()
    for f in ("batch_report.md", "batch_bands.csv", "batch_summary.csv", "batch_autogel.xlsx"):
        assert (out / f).exists()
    import pandas as pd
    bands = pd.read_csv(out / "batch_bands.csv")
    s = bands[(bands.gel == "b0.tif") & (bands.lane == 5)]["size_bp"].iloc[0]
    assert s == pytest.approx(2500, rel=0.03)
    assert any("Batch finished" in m[1] for m in msgs)
    # Cancel in the progress window (as pressed by hand in the GUI test on the lab gels)
    from qtpy.QtCore import QTimer
    from qtpy.QtWidgets import QApplication, QProgressDialog

    def press_cancel():
        dlg = next((d for d in QApplication.topLevelWidgets()
                    if isinstance(d, QProgressDialog) and d.isVisible()), None)
        if dlg is None:
            QTimer.singleShot(50, press_cancel)
        else:
            dlg.cancel()
    QTimer.singleShot(200, press_cancel)
    summary = w.batch(images=imgs * 3, out_dir=str(tmp_path / "cancelled"))
    assert summary.attrs["cancelled"] and len(summary) < 6
    assert any(f"Batch cancelled after {len(summary)} of 6 gel(s)" in m[1] for m in msgs)
    assert w.lbl_status.text().startswith("✔ Batch cancelled")
    # the real button: Qt passes "checked" to the slot, which once arrived as images=False
    # and made the button silently do nothing
    asked = []
    monkey = pytest.MonkeyPatch()
    monkey.setattr(QFileDialog, "getOpenFileNames",
                   staticmethod(lambda *a, **k: (asked.append("files"), (imgs[:1], ""))[1]))
    monkey.setattr(QFileDialog, "getExistingDirectory",
                   staticmethod(lambda *a, **k: (asked.append("folder"), str(tmp_path / "button"))[1]))
    try:
        w.btn_batch.click()
    finally:
        monkey.undo()
    assert asked == ["files", "folder"]
    assert (tmp_path / "button" / "batch_report.md").exists()


def test_sample_sheet_buttons(ui, tmp_path):
    w, v, msgs, tmp = ui
    ready(w)
    import pandas as pd

    from .synth import make_gel
    lad, _ = ladder(sizes=SIZES)
    imgs = [make_gel(str(tmp_path / "a.tif"), lanes={0: lad, 9: lad}),
            make_gel(str(tmp_path / "b.tif"), n_lanes=6, lanes={0: lad, 3: [(y_for_size(2500), 6000, 5)]}, seed=1)]
    sheet = str(tmp_path / "sheet.xlsx")
    monkey = pytest.MonkeyPatch()
    monkey.setattr(QFileDialog, "getOpenFileNames", staticmethod(lambda *a, **k: (imgs, "")))
    monkey.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (sheet[:-5], "")))
    try:
        w.btn_make_sheet.click()                        # ".xlsx" is added when missing
    finally:
        monkey.undo()
    df = pd.read_excel(sheet, dtype=object)
    assert list(df.image) == ["a.tif", "b.tif"] and df.marker_lanes[0] == "1, 10"
    assert any("Sample sheet saved" in m[1] for m in msgs)
    df.loc[1, ["lanes", "marker_lanes", "lane_names"]] = [6, "1", "L, x, y, s, z, e"]
    df.to_excel(sheet, index=False)
    monkey = pytest.MonkeyPatch()
    monkey.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (sheet, "")))
    monkey.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(tmp_path / "out")))
    try:
        w.btn_sheet_batch.click()
    finally:
        monkey.undo()
    s = pd.read_csv(tmp_path / "out" / "batch_summary.csv")
    assert s.lanes.tolist() == [10, 6]
    assert any("Batch finished: 2 gel(s)" in m[1] for m in msgs)
    # a sheet with a mistake: a plain message, no batch
    pd.DataFrame({"image": ["a.tif"], "ladder": ["no such ladder"]}).to_excel(sheet, index=False)
    w.batch_from_sheet(sheet, str(tmp_path / "out2"))
    assert msgs[-1][0] == "critical" and "row 2: ladder 'no such ladder'" in msgs[-1][1]
    assert not (tmp_path / "out2").exists()


def test_picture_opened_with_napari_is_taken_over(ui, tmp_path):
    # user report: File > Open showed the picture, but autogel did not "recognise" it
    w, v, msgs, tmp = ui
    from .synth import make_gel
    lad, _ = ladder(sizes=SIZES)
    other = make_gel(str(tmp_path / "other.tif"), n_lanes=6, lanes={0: lad})
    v.open(other)                                          # what napari's File > Open does
    pump(1.5)
    assert w.ga is not None and os.path.abspath(w.ga.path) == os.path.abspath(other)
    assert [l.name for l in v.layers if l.name == "other"] == []      # no stray plain copy
    assert "gel" in v.layers
    w.sp_lanes.setValue(6)
    w.detect_lanes()
    assert len(w.ga.lanes) == 6


def test_mark_gel_area(ui):
    # user report: tray edges taken for wells and bands; the fix is a box around the gel
    w, v, msgs, tmp = ui
    ready(w)
    w.open_step("lanes")
    assert w.btn_gel_area.isVisibleTo(w)                  # Easy mode too
    assert "analysed region" not in v.layers               # made only when needed
    rl = w._ensure_layer("analysed region")
    rl.add_rectangles([np.array([[0, 0], [0, 999], [1199, 999], [1199, 0]], float)])   # an old box
    pump(1.5)
    w.btn_gel_area.click()
    assert v.layers.selection.active is rl and rl.mode == "add_rectangle" and len(rl.data) == 0
    assert "Drag a box around the gel" in w.lbl_status.text()
    # user report: the box "stopped in the middle" - a drag that pauses must not be applied
    # half-way: napari reports the drag in progress ("adding") and its end ("added")
    from napari.layers.base._base_constants import ActionType
    before = list(w.ga.params.crop)                       # the old box from above
    w._schedule("crop", type("E", (), {"action": ActionType.ADDING})())
    pump(1.5)                                              # the user is still dragging
    assert list(w.ga.params.crop) == before                # nothing applied half-way
    rl.add_rectangles([np.array([[30, 60], [30, 960], [1150, 960], [1150, 60]], float)])
    pump(1.5)                                              # edits apply after a short pause
    assert [round(x) for x in w.ga.params.crop] == [30, 1150, 60, 960]
    assert len(w.ga.lanes) == 10 and all(l.y0 >= 30 and l.y1 <= 1150 for l in w.ga.lanes)
    assert all(l.x0 >= 60 and l.x1 <= 960 for l in w.ga.lanes) and w.ga.bands
    # the box stays selected so it can be corrected; the status line says how
    assert rl.mode == "select" and rl.selected_data == {0}
    assert "10 lanes found inside the box" in w.lbl_status.text()
    assert w.chk_crop.isChecked()
    # user report: unticking "only the gel" did not remove the drawn box
    w.chk_crop.setChecked(False)
    assert w.ga.params.crop is None and len(rl.data) == 0
    assert "whole picture" in w.lbl_status.text()
    w.detect_lanes()
    assert max(l.y1 for l in w.ga.lanes) > 1150             # lanes over the whole picture again


def test_figure_tools(ui, tmp_path):
    # user request: texts, arrows, movable and rotatable lane names; PNG + editable SVG
    w, v, msgs, tmp = ui
    ready(w)
    # out of the way until used (user report: the layer list looked overloaded)
    assert "figure labels" not in v.layers and "figure arrows" not in v.layers
    assert {"analysed region", "gel splits"}.isdisjoint(l.name for l in v.layers)
    w.ed_fig_text.setText("PCR product")
    w.btn_fig_text.click()
    lab, arr = v.layers["figure labels"], v.layers["figure arrows"]
    assert lab.visible and v.layers.selection.active is lab
    assert [a["text"] for a in w.ga.annotations if a["kind"] == "text"] == ["PCR product"]
    assert len(lab.data) == 11                             # 10 lane names + the text
    # drag lane 3's name and rotate it (select, then the angle field)
    k = next(i for i in range(len(lab.data)) if lab.features["kind"].iloc[i] == "lane"
             and lab.features["lane"].iloc[i] == 2)
    d = np.array(lab.data)
    d[k] = d[k] + [-30, 15]
    lab.data = d
    pump(1.5)
    lab.selected_data = {k}
    w.sp_fig_angle.setValue(90)
    placed = [a for a in w.ga.annotations if a["kind"] == "lane"]
    assert len(placed) == 1 and placed[0]["lane"] == 2 and placed[0]["angle"] == 90
    # delete lane 5's name: hidden on the figure
    k5 = next(i for i in range(len(lab.data)) if lab.features["kind"].iloc[i] == "lane"
              and lab.features["lane"].iloc[i] == 4)
    lab.selected_data = {k5}
    lab.remove_selected()
    pump(1.5)
    assert any(a["kind"] == "lane" and a["lane"] == 4 and a.get("hidden") for a in w.ga.annotations)
    # arrow: the button switches to drawing; one drawn line becomes an arrow
    w.btn_fig_arrow.click()
    assert v.layers.selection.active is arr and arr.mode == "add_line"
    arr.add_lines([np.array([[700, 600], [560, 420]], float)])
    pump(1.5)
    a = [x for x in w.ga.annotations if x["kind"] == "arrow"]
    assert len(a) == 1 and (a[0]["x1"], a[0]["y1"]) == (420, 560) and arr.mode == "select"
    # preview and save
    dlg = w.btn_fig_preview.click() or w._preview
    assert dlg.isVisible()
    dlg.close()
    out = str(tmp_path / "fig.png")
    monkey = pytest.MonkeyPatch()
    monkey.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (out[:-4], "")))
    try:
        w.btn_fig_save.click()
    finally:
        monkey.undo()
    assert os.path.exists(out) and os.path.exists(out[:-4] + ".svg")
    assert any("Figure saved" in m[1] for m in msgs)
    # the notes are part of the session
    w.ga.save_session(str(tmp_path / "s.json"))
    import json
    kinds = sorted(a["kind"] for a in json.loads(Path(tmp_path / "s.json").read_text(encoding="utf-8"))["annotations"])
    assert kinds == ["arrow", "lane", "lane", "text"]          # moved + hidden lane name, text, arrow


def test_copy_and_insert_figure(ui, monkeypatch):
    # user request: put the figure into Word / PowerPoint / Excel via buttons (Windows and Mac)
    w, v, msgs, tmp = ui
    ready(w)
    from qtpy.QtWidgets import QApplication

    from autogel import office
    QApplication.clipboard().clear()
    w.btn_fig_copy.click()
    img = clip_image()
    assert not img.isNull() and img.width() > 200
    assert "Figure copied" in w.lbl_status.text()
    seen = []

    def fake_insert(app, png):
        seen.append((app, png))
        return f"Figure inserted into Test.{app}"
    monkeypatch.setattr(office, "insert", fake_insert)
    QApplication.clipboard().clear()
    # three separate buttons, no menu
    names = [w.btn_fig_word.text(), w.btn_fig_powerpoint.text(), w.btn_fig_excel.text()]
    assert names == ["Word", "PowerPoint", "Excel"]
    w.open_step("figure")
    assert all(b.isVisibleTo(w) for b in (w.btn_fig_word, w.btn_fig_powerpoint, w.btn_fig_excel))
    w.btn_fig_powerpoint.click()
    assert seen and seen[0][0] == "powerpoint" and os.path.exists(seen[0][1])
    assert not clip_image().isNull()     # copied first, in any case
    assert "Figure inserted into Test.powerpoint" in w.lbl_status.text()
    assert w.ga.log[-1]["step"] == "insert_figure"

    def not_open(app, png):
        raise office.OfficeError("Word is not open. Open the document you want the figure in, then try again.")
    monkeypatch.setattr(office, "insert", not_open)
    w.btn_fig_word.click()
    assert "Word is not open" in msgs[-1][1]
    assert not clip_image().isNull()


def test_figure_label_style_controls(ui):
    # user request: size, colour, bold per label; one font for the figure
    w, v, msgs, tmp = ui
    ready(w)
    w.ed_fig_text.setText("note")
    w.btn_fig_text.click()
    lab, arr = v.layers["figure labels"], v.layers["figure arrows"]
    # select lane 2's name: the controls show its (default) style
    k = next(i for i in range(len(lab.data)) if lab.features["kind"].iloc[i] == "lane"
             and lab.features["lane"].iloc[i] == 1)
    v.layers.selection.active = lab
    lab.selected_data = {k}
    w._figure_label_selected()
    assert w.sp_fig_lsize.value() == 1.0 and w.cb_fig_color.currentText() == "automatic"
    w.sp_fig_lsize.setValue(1.5)
    w.cb_fig_color.setCurrentText("blue")
    w.chk_fig_bold.setChecked(True)
    lane2 = [a for a in w.ga.annotations if a["kind"] == "lane" and a["lane"] == 1]
    assert lane2 and lane2[0]["size"] == 1.5 and lane2[0]["color"] == "#0072B2" and lane2[0]["bold"]
    # the text keeps its own (default) style
    note = next(a for a in w.ga.annotations if a["kind"] == "text")
    assert "color" not in note and "size" not in note
    # a new text takes the current controls
    w.ed_fig_text.setText("second")
    w.btn_fig_text.click()
    second = next(a for a in w.ga.annotations if a.get("text") == "second")
    assert second["size"] == 1.5 and second["color"] == "#0072B2" and second["bold"]
    # arrow colour
    w.btn_fig_arrow.click()
    arr.add_lines([np.array([[700, 600], [560, 420]], float)])
    pump(1.5)
    v.layers.selection.active = arr
    arr.selected_data = {0}
    w.cb_fig_color.setCurrentText("green")
    assert next(a for a in w.ga.annotations if a["kind"] == "arrow")["color"] == "#009E73"
    # font for the whole figure
    assert w.cb_fig_font.count() >= 1 and w._fig_options().font == w.cb_fig_font.currentText()


def test_window_layout_is_remembered():
    # user request: panel widths had to be adjusted at every start
    from qtpy.QtCore import QSettings, Qt

    from autogel import napari_widget as nw
    s = QSettings("autogel", "autogel")
    keep = {k: s.value(k) for k in nw.LAYOUT_KEYS}           # the user's own layout stays untouched
    msgs = []
    orig = QMessageBox.information
    QMessageBox.information = staticmethod(lambda *a, **k: msgs.append(a))
    try:
        nw.clear_layout()

        def open_window():
            v = napari.Viewer(show=True)
            w = nw.AutogelWidget(v)
            dock = v.window.add_dock_widget(w, name="autogel", area="right")
            win = v.window._qt_window
            restored = nw.restore_layout(win)
            win.installEventFilter(nw._LayoutSaver(win, w))
            pump(0.5)
            return v, w, win, dock, restored

        v, w, win, dock, restored = open_window()
        assert not restored                                  # nothing saved yet: napari's default
        win.showNormal()
        # sizes that fit the screen it runs on (CI's virtual macOS screen is small)
        screen = win.screen().availableGeometry()
        W, H = int(0.8 * screen.width()), int(0.8 * screen.height())
        win.resize(W, H)
        pump(0.3)
        W = win.width()                                      # what the window manager allowed
        win.resizeDocks([dock], [int(0.55 * W)], Qt.Orientation.Horizontal)
        pump(0.5)
        width = dock.width()
        assert width >= 0.45 * W                            # clearly wider than the default
        w.shutdown()
        v.close()                                            # closing saves the layout
        pump(0.5)
        assert s.value(nw.LAYOUT_KEYS[1]) is not None
        v, w, win, dock, restored = open_window()
        tol = max(10, 0.05 * W)                              # Qt re-lays out docks to the pixel only roughly
        assert restored and abs(win.width() - W) <= tol and abs(dock.width() - width) <= tol
        w.reset_layout()                                     # Help > Reset window layout
        assert s.value(nw.LAYOUT_KEYS[1]) is None and msgs
        w.shutdown()
        v.close()                                            # ... and nothing is saved on closing
        pump(0.5)
        assert s.value(nw.LAYOUT_KEYS[1]) is None
    finally:
        QMessageBox.information = orig
        for k, val in keep.items():
            if val is None:
                s.remove(k)
            else:
                s.setValue(k, val)


def test_next_band_to_check(ui):
    w, v, msgs, tmp = ui
    ready(w)
    w.open_step("bands")
    assert w.btn_next_check.isVisibleTo(w)            # in Easy mode too
    w.df = w.df.assign(band_probability=1.0)
    w.btn_next_check.click()
    assert "No bands left to check" in w.lbl_status.text()
    # two unsure bands: the more doubtful one comes first, then they cycle
    samples = [k for k, b in enumerate(w.ga.bands) if b.lane not in (0, 9)]
    i, j = samples[2], samples[6]
    k_marker = next(k for k, b in enumerate(w.ga.bands) if b.lane == 0)
    w.df.loc[k_marker, "band_probability"] = 0.001     # ladder lanes: checked by the calibration
    w.df.loc[i, "band_probability"] = 0.05
    w.df.loc[j, "band_probability"] = 0.01
    w._refresh_layers()
    assert w._doubtful() == [j, i]
    bands = v.layers["bands"]
    for expect, nth in ((j, 1), (i, 2), (j, 1)):
        w.btn_next_check.click()
        assert bands.selected_data == {expect}
        assert w._focus_lane == w.ga.bands[expect].lane
        assert f"Band {nth} of 2 to check" in w.lbl_status.text()
    # grey colour follows the same rule
    from matplotlib.colors import to_rgba

    from autogel.napari_widget import DOUBT_BAND
    assert np.allclose(bands.edge_color[j], to_rgba(DOUBT_BAND))
    assert not np.allclose(bands.edge_color[0], to_rgba(DOUBT_BAND))
    # delete the band just shown (as with the Delete key): the next click must not skip one
    w.btn_next_check.click()
    assert bands.selected_data == {i}
    w.btn_next_check.click()
    assert bands.selected_data == {j}
    n = len(w.ga.bands)
    bands.remove_selected()
    pump(1.5)                                          # edits apply after a short pause
    assert len(w.ga.bands) == n - 1
    w.df = w.df.assign(band_probability=1.0)           # the edit recomputed the table
    w.df.loc[i, "band_probability"] = 0.05             # i < j: its index did not shift
    assert i < j
    w._refresh_layers()
    w.btn_next_check.click()
    assert bands.selected_data == {i}
    assert "Band 1 of 1 to check" in w.lbl_status.text()


def test_gels_side_by_side_and_split_line(ui):
    w, v, msgs, tmp = ui
    from .gallery import SCENARIOS, render
    sc = {s.name: s for s in SCENARIOS}["agarose_side_by_side"]
    path, _ = render(sc, str(tmp))
    w.open_image(path)
    w.sp_cols.setValue(2)
    w.sp_lanes.setValue(10)
    w.detect_lanes()
    assert len(w.ga.lanes) == 20 and {l.column for l in w.ga.lanes} == {0, 1}
    assert [w.ga.lanes[0].name, w.ga.lanes[10].name] == ["A1", "B1"]
    lines = v.layers["gel splits"].data
    assert len(lines) == 1 and 880 < np.mean(lines[0][:, 1]) < 980
    v.layers["gel splits"].data = [lines[0] + np.array([0, 10])]     # drag the split right
    pump()
    assert any(e["step"] == "set_columns" and "moved" in str(e["params"]) for e in w.ga.log)
    assert len(w.ga.lanes) == 20
    # markers of gel A must not calibrate gel B: give markers only in gel A
    w.ed_marker_lanes.setText("1, 10")
    w.cb_preset.setCurrentText("custom")
    from .gallery import DNA_LADDER
    w.ed_sizes.setText(", ".join(map(str, DNA_LADDER)))
    w.quantify()
    assert w.df[w.df.lane > 10]["size_bp"].isna().all()


def test_curved_lanes_drawn_and_editable(ui):
    w, v, msgs, tmp = ui
    from .gallery import SCENARIOS, render
    path, _ = render({s.name: s for s in SCENARIOS}["agarose_curved_lanes"], str(tmp))
    w.open_image(path)
    w.chk_curved.setChecked(True)
    w.sp_lanes.setValue(12)
    w.detect_lanes()
    w.detect_bands()
    layer = v.layers["lanes"]
    kinds = list(layer.shape_type)
    assert "polygon" in kinds and kinds.count("polygon") == sum(bool(l.bend) for l in w.ga.lanes)
    n_log = len(w.ga.log)
    layer.data = list(layer.data)            # data event without a real change
    pump()
    assert not any(e["step"] == "set_lanes" for e in w.ga.log[n_log:])
    # bands sit on the bent lane
    k = max(range(len(w.ga.lanes)), key=lambda i: abs(w.ga.lanes[i].dx(w.ga.lanes[i].y1)))
    lane = w.ga.lanes[k]
    b = max((b for b in w.ga.bands if b.lane == k), key=lambda b: b.y)
    box = [np.asarray(s) for s in v.layers["bands"].data][w.ga.bands.index(b)]
    assert abs(box[:, 1].mean() - lane.x_at(b.y)) < 1.5
    # drag the curved lane 6 px right: still curved, same name, edit logged
    data = [np.asarray(s, float) for s in layer.data]
    data[k] = data[k] + np.array([0, 6])
    layer.data = data
    pump()
    new = w.ga.lanes[k]
    assert any(e["step"] == "set_lanes" for e in w.ga.log[n_log:])
    assert new.bend and new.name == lane.name
    assert new.x_at(new.y1) == pytest.approx(lane.x_at(lane.y1) + 6, abs=1.0)


def test_new_band_and_mass_options_reach_the_analysis(ui, tmp_path, monkeypatch):
    w, v, msgs, _ = ui
    w.btn_expert.setChecked(True)
    open_all(w)
    for chk in (w.chk_floor, w.chk_deconv, w.chk_shoulder, w.chk_curved):
        assert chk.isVisibleTo(w)
    w.chk_floor.setChecked(False)
    w.chk_shoulder.setChecked(True)
    w.chk_curved.setChecked(False)          # default off; checked elsewhere
    ready(w)
    p = w.ga.params
    assert (p.noise_floor, p.split_shoulders, p.curved_lanes) == (False, True, False)
    w.chk_deconv.setChecked(False)
    w.cb_mass.setCurrentText("one slope through origin")
    w.quantify()
    assert p.deconvolve is False and p.mass_model == "linear"
    assert w.ga.mass_fit["model"] == "linear" and "through origin" in w.lbl_cal.text()
    w.cb_mass.setCurrentText("size-dependent")
    w.quantify()
    assert w.ga.mass_fit["model"] in ("size", "linear") and "typical error" in w.lbl_cal.text()
    # a saved session restores the switches
    s = tmp_path / "s.json"
    w.ga.save_session(str(s))
    w.chk_shoulder.setChecked(False)
    w.chk_floor.setChecked(True)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(s), ""))
    w._open_session_dialog()
    assert w.chk_shoulder.isChecked() and not w.chk_floor.isChecked() and not w.chk_curved.isChecked()
    assert w.cb_mass.currentText() == "size-dependent"


def test_western_blot_workflow(ui, monkeypatch, tmp_path):
    """Chemiluminescence image + white-light marker image, loading-control normalisation."""
    w, v, msgs, _ = ui
    from .test_compare import AMOUNT, _western
    chemi, marker = _western(tmp_path)
    w.open_image(chemi)
    assert w.cb_channel.count() == 1 and not w.cb_marker_ch.isEnabled()      # plain grey image
    w.sp_lanes.setValue(10)
    w.detect_lanes()
    w.detect_bands()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (marker, ""))
    w._add_image_dialog()
    assert [w.cb_marker_ch.itemText(i) for i in range(w.cb_marker_ch.count())] == \
        ["same image", "1: image", "2: marker"]
    assert w.cb_channel.itemText(w.cb_channel.count() - 1) == "all channels"
    w.cb_preset.setCurrentText("Bio-Rad Precision Plus Protein Dual Color (1610374)")
    w.ed_marker_lanes.setText("1")
    w.cb_marker_ch.setCurrentIndex(2)
    assert w.ga.params.marker_channel == 1 and sum(b.lane == 0 for b in w.ga.bands) == 10
    w.cb_norm.setCurrentText("loading-control band")
    w.sp_lc.setValue(42)
    w.sp_ref_lane.setValue(2)
    w.quantify()
    tgt = w.df[(~w.df.is_marker) & w.df.size_kDa.between(50, 60)]
    fc = dict(zip(tgt.lane, tgt.fold_change))
    for k, amount in AMOUNT.items():
        assert fc[k + 1] == pytest.approx(amount, rel=0.08), k
    # switching the analysed channel shows that image and keeps lanes/bands
    n_bands = len(w.ga.bands)
    w.cb_channel.setCurrentIndex(2)
    assert w.ga.params.channel == 1 and np.allclose(v.layers["gel"].data, w.ga.gel.channels[1])
    assert len(w.ga.bands) == n_bands
    w.cb_channel.setCurrentIndex(0)
    # the session restores images and choices
    s = tmp_path / "wb.json"
    w.ga.save_session(str(s))
    w.cb_norm.setCurrentText("none")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(s), ""))
    w._open_session_dialog()
    assert w.cb_norm.currentText() == "loading-control band" and w.sp_lc.value() == 42
    assert w.cb_marker_ch.currentData() == 1 and w.sp_ref_lane.value() == 2


def test_rna_checkbox_shows_ratio(ui, tmp_path):
    w, v, msgs, _ = ui
    from .synth import make_gel
    from .test_compare import RNA_LAD, y_nt
    lanes = {0: [(y_nt(s), 6000, 4) for s in RNA_LAD]}
    lanes.update({k: [(y_nt(5000), 8000, 5), (y_nt(1900), 4200, 5)] for k in range(1, 9)})
    w.open_image(make_gel(str(tmp_path / "rna.tif"), lanes=lanes, noise=30))
    w.sp_lanes.setValue(10)
    w.detect_lanes()
    w.detect_bands()
    w.cb_preset.setCurrentText("NEB ssRNA Ladder (N0362)")
    w.ed_marker_lanes.setText("1")
    w.chk_rna.setChecked(True)
    w.quantify()
    assert "RNA 28S/18S" in w.lbl_cal.text()
    assert "rna_28s_18s" in w.ga.lanes_table()


def test_auto_crop_checkbox_and_region_drag(ui, tmp_path):
    w, v, msgs, _ = ui
    from .test_core import _gel_in_frame
    path, (y0, y1, x0, x1) = _gel_in_frame(tmp_path)
    w.open_image(path)
    w.btn_expert.setChecked(True)
    w.chk_crop.setChecked(True)
    w.sp_lanes.setValue(10)
    w.detect_lanes()
    assert w.ga.params.auto_crop and len(v.layers["analysed region"].data) == 1
    assert all(x0 - 10 < l.x < x1 + 10 for l in w.ga.lanes)
    rect = np.asarray(v.layers["analysed region"].data[0], float)
    v.layers["analysed region"].data = [rect + np.array([0, 40])]      # drag 40 px to the right
    pump()
    assert w.ga.params.crop is not None and abs(w.ga.region()[2] - (rect[:, 1].min() + 40)) < 2
    assert any(e["step"] == "set_crop" for e in w.ga.log)


def test_ai_button_and_checker_spin(ui, monkeypatch):
    w, v, msgs, _ = ui
    from autogel import ai
    ready(w)
    monkeypatch.setattr(ai, "available", lambda: (False, "the AI extra is not installed (pip install autogel[ai])"))
    w.ai_second_opinion()
    assert any("pip install autogel[ai]" in m[1] for m in msgs)
    from .test_models import _fake_network
    _fake_network(monkeypatch, w.ga, keep_lanes=set(range(10)))
    n0 = len(w.ga.bands)
    w.ai_second_opinion()
    assert len(w.ga.bands) >= n0 and "ai_support" in w.df and len(w.df) == len(w.ga.bands)
    assert len(v.layers["bands"].data) == len(w.ga.bands)
    assert any(e["step"] == "ai_review" for e in w.ga.log)
    w.btn_expert.setChecked(True)
    w.open_step("bands")
    assert w.sp_checker.isVisibleTo(w)
    w.sp_checker.setValue(0.3)
    w.detect_bands()
    assert w.ga.params.checker_filter == pytest.approx(0.3)


def test_help_menu_guide_and_tour(ui, monkeypatch):
    w, v, msgs, _ = ui
    from autogel import help_dialog
    opened = []
    monkeypatch.setattr(help_dialog.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()) or True)
    acts = {a.text(): a for a in w.btn_help.menu().actions() if a.text()}
    assert {"Quick tour", "User guide  (F1)", "Full manual (online)", "Report a problem or idea (online)"} <= set(acts)
    acts["Full manual (online)"].trigger()
    acts["Report a problem or idea (online)"].trigger()
    assert any("USER_MANUAL" in u for u in opened) and any("issues" in u for u in opened)
    # guide: offline, sections, search
    w.show_guide()
    g = w._guide
    assert g.isVisible() and g.toc.count() >= 8
    g.search.setText("saturated")
    assert 0 < g.toc.count() < len(g.sections)
    g.search.setText("no such word xyz")
    assert g.toc.count() == 0
    g.search.clear()
    w.show_guide("Step 4: Marker (ladder)")
    assert g.toc.currentItem().text() == "Step 4: Marker (ladder)"
    # tour: every step points at an existing part of the panel; the frame is removed again
    w.show_tour()
    t = w._tour
    # a step of the panel is framed as a whole (header and content) and unfolded first
    section = {attr: w.steps[key] for key, attr, _n, _t in w.STEP_SPECS}
    framed = {n: section.get(n, getattr(w, n)) for _, _, n in help_dialog.TOUR if n}
    css = {n: f.styleSheet() for n, f in framed.items()}
    for k, (_, _, target) in enumerate(help_dialog.TOUR):
        t.go(k)
        if target:
            f = framed[target]
            assert f is t._framed and "E69F00" in f.styleSheet()
            if target in section:
                assert f.expanded and getattr(w, target).isVisibleTo(w)
    t.close()
    assert all(f.styleSheet() == css[n] for n, f in framed.items())


def test_guide_is_plain_language():
    # user request: no technical jargon in the in-app help (the full manual keeps the details)
    from autogel.help_dialog import GUIDE_PATH, TOUR
    with open(GUIDE_PATH, encoding="utf-8") as f:
        text = f.read().lower() + " ".join(t + " " + x for t, x, _ in TOUR).lower()
    for word in ("deconvol", "rolling ball", "r²", "regression", "gaussian", "pipeline", "algorithm",
                 "signal/noise", "snr", "threshold", "parameter", "onnx", "pixel", "calibration curve",
                 "dynamic programming", "csv", "json"):
        assert word not in text, word


# ----------------------------------------------------------------- 2026-12-01 user requests (2)
def test_ladder_change_updates_without_requantifying(ui):
    # user report: a new ladder showed in the export but not in the preview
    w, v, msgs, _ = ui
    ready(w)
    from autogel import figure
    from autogel.markers import PRESETS
    name = "NEB 1 kb (N3232)"
    w.cb_preset.setCurrentText(name)                     # no Calibrate & quantify pressed
    assert w.ga.params.marker_preset == name and w.ga.params.marker_sizes == PRESETS[name]["sizes"]
    assert w.ga.calibrations and w.ga.calibrations[0].sizes == PRESETS[name]["sizes"][:len(w.ga.calibrations[0].sizes)]
    ticks = {t[2] for t in figure.figure_items(w.ga, w.df, w._fig_options())["ticks"]}
    assert ticks & {f"{s:g}" for s in PRESETS[name]["sizes"]}
    # typed sizes are picked up when the field is left, as before only by Export
    w.cb_preset.setCurrentText("custom")
    w.ed_sizes.setText(", ".join(map(str, SIZES)))
    w.ed_sizes.editingFinished.emit()
    assert w.ga.params.marker_sizes == [float(s) for s in SIZES]


def test_size_labels_for_selected_bands(ui, tmp_path, monkeypatch):
    w, v, msgs, _ = ui
    ready(w)
    from autogel import figure
    bl = v.layers["bands"]
    bl.selected_data = set()
    w.btn_fig_bandsizes.click()
    assert "Select bands first" in w.lbl_status.text() and not figure._band_size_ticks(w.ga)
    k = next(i for i, b in enumerate(w.ga.bands) if b.lane == 4)       # a sample band
    bl.selected_data = {k}
    w.btn_fig_bandsizes.click()
    ticks = figure._band_size_ticks(w.ga)
    assert len(ticks) == 1 and ticks[0][2].endswith(" bp") and ticks[0][3] == "right"
    size = float(w.df.iloc[k][f"size_{w.ga.params.marker_unit}"])
    assert abs(float(ticks[0][2].split()[0]) - size) / size < 0.01          # 3 significant digits
    # in the figure, kept when the figure layers are read back, and in the saved session
    assert ticks[0] in figure.figure_items(w.ga, w.df, w._fig_options())["ticks"]
    w._fig_layers(show=True)
    w._sync_figure()
    assert any(a["kind"] == "bandsize" for a in w.ga.annotations)
    png, svg = w.save_figure(str(tmp_path / "fig.png")) or (None, None)
    assert ticks[0][2] in Path(svg).read_text(encoding="utf-8")
    sess = str(tmp_path / "s.json")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (sess, ""))
    w.save_session()
    from autogel.analysis import GelAnalysis
    assert any(a["kind"] == "bandsize" for a in GelAnalysis.load_session(sess).annotations)
    w.btn_fig_bandsizes_clear.click()
    assert not any(a["kind"] == "bandsize" for a in w.ga.annotations)


def test_copy_and_insert_lane_graph(ui, monkeypatch):
    w, v, msgs, _ = ui
    ready(w)
    from qtpy.QtWidgets import QApplication

    from autogel import office
    QApplication.clipboard().clear()
    w.btn_graph_copy.click()
    one = clip_image()
    assert not one.isNull() and "lane(s) 1 copied" in w.lbl_status.text()
    v.layers["lanes"].selected_data = {1, 3, 4}                 # several lanes: stacked graphs
    w.btn_graph_copy.click()
    three = clip_image()
    assert three.height() > 2.5 * one.height() and "lane(s) 2, 4, 5" in w.lbl_status.text()
    seen = []
    monkeypatch.setattr(office, "insert", lambda app, png: seen.append((app, png)) or f"Figure inserted into T.{app}")
    w.btn_graph_excel.click()
    assert seen[0][0] == "excel" and seen[0][1].endswith("autogel_lane_graph.png")
    assert "Lane graph inserted into T.excel" in w.lbl_status.text()
    assert w.ga.log[-1]["step"] == "insert_lane_graph" and w.ga.log[-1]["params"]["lanes"] == [2, 4, 5]
    # clipboard held by another program: said plainly; inserting still works (it uses the file)
    monkeypatch.setattr(w, "_to_clipboard", lambda img: False)
    w.btn_graph_copy.click()
    assert "Could not copy" in w.lbl_status.text()
    w.btn_fig_copy.click()
    assert "Could not copy" in w.lbl_status.text()
    w.btn_graph_word.click()
    w.btn_fig_powerpoint.click()
    assert [a for a, _ in seen] == ["excel", "word", "powerpoint"]


def test_undo(ui):
    w, v, msgs, _ = ui
    ready(w)
    pump(0.3)
    assert w.btn_undo.isEnabled()
    n = len(w.ga.bands)
    w.open_step("bands")
    w.btn_bands_select.click()
    v.layers["bands"].selected_data = {0, 1}
    w.btn_bands_delete.click()
    pump()
    assert len(w.ga.bands) == n - 2
    w.btn_undo.click()
    assert len(w.ga.bands) == n and len(v.layers["bands"].data) == n
    assert len(w.df) == n and "Undone" in w.lbl_status.text()
    # a lane moved by hand, then Ctrl+Z
    ll = v.layers["lanes"]
    x0 = w.ga.lanes[3].x0
    d = list(ll.data)
    d[3] = d[3] + np.array([0, 15])
    ll.data = d
    pump()
    assert w.ga.lanes[3].x0 != x0
    w._undo_key.activated.emit()
    assert w.ga.lanes[3].x0 == x0
    # the ladder setting comes back too
    w.cb_preset.setCurrentText("NEB 1 kb (N3232)")
    pump(0.3)
    w.btn_undo.click()
    assert w.ga.params.marker_sizes == [float(s) for s in SIZES] and w.cb_preset.currentText() == "custom"
    # turning the picture starts a new history (it opens the picture again, without lanes)
    w._rot90()
    pump(0.3)
    assert not w.btn_undo.isEnabled()
    w._undo_key.activated.emit()
    assert "Nothing to undo" in w.lbl_status.text()


def test_view_reversed_changes_only_the_display(ui):
    # user request: reverse the colours on screen for any gel, not only with the Coomassie setting
    w, v, msgs, _ = ui
    from qtpy.QtCore import QSettings
    inv = w.ga.params.invert
    assert w.chk_view_reversed.isVisibleTo(w)                         # Easy mode, step 1
    w.chk_view_reversed.setChecked(True)
    assert v.layers["gel"].colormap.name == "gray_r" and w.ga.params.invert == inv
    assert QSettings("autogel", "autogel").value("view_reversed") == "1"
    w.sp_lanes.setValue(10)
    w.detect_lanes()
    assert v.layers["gel"].colormap.name == "gray_r"
    w.chk_view_reversed.setChecked(False)
    assert v.layers["gel"].colormap.name == "gray"
    assert QSettings("autogel", "autogel").value("view_reversed") == "0"


def test_step_badges_and_no_automatic_folding(ui):
    w, v, msgs, _ = ui
    sec = w.steps
    assert sec["image"].badge.property("state") == "done"
    assert sec["lanes"].badge.property("state") == "current" and sec["bands"].badge.property("state") == "todo"
    assert not sec["compare"].badge.isVisibleTo(w)                    # no number: no badge
    ready(w)
    assert sec["lanes"].badge.text() == "✓" and sec["lanes"].lbl_summary.text().startswith("10 lanes")
    assert sec["lanes"].expanded and sec["bands"].expanded          # finished steps stay open


def test_well_line_shown_and_movable(ui):
    """After 'Detect lanes' the wells' lower edge is a line that can be dragged; bands start
    below it and migration is measured from it. Undo takes it back."""
    w, v, msgs, _ = ui
    from qtpy.QtWidgets import QPushButton
    btns = {b.text(): b for b in w.findChildren(QPushButton)}
    w.sp_lanes.setValue(10)
    btns["Detect lanes"].click()
    pump(0.5)
    assert "wells" in v.layers
    wl = v.layers["wells"]
    assert len(wl.data) == 1
    names = [l.name for l in v.layers]
    assert names.index("wells") < names.index("lanes")         # under the lanes: never in the way
    assert v.layers.selection.active is not wl                   # did not steal the active layer
    y_old = float(np.mean(wl.data[0][:, 0]))
    assert abs(y_old - w.ga.lanes[3].origin) < 1
    btns["Detect bands (all lanes)"].click()
    pump(0.5)
    n_before = len(w.ga.bands)
    first = min(b.y for b in w.ga.bands if b.lane == 3)
    # drag the line just below the sample lanes' upper band, as a user would
    line = np.asarray(wl.data[0], float).copy()
    line[:, 0] = first + 8
    wl.data = [line]
    pump(1.0)
    assert all(abs(l.origin - (first + 8)) < 0.5 for l in w.ga.lanes)
    assert not [b for b in w.ga.bands if b.source == "auto" and b.y < first + 8]
    assert len(w.ga.bands) < n_before
    assert any(e["step"] == "set_well" for e in w.ga.log)
    assert "Well line moved" in w.lbl_status.text()
    assert abs(float(np.mean(v.layers["wells"].data[0][:, 0])) - (first + 8)) < 0.5
    # detecting bands again keeps to the new line
    btns["Detect bands (all lanes)"].click()
    pump(0.5)
    assert min(b.y for b in w.ga.bands) >= first + 8
    w.btn_undo.click()           # the second detection found the same bands: one step back
    pump(0.5)
    assert len(w.ga.bands) == n_before
    assert abs(float(np.mean(v.layers["wells"].data[0][:, 0])) - y_old) < 0.5


def test_wheel_does_not_change_fields_while_scrolling(ui):
    """Scrolling the panel over a number field leaves it alone until the field is clicked."""
    w, v, msgs, _ = ui
    from qtpy.QtCore import QPoint, QPointF, Qt
    from qtpy.QtGui import QWheelEvent
    from qtpy.QtWidgets import QApplication
    sp = w.sp_lanes
    before = sp.value()

    def wheel():
        ev = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, -120),
                         Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                         Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(sp, ev)
        pump(0.1)
    sp.clearFocus()
    wheel()
    assert sp.value() == before
    sp.setFocus()
    if sp.hasFocus():                    # hidden test window: focus may not be granted
        wheel()
        assert sp.value() != before


def test_helper_layers_offer_no_drawing_but_still_show(ui):
    """'highlight' and the size label layers only show things: picking a drawing tool there goes
    back to moving the view with a plain hint, and autogel still draws the highlight."""
    w, v, msgs, _ = ui
    ready(w)
    for name in ("highlight", "sizes left", "sizes right"):
        v.layers[name].mode = "add_rectangle" if name == "highlight" else "add"
        pump(0.1)
        assert str(v.layers[name].mode) == "pan_zoom"
    assert "only shows things" in w.lbl_status.text()
    w._highlight(2, 0)
    assert len(v.layers["highlight"].data) >= 1


def test_red_rows_are_explained(ui):
    """Overexposed bands are red in Results with a tooltip, and a line under the table says why."""
    w, v, msgs, _ = ui
    ready(w)
    w.df.loc[0, "saturated"] = True
    w._fill_table()
    assert w.lbl_table_legend.isVisibleTo(w)
    assert "overexposed" in w.table.item(0, 0).toolTip().lower()
    w.df["saturated"] = False
    w._fill_table()
    assert not w.lbl_table_legend.isVisibleTo(w)


def test_copy_methods_text(ui):
    """'Copy methods text' puts the methods paragraph on the clipboard as plain text."""
    w, v, msgs, _ = ui
    from qtpy.QtWidgets import QApplication, QPushButton
    ready(w)
    btns = {b.text(): b for b in w.findChildren(QPushButton)}
    QApplication.clipboard().clear()
    btns["Copy methods text"].click()
    pump(0.3)
    text = QApplication.clipboard().text()
    from autogel.methods import methods_text
    assert text == methods_text(w.ga, w.df)
    assert "autogel detected 10 lanes automatically" in text and "lanes 1 and 10" in text
    assert "Methods text copied" in w.lbl_status.text()
