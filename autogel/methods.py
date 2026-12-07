"""A methods paragraph for a lab book, thesis or paper, written from what was actually done.

Built from the analysis' settings, results and log with fixed sentences - no language model:
every number in it is the one autogel used, and a step that did not happen is not mentioned.
"""
from __future__ import annotations

import importlib
import os
import platform

from . import __version__

REPO_URL = "https://github.com/erikeppinger/autogel"
_BG = {"rolling_ball": "a rolling-ball baseline (radius {r:.0f} px) subtracted from each lane profile",
       "lane_edges": "the background measured beside each lane subtracted",
       "none": "no background subtracted"}


def _num(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


# the libraries that compute the numbers (pandas and matplotlib only tabulate and draw)
_LIBS = (("NumPy", "numpy"), ("SciPy", "scipy"), ("scikit-image", "skimage"))


def _version(module: str) -> str | None:
    """Version of a library as it runs here; None when it cannot be told."""
    try:
        return str(importlib.import_module(module).__version__)
    except Exception:
        return None


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _libraries_sentence() -> str:
    libs = [f"{name} {v}" for name, mod in _LIBS if (v := _version(mod))]
    return f"Calculations used Python {platform.python_version()}" + (
        " with " + _and(libs) if libs else "") + "."


def _lanes_list(lanes: list[int]) -> str:
    return _and([str(x) for x in lanes])


def methods_text(ga, df=None) -> str:
    """One paragraph (several sentences) describing how this gel was analysed."""
    p, gel, steps = ga.params, ga.gel, [e["step"] for e in ga.log]
    reasons = [str((e.get("params") or {}).get("reason", "")) for e in ga.log]
    o = gel.orientation or {}
    info = getattr(gel, "info", None) or {}
    S = []

    h, w = (getattr(gel, "raw_shape", None) or ga.data.shape)[:2]
    bits = f"{os.path.basename(ga.path)}, {w} × {h} px, {gel.dtype}"
    if info.get("device"):
        bits += f", {info['device']}"
    if any(c.isalpha() for c in str(info.get("exposure", ""))):     # only with its unit
        bits += f", exposure {info['exposure']}"
    S.append(f"The gel image ({bits}) was analysed with autogel {__version__} ({REPO_URL}).")
    S.append(_libraries_sentence())

    turn = []
    if o.get("rot90_k"):
        turn.append(f"rotated by {90 * int(o['rot90_k'])}°")
    if o.get("flip_lr") or o.get("flip_ud"):
        turn.append("flipped")
    if o.get("angle"):
        turn.append(f"straightened by {o['angle']:+.1f}°")
    if o.get("invert"):
        turn.append("inverted so that the bands are bright")
    if turn:
        S.append("The image was " + ", ".join(turn) + ".")
    if p.crop:
        S.append("The analysis was restricted to the gel area marked by hand.")

    n_lanes = len(ga.lanes)
    if not n_lanes:
        S.append("No lanes were detected.")
        return " ".join(S)
    lanes_edited = any(s == "set_lanes" and "edited" in r for s, r in zip(steps, reasons))
    s = f"autogel detected {_num(n_lanes, 'lane')} automatically"
    if lanes_edited:
        s += " and corrected by hand"
    s += "."
    if "set_well" in steps:
        s = s[:-1] + "; the lower edge of the wells was placed by hand."
    S.append(s)

    S.append(f"Lane profiles were taken over the central {p.lane_width_frac:.0%} of each lane width, with "
             + _BG.get(p.bg_method, p.bg_method).format(r=float(p.bg_radius or 0)) + ".")
    s = (f"Bands were detected as peaks of the corrected profile (at least {p.min_snr:g} × the profile "
         "noise) and quantified as the integrated intensity over each band")
    if p.deconvolve:
        s += "; where bands touched, their signal was divided by fitting a Gaussian peak to each band"
    S.append(s + ".")
    if not ga.bands:
        S.append("No bands were found.")
        return " ".join(S)
    n_user = sum(1 for b in ga.bands if b.source == "user")
    n_ai = sum(1 for b in ga.bands if b.source == "ai")
    tail = []
    bands_edited = any(s_ == "set_bands" and "edited" in r for s_, r in zip(steps, reasons))
    if n_user:
        tail.append(f"{n_user} added or adjusted by hand")
    elif bands_edited:
        tail.append("checked and corrected by hand")
    if n_ai:
        tail.append(f"{n_ai} added from the AI second opinion")
    S.append(f"In total, {_num(len(ga.bands), 'band')} {'was' if len(ga.bands) == 1 else 'were'} measured"
             + (" (" + ", ".join(tail) + ")" if tail else "") + ".")
    if "ai_review" in steps:
        ort = _version("onnxruntime")
        S.append("The bands were checked against the GelGenie band-segmentation network "
                 "(Aquilina et al., Nature Communications 2025), run locally"
                 + (f" with onnxruntime {ort}" if ort else "") + ".")

    if ga.calibrations:
        marker = _lanes_list([c.lane + 1 for c in ga.calibrations])
        ladder = p.marker_preset if p.marker_preset and p.marker_preset != "custom" else "a size ladder"
        s = (f"Band sizes were estimated from {ladder} in lane{'s' if len(ga.calibrations) > 1 else ''} "
             f"{marker} by monotone (PCHIP) interpolation of log size against migration distance")
        if len(ga.calibrations) >= 2:
            s += ", with each ladder band's position interpolated between the marker lanes"
        S.append(s + ".")
        if p.size_min or p.size_max:
            lo, hi = ga.size_range()
            S.append(f"Sizes outside {lo:g}–{hi:g} {p.marker_unit} were marked as extrapolated.")
    mf = ga.mass_fit
    if mf:
        how = ("a size-dependent signal-per-mass curve" if mf.get("model") == "size"
               else "a straight line through the origin")
        S.append(f"Band masses were estimated from the ladder band intensities and the masses on the "
                 f"ladder's datasheet, using {how} fitted to {mf['n']} unsaturated ladder bands (typical "
                 f"error of a left-out ladder band ±{mf.get('typical_error', float('nan')):.0%}).")
    if p.norm_method == "loading_control":
        S.append("Band intensities were normalised to the loading-control band of each lane.")
    elif p.norm_method == "total_lane":
        S.append("Band intensities were normalised to the total signal of each lane.")
    if p.reference_lane:
        S.append(f"Fold changes are relative to lane {p.reference_lane}.")

    if df is not None and len(df) and "saturated" in df and df["saturated"].astype(bool).any():
        n = int(df["saturated"].astype(bool).sum())
        S.append(f"Saturated pixels were found in {_num(n, 'band')}; "
                 f"{'its intensity is' if n == 1 else 'their intensities are'} underestimated.")
    S.append("All steps and settings are recorded in the analysis log.")
    return " ".join(S)
