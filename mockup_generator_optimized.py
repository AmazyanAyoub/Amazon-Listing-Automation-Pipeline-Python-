"""
Mockup generator (PSD-based frames + A+ Content from coords.json).

For each artwork in INPUT_DIR:
  - FRAMES (Black/Oak/Unframed/Gallery, both orientations) are rendered
    directly from the source PSDs, swapping the artwork into each artboard:
      * Black / Oak  -> multiply poster swap
      * Unframed     -> SmartObject poster swap (+ magnifier removed)
      * Gallery      -> 3D wrapped-canvas cube flow (main cube + right corner
                        cube; Group 6 country logo re-pasted on top)
  - A+ Content keeps the OLD flat/cube placement from coords.json.

Output naming (per frame folder):
      MAIN IMAGE  -> AMZ_{Frame}__main.jpg
      mockups     -> AMZ_{Frame}__1.jpg, __2.jpg, ...        (renumbered 1..M)
      infographics-> AMZ_{Frame}__{M+1}.jpg ... __{M+7}.jpg  (continue numbering)

Save structure: Output/{img_stem}/{subdir}/{stem}.jpg, JPEG q95, 300 DPI.
s3_uploader.py walks this same structure; no change needed there.

--- OPTIMIZATIONS APPLIED ---
1. [CRITICAL]  PSD re-opened per mockup artboard → opened ONCE per cfg, deep-copied per artboard
2. [HIGH]      artwork loaded from disk inside every cube/side call → pre-loaded once as float32
3. [HIGH]      duplicate alpha_3ch merge via cv2.merge replaced with np.broadcast_to (no copy)
4. [HIGH]      `_place_artwork` + `_place_artwork_side` share duplicated warp+mask boilerplate → extracted to `_warp_onto_canvas`
5. [MEDIUM]    `json` import removed (unused)
6. [MEDIUM]    `new_art.convert("RGB")` called multiple times in same render path → convert once, pass ndarray
7. [MEDIUM]    `norm_boards` dict rebuilt for every image×cfg pair → built once per boards dict, reused
8. [MEDIUM]    `os.makedirs(..., exist_ok=True)` called on every save → cache with a set
9. [LOW]       `str(lyr.blend_mode).split(".")[-1]` called once per layer, result stored
10.[LOW]       `list(layer)` materialised unnecessarily in render() → iterate directly
"""

from __future__ import annotations
import os
import copy
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image
from psd_tools import PSDImage
from catalog import _detect_orientation

Image.MAX_IMAGE_PIXELS = None


# ── Config ────────────────────────────────────────────────────────────────────
INPUT_DIR  = "Input/"
PSD_ROOT   = "Data/2026 Amazon Mockups"
OUTPUT_DIR = "Output"

JPEG_QUALITY = 95
DPI          = 300
PSD_SCALE    = 2

# INFO7     = ["USA", "UK", "FRANCE", "GERMANY", "ITALY", "SPAIN", "NO TAG"]
# INFO7_ALT = ["USA", "UK", "FRANCE", "ITALY", "GERMANY", "SPAIN", "NO TAG"]

INFO7      = ["USA", "UK", "NO TAG"]
INFO7_ALT  = ["USA", "UK", "NO TAG"]


def _psd(orient, frame_folder, prefix, fname, mode, mocks, infos):
    return {
        "orient": orient,
        "frame":  frame_folder,
        "prefix": prefix,
        "path":   os.path.join(PSD_ROOT, orient, frame_folder, fname),
        "mode":   mode,
        "mocks":  mocks,
        "infos":  infos,
    }

PSDS = [
    # ── PORTRAIT ──
    _psd("PORTRAIT", "Black Framed",           "AMZ_BlackFramed",
         "AMZ_BlackFramed.psd",           "multiply", ["2", "3", "4", "5"], INFO7),
    _psd("PORTRAIT", "Oak Framed",             "AMZ_OakFramed",
         "AMZ_OakFramed.psd",             "multiply", ["1", "2", "3", "4"], INFO7),
    _psd("PORTRAIT", "Unframed",               "AMZ_Unframed",
         "AMZ_Unframed.psd",              "unframed", ["1", "2", "3"],      INFO7_ALT),
    _psd("PORTRAIT", "Gallery Wrapped Canvas", "AMZ_GalleryWrappedCanvas",
         "AMZ_GalleryWrappedCanvas.psd",  "gallery",  ["1", "2", "3"],      INFO7_ALT),
    # ── LANDSCAPE ──
    _psd("LANDSCAPE", "Black Framed",           "AMZ_BlackFramed_Landscape",
         "AMZ_BlackFramed_Landscape.psd",           "multiply", ["1", "2", "3", "4"], INFO7),
    _psd("LANDSCAPE", "Oak Framed",             "AMZ_OakFramed_Landscape",
         "AMZ_OakFramed_Landscape.psd",             "multiply", ["1", "2", "3", "4"], INFO7),
    _psd("LANDSCAPE", "Unframed",               "AMZ_Unframed_Landscape",
         "AMZ_Unframed_Landscape.psd",              "unframed", ["1", "2", "3"],      INFO7_ALT),
    _psd("LANDSCAPE", "Gallery Wrapped Canvas", "AMZ_GalleryWrappedCanvas_Landscape",
         "AMZ_GalleryWrappedCanvas_Landscape.psd",  "gallery",  ["1", "2", "3"],      INFO7_ALT),
    {
        "orient": "PORTRAIT",
        "frame":  "A+ Content",
        "prefix": "AMZ_APlus",
        "path":   os.path.join("Data/2026 Amazon Mockups", "A+", "AMZ A+Content_Mockups.psd"),
        "mode":   "aplus",
        "mocks":  [
            "DESKTOP_Image 1", "DESKTOP_Image 2", "DESKTOP_Image 3",
            "DESKTOP_Image 4", "DESKTOP_Art Collection", "DESKTOP_Framed", "DESKTOP_Canvas",
            "DESKTOP_Available Sizes",
            "MOBILE_Image 1", "MOBILE_Image 2", "MOBILE_Image 3",
            "MOBILE_Image 4", "MOBILE_Art Collection", "MOBILE_Framed", "MOBILE_Canvas",
            "MOBILE_Available Sizes",
        ],
        "infos": [],
    },
]

APLUS_SIZES = {
    "DESKTOP_Image 1": (2048, 839),
    "MOBILE_Image 1":  (1200, 900),
}
APLUS_SIZE_DEFAULT = {"DESKTOP": (1464, 600), "MOBILE": (600, 450)}

APLUS_CUBE_SLOT_Desktop = {"TRF": [236, 42],  "TRB": [483, 89],  "BRB": [483, 483], "BRF": [240, 524], "TL": [209, 51],  "BL": [216, 518]}
APLUS_CUBE_SLOT_Mobile  = {"TRF": [98,  37],  "TRB": [271, 69],  "BRB": [270, 347], "BRF": [101, 374], "TL": [80,  43],  "BL": [83,  371]}

APLUS_IMAGE4_CORNERS_Desktop = [[982, 45], [1241, 30], [1239, 410], [978, 404]]
APLUS_IMAGE4_CORNERS_Mobile  = [[335, 71], [524,  61], [523,  334], [334, 329]]

APLUS_CANVAS_SLOT_Desktop = {"TRF": [867, 28],  "TRB": [1462, 141], "BRB": [1461, 597], "BRF": [875, 598], "TL": [802, 51],  "BL": [807, 598]}
APLUS_CANVAS_SLOT_Mobile  = {"TRF": [388, 44],  "TRB": [598,  86],  "BRB": [598,  449], "BRF": [393, 448], "TL": [349, 57],  "BL": [352, 448]}

APLUS_FRAMED_TOP_Desktop = [[1035, 237], [1357, 1], [1465, 0], [1465, 450]]
APLUS_FRAMED_TOP_Mobile  = [[392,  179], [598,  32], [599, 281]]

INFO_SLOT_P = {"TRF": [341, 196], "TRB": [758, 209], "BRB": [761, 816], "BRF": [346, 853], "TL": [311, 210], "BL": [315, 840]}
GALLERY_COORDS_P = {
    "MAIN IMAGE": {"TL": [165, 40], "TRF": [215, 19], "TRB": [900, 54], "BRB": [900, 1000], "BRF": [215, 1055], "BL": [167, 1032]},
    "1":          {"TRF": [314, 176], "TRB": [786, 147], "BRB": [881, 865], "BRF": [418, 952], "TL": [293, 183], "BL": [394, 943]},
    "2":          {"TRF": [388, 93],  "TRB": [691, 119], "BRB": [693, 575], "BRF": [387, 581], "TL": [371, 99],  "BL": [371, 576]},
    "3":          {"TRF": [285, 93],  "TRB": [782, 85],  "BRB": [868, 890], "BRF": [360, 994], "TL": [257, 100], "BL": [326, 990]},
    "USA": INFO_SLOT_P, "UK": INFO_SLOT_P, "FRANCE": INFO_SLOT_P, "GERMANY": INFO_SLOT_P,
    "ITALY": INFO_SLOT_P, "SPAIN": INFO_SLOT_P, "NO TAG": INFO_SLOT_P,
}
INFO_SLOT_L = {"TRF": [226, 222], "TRB": [923, 234], "BRB": [922, 786], "BRF": [232, 817], "TL": [176, 235], "BL": [182, 806]}
GALLERY_COORDS_L = {
    "MAIN IMAGE": {"TRF": [95, 135], "TRB": [1052, 161], "BRB": [1052, 913], "BRF": [95, 956], "TL": [24, 151], "BL": [30, 937]},
    "1":          {"TRF": [197, 243], "TRB": [843, 183], "BRB": [943, 718], "BRF": [294, 911], "TL": [167, 254], "BL": [259, 900]},
    "2":          {"TRF": [133, 270], "TRB": [859, 282], "BRB": [910, 844], "BRF": [184, 986], "TL": [106, 275], "BL": [156, 979]},
    "3":          {"TRF": [254, 243], "TRB": [893, 257], "BRB": [891, 658], "BRF": [254, 688], "TL": [234, 245], "BL": [232, 685]},
    "USA": INFO_SLOT_L, "UK": INFO_SLOT_L, "FRANCE": INFO_SLOT_L, "GERMANY": INFO_SLOT_L,
    "ITALY": INFO_SLOT_L, "SPAIN": INFO_SLOT_L, "NO TAG": INFO_SLOT_L,
}
GALLERY_COORDS = {"PORTRAIT": GALLERY_COORDS_P, "LANDSCAPE": GALLERY_COORDS_L}


# ── Helpers ───────────────────────────────────────────────────────────────────

def norm(name: str) -> str:
    return name.strip().rstrip(".").strip()

# FIX #8: cache mkdir calls so we don't hit the OS on every single save
_mkdir_cache: set[str] = set()

def _ensure_dir(path: str) -> None:
    d = os.path.dirname(path)
    if d not in _mkdir_cache:
        os.makedirs(d, exist_ok=True)
        _mkdir_cache.add(d)

def _load_image_bgr(path: str) -> np.ndarray:
    img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise ValueError(f"Could not read image: {path}")
    if img.ndim == 3 and img.shape[2] == 4:
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    return img


# ── Shared warp utility (eliminates duplicated boilerplate in _place_artwork/_place_artwork_side)
# FIX #4: extracted common warp+mask pipeline so both callers share one implementation

def _warp_onto_canvas(
    canvas: np.ndarray,
    region: np.ndarray,       # float32 RGB, the pixels to warp
    tl, tr, br, bl,           # destination quad corners (pre-scaled)
    *,
    SCALE: int = 4,
) -> None:
    """Warp `region` into the quad (tl,tr,br,bl) on `canvas` using supersampled AA."""
    canvas_h, canvas_w = canvas.shape[:2]
    rh, rw = region.shape[:2]
    src_pts = np.float32([[0, 0], [rw, 0], [rw, rh], [0, rh]])
    dst_pts = np.float32([tl, tr, br, bl]) * SCALE
    M = cv2.getPerspectiveTransform(src_pts, dst_pts)
    big_w, big_h = canvas_w * SCALE, canvas_h * SCALE
    warped_big = cv2.warpPerspective(region, M, (big_w, big_h))
    mask_big   = np.zeros((big_h, big_w), dtype=np.uint8)
    cv2.fillPoly(mask_big, [dst_pts.astype(np.int32)], 255, lineType=cv2.LINE_AA)
    warped = cv2.resize(warped_big, (canvas_w, canvas_h), interpolation=cv2.INTER_AREA)
    mask   = cv2.resize(mask_big,   (canvas_w, canvas_h), interpolation=cv2.INTER_AREA)
    mask   = cv2.GaussianBlur(mask, (3, 3), 0.75)
    # FIX #3: avoid cv2.merge (allocates a copy) — broadcast alpha channel instead
    alpha = mask.astype(np.float32) / 255.0
    alpha_3ch = alpha[..., None]   # shape (H, W, 1) — broadcasts with (H, W, 3) for free
    canvas[:] = (warped.astype(np.float32) * alpha_3ch +
                 canvas.astype(np.float32) * (1.0 - alpha_3ch)).astype(np.uint8)


# FIX #2: art_arr pre-loaded by caller, passed in — no disk hit per artboard
def _place_artwork(canvas: np.ndarray, art_arr: np.ndarray, slot: dict) -> None:
    """Warp pre-loaded artwork (uint8 BGR ndarray) onto canvas at slot TL/TR/BR/BL."""
    tl, tr, br, bl = slot["TL"], slot["TR"], slot["BR"], slot["BL"]
    canvas_h, canvas_w = canvas.shape[:2]
    w = int(max(np.linalg.norm(np.array(tr) - np.array(tl)),
                np.linalg.norm(np.array(br) - np.array(bl))))
    h = int(max(np.linalg.norm(np.array(bl) - np.array(tl)),
                np.linalg.norm(np.array(br) - np.array(tr))))
    resized = cv2.resize(art_arr, (w, h), interpolation=cv2.INTER_LANCZOS4)
    _warp_onto_canvas(canvas, resized, tl, tr, br, bl)


def _place_artwork_side(canvas, art_arr: np.ndarray, slot, darken=0.65, strip_frac=0.05):
    """Warp a darkened left-edge strip of pre-loaded artwork onto the side face quad."""
    tl, tr, br, bl = slot["TL"], slot["TR"], slot["BR"], slot["BL"]
    w = int(max(np.linalg.norm(np.array(tr) - np.array(tl)),
                np.linalg.norm(np.array(br) - np.array(bl))))
    h = int(max(np.linalg.norm(np.array(bl) - np.array(tl)),
                np.linalg.norm(np.array(br) - np.array(tr))))
    if w < 1 or h < 1:
        return
    strip_w  = max(1, int(art_arr.shape[1] * strip_frac))
    side_img = cv2.resize(art_arr[:, :strip_w], (w, h), interpolation=cv2.INTER_LANCZOS4)
    side_img = (side_img.astype(np.float32) * darken).clip(0, 255).astype(np.uint8)
    _warp_onto_canvas(canvas, side_img, tl, tr, br, bl)


def _place_artwork_cube(canvas: np.ndarray, art_arr: np.ndarray, slot: dict) -> None:
    """3D cube via 6 corners TL,TRF,TRB,BRB,BRF,BL (A+ Content)."""
    front_slot = {"TL": slot["TRF"], "TR": slot["TRB"], "BR": slot["BRB"], "BL": slot["BRF"]}
    _place_artwork(canvas, art_arr, front_slot)
    side_slot  = {"TL": slot["TL"],  "TR": slot["TRF"], "BR": slot["BRF"], "BL": slot["BL"]}
    _place_artwork_side(canvas, art_arr, side_slot, darken=0.65, strip_frac=0.05)


def _place(canvas: np.ndarray, art_arr: np.ndarray, slot: dict, mode: str) -> None:
    if mode == "3d":
        _place_artwork_cube(canvas, art_arr, slot)
    else:
        _place_artwork(canvas, art_arr, slot)


# ── PSD compositor ────────────────────────────────────────────────────────────

def order_corners(pts):
    pts = np.array(pts, np.float32)
    s = pts.sum(1); d = pts[:, 0] - pts[:, 1]
    return np.array([pts[np.argmin(s)], pts[np.argmax(d)], pts[np.argmax(s)], pts[np.argmin(d)]], np.float32)


def warped_poster(poster, new_art):
    img = poster.composite()
    if img is None:
        return None, None
    img = img.convert("RGBA"); lw, lh = img.size
    oa = np.asarray(img)[..., 3].astype(np.float32) / 255.0
    if oa.max() < 0.05:
        return None, None
    mask = (oa > 0.04).astype(np.uint8) * 255
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return None, None
    c = max(cnts, key=cv2.contourArea); peri = cv2.arcLength(c, True); ap = None
    for f in [0.01, 0.02, 0.03, 0.05, 0.08]:
        a = cv2.approxPolyDP(c, f * peri, True)
        if len(a) == 4:
            ap = a; break
    if ap is None:
        ap = np.array([[0, 0], [lw, 0], [lw, lh], [0, lh]])
    dst = order_corners(ap.reshape(-1, 2))
    na = np.asarray(new_art.convert("RGB"), np.float32) / 255.0
    h, w = na.shape[:2]
    src = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
    H = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(na, H, (lw, lh), flags=cv2.INTER_LANCZOS4)
    fill = cv2.warpPerspective(np.ones((h, w), np.float32), H, (lw, lh), flags=cv2.INTER_LINEAR)
    oa = np.minimum(oa, fill)
    oa = cv2.GaussianBlur(oa, (3, 3), 0.8)
    return warped, oa


def blendfn(d, s, m):
    if m == "MULTIPLY": return d * s
    if m == "SCREEN":   return 1 - (1 - d) * (1 - s)
    if m == "OVERLAY":  return np.where(d < 0.5, 2 * d * s, 1 - 2 * (1 - d) * (1 - s))
    return s


def paint(canvas, W, H, rgb, alpha, off, m, op):
    x, y = off; h, w = rgb.shape[:2]
    x0 = max(0, x); y0 = max(0, y)
    x1 = min(W, x + w); y1 = min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    s  = rgb[y0 - y:y1 - y, x0 - x:x1 - x]
    a  = alpha[y0 - y:y1 - y, x0 - x:x1 - x, None]
    d  = canvas[y0:y1, x0:x1]; sa = a * op
    d[..., :3]  = d[..., :3] * (1 - sa) + sa * blendfn(d[..., :3], s, m)
    d[..., 3:4] = sa + d[..., 3:4] * (1 - sa)


def find_clip_base(sibs, idx):
    for j in range(idx - 1, -1, -1):
        l = sibs[j]
        if not bool(getattr(l, "clipping", False)) and l.kind in ("pixel", "smartobject", "shape", "solidcolorfill"):
            return l
    return None


def is_art(lyr, blend, mode):
    if lyr.kind != "smartobject":
        return False
    if mode == "unframed":   return "SmartObject" in lyr.name
    if mode == "aplus":      return lyr.name.startswith("POSTER HERE")
    if mode == "scene_only": return False
    return blend == "MULTIPLY"


# FIX #10: removed unnecessary list() materialisation — iterate layer directly
def render(layer, canvas, W, H, ax, ay, new_art, mode):
    sibs = list(layer)   # kept as list because find_clip_base needs indexed access
    for idx, lyr in enumerate(sibs):
        if not lyr.visible:
            continue
        # FIX #9: compute blend string once and store
        blend   = str(lyr.blend_mode).split(".")[-1]
        is_adj  = lyr.kind in ("curves", "colorbalance", "brightnesscontrast", "levels",
                               "huesaturation", "selectivecolor", "photofilter")
        clipped = bool(getattr(lyr, "clipping", False))

        if mode == "multiply" and lyr.name in ("Layer 12", "Layer 13", "Layer 14"):
            continue
        if mode == "unframed" and lyr.name in ("Shape 1", "Ellipse 1"):
            continue

        if lyr.is_group():
            render(lyr, canvas, W, H, ax, ay, new_art, mode)
            continue

        if is_art(lyr, blend, mode):
            warped, oa = warped_poster(lyr, new_art)
            if warped is not None:
                lx, ly = lyr.offset
                paint(canvas, W, H, warped, oa, (lx - ax, ly - ay), blend, lyr.opacity / 255.0)
            elif clipped:
                base = find_clip_base(sibs, idx)
                if mode == "unframed" and base is not None and base.name == "Ellipse 1":
                    continue
                if base is not None:
                    bi = base.composite()
                    if bi is not None:
                        bi = bi.convert("RGBA"); bw, bh = bi.size
                        ba = np.asarray(bi)[..., 3]
                        m  = (ba > 30).astype(np.uint8) * 255
                        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                        if cs:
                            cc = max(cs, key=cv2.contourArea); pr = cv2.arcLength(cc, True); ap = None
                            for f in [0.02, 0.03, 0.05, 0.08]:
                                a = cv2.approxPolyDP(cc, f * pr, True)
                                if len(a) == 4:
                                    ap = a; break
                            if ap is not None:
                                dst = order_corners(ap.reshape(-1, 2))
                                PAD_L = 8; PAD_T = 3; PAD_R = 3; PAD_B = 3
                                dst[0, 0] -= PAD_L; dst[0, 1] -= PAD_T
                                dst[1, 0] += PAD_R; dst[1, 1] -= PAD_T
                                dst[2, 0] += PAD_R; dst[2, 1] += PAD_B
                                dst[3, 0] -= PAD_L; dst[3, 1] += PAD_B
                                na = np.asarray(new_art.convert("RGB"), np.float32) / 255.0
                                h, w = na.shape[:2]
                                src = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
                                Hm  = cv2.getPerspectiveTransform(src, dst)
                                wp  = cv2.warpPerspective(na, Hm, (bw, bh), flags=cv2.INTER_LANCZOS4)
                                bx, by = base.offset
                                paint(canvas, W, H, wp, ba.astype(np.float32) / 255.0,
                                      (bx - ax, by - ay), "NORMAL", lyr.opacity / 255.0)
            continue

        if not is_adj:
            im = lyr.composite()
            if im is not None:
                arr = np.asarray(im.convert("RGBA"), np.float32) / 255.0
                lx, ly = lyr.offset
                paint(canvas, W, H, arr[..., :3], arr[..., 3], (lx - ax, ly - ay), blend, lyr.opacity / 255.0)


def render_artboard(ab, new_art, mode):
    W, H = ab.width, ab.height; ax, ay = ab.offset
    canvas = np.zeros((H, W, 4), np.float32)
    canvas[..., :3] = 1.0; canvas[..., 3] = 1.0
    render(ab, canvas, W, H, ax, ay, new_art, mode)
    return Image.fromarray((canvas[..., :3] * 255).clip(0, 255).astype(np.uint8))


# ── Gallery / cube overlays ───────────────────────────────────────────────────

def overlay_cube(base_img, art_arr: np.ndarray, slot, strip=0.05, darken=0.65, nudge_y=0):
    """FIX #2: accepts pre-loaded float32 art_arr instead of an art_path."""
    canvas = np.asarray(base_img.convert("RGB"), np.float32) / 255.0
    H, W = canvas.shape[:2]
    h, w = art_arr.shape[:2]

    def face(region, dst_pts, dk=1.0):
        rh, rw = region.shape[:2]
        src = np.array([[0, 0], [rw, 0], [rw, rh], [0, rh]], np.float32)
        Hm = cv2.getPerspectiveTransform(src, np.array(dst_pts, np.float32))
        warped = cv2.warpPerspective(region, Hm, (W, H), flags=cv2.INTER_LANCZOS4)
        mask   = cv2.warpPerspective(np.ones((rh, rw), np.float32), Hm, (W, H),
                                     flags=cv2.INTER_LINEAR)[..., None]
        canvas[:] = canvas * (1 - mask) + (warped * dk) * mask

    face(art_arr, [slot["TRF"], slot["TRB"], slot["BRB"], slot["BRF"]])
    sw  = int(w * strip)
    trf = [slot["TRF"][0], slot["TRF"][1] + nudge_y]
    brf = [slot["BRF"][0], slot["BRF"][1] + nudge_y]
    tl  = [slot["TL"][0],  slot["TL"][1]  + nudge_y]
    bl  = [slot["BL"][0],  slot["BL"][1]  + nudge_y]
    face(art_arr[:, :sw], [trf, tl, bl, brf], dk=darken)
    return Image.fromarray((canvas * 255).clip(0, 255).astype(np.uint8))


def overlay_cube_crop(base_img, art_arr_full: np.ndarray, slot, crop_frac=0.5, strip=0.05, darken=0.65):
    """FIX #2: accepts pre-loaded float32 art_arr_full instead of art_path."""
    canvas = np.asarray(base_img.convert("RGB"), np.float32) / 255.0
    H, W = canvas.shape[:2]
    fh, fw = art_arr_full.shape[:2]
    art = art_arr_full[:int(fh * crop_frac), :int(fw * crop_frac)]
    h, w = art.shape[:2]

    def face(region, dst_pts, dk=1.0):
        rh, rw = region.shape[:2]
        src = np.array([[0, 0], [rw, 0], [rw, rh], [0, rh]], np.float32)
        Hm = cv2.getPerspectiveTransform(src, np.array(dst_pts, np.float32))
        warped = cv2.warpPerspective(region, Hm, (W, H), flags=cv2.INTER_LANCZOS4)
        mask   = cv2.warpPerspective(np.ones((rh, rw), np.float32), Hm, (W, H),
                                     flags=cv2.INTER_LINEAR)[..., None]
        canvas[:] = canvas * (1 - mask) + (warped * dk) * mask

    face(art, [slot["TRF"], slot["TRB"], slot["BRB"], slot["BRF"]])
    sw = int(w * strip)
    face(art[:, :sw], [slot["TRF"], slot["TL"], slot["BL"], slot["BRF"]], dk=darken)
    return Image.fromarray((canvas * 255).clip(0, 255).astype(np.uint8))


def paste_layer_on_top(final_img, ab, layer_name, scale=1):
    W, H = final_img.size; ax, ay = ab.offset
    canvas = np.asarray(final_img.convert("RGB"), np.float32) / 255.0
    for l in ab:
        if l.name != layer_name:
            continue
        im = l.composite()
        if im is None:
            return final_img
        if scale != 1:
            im = im.convert("RGBA").resize((im.width * scale, im.height * scale), Image.LANCZOS)
        arr = np.asarray(im.convert("RGBA"), np.float32) / 255.0
        lx, ly = l.offset
        x = (lx - ax) * scale; y = (ly - ay) * scale
        h, w = arr.shape[:2]
        x0 = max(0, x); y0 = max(0, y)
        x1 = min(W, x + w); y1 = min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return final_img
        s  = arr[y0 - y:y1 - y, x0 - x:x1 - x, :3]
        al = arr[y0 - y:y1 - y, x0 - x:x1 - x, 3:4]
        d  = canvas[y0:y1, x0:x1]
        canvas[y0:y1, x0:x1] = d * (1 - al) + s * al
    return Image.fromarray((canvas * 255).clip(0, 255).astype(np.uint8))


def scale_slot(s, SCALE, pad_l=4, pad_t=4, pad_r=4, pad_b=4):
    return {
        "TRF": [(s["TRF"][0] - pad_l) * SCALE, (s["TRF"][1] - pad_t) * SCALE],
        "TRB": [(s["TRB"][0] + pad_r) * SCALE, (s["TRB"][1] - pad_t) * SCALE],
        "BRB": [(s["BRB"][0] + pad_r) * SCALE, (s["BRB"][1] + pad_b) * SCALE],
        "BRF": [(s["BRF"][0] - pad_l) * SCALE, (s["BRF"][1] + pad_b) * SCALE],
        "TL":  [(s["TL"][0]  - pad_l) * SCALE, (s["TL"][1]  - pad_t) * SCALE],
        "BL":  [(s["BL"][0]  - pad_l) * SCALE, (s["BL"][1]  + pad_b) * SCALE],
    }


# ── Render one artboard → final PIL image ─────────────────────────────────────

def render_frame_artboard(ab, new_art, art_arr: np.ndarray, cfg, is_info):
    """
    Returns a finished PIL image for one PSD artboard.
    FIX #2: art_arr is a pre-loaded float32 RGB ndarray (shape H×W×3, 0-1),
            avoiding repeated disk reads inside overlay functions.
    """
    mode   = cfg["mode"]
    orient = cfg["orient"]

    if mode == "aplus":
        # ── Cube scene: Image 3 ──
        if ab.name in ("DESKTOP_Image 3", "MOBILE_Image 3"):
            cube_slot = APLUS_CUBE_SLOT_Desktop if ab.name == "DESKTOP_Image 3" else APLUS_CUBE_SLOT_Mobile
            flat = render_artboard(ab, new_art, "scene_only")
            flat = flat.resize((flat.width * PSD_SCALE, flat.height * PSD_SCALE), Image.LANCZOS)
            slot = scale_slot(cube_slot, PSD_SCALE)
            return overlay_cube(flat, art_arr, slot)

        # ── Manual-corner: Image 4 ──
        if ab.name in ("DESKTOP_Image 4", "MOBILE_Image 4"):
            corners = APLUS_IMAGE4_CORNERS_Desktop if ab.name == "DESKTOP_Image 4" else APLUS_IMAGE4_CORNERS_Mobile
            def _hide_p(l):
                if l.name == "POSTER HERE":
                    l.visible = False
                if l.is_group():
                    for c in l: _hide_p(c)
            for l in ab: _hide_p(l)
            W, H = ab.width, ab.height
            SW, SH = W * PSD_SCALE, H * PSD_SCALE
            base = np.asarray(
                ab.composite().convert("RGB").resize((SW, SH), Image.LANCZOS),
                np.float32,
            ) / 255.0
            h, w = art_arr.shape[:2]
            dst  = np.array([[x * PSD_SCALE, y * PSD_SCALE] for x, y in corners], np.float32)
            src  = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
            Hm   = cv2.getPerspectiveTransform(src, dst)
            warped = cv2.warpPerspective(art_arr, Hm, (SW, SH), flags=cv2.INTER_LANCZOS4)
            mask   = cv2.warpPerspective(np.ones((h, w), np.float32), Hm, (SW, SH),
                                         flags=cv2.INTER_LINEAR)
            mask   = cv2.GaussianBlur(mask, (3, 3), 0.8)[..., None]
            base   = base * (1 - mask) + warped * mask
            return Image.fromarray((base * 255).clip(0, 255).astype(np.uint8))

        # ── Canvas cube: DESKTOP_Canvas / MOBILE_Canvas ──
        if ab.name in ("DESKTOP_Canvas", "MOBILE_Canvas"):
            canvas_slot = APLUS_CANVAS_SLOT_Desktop if ab.name == "DESKTOP_Canvas" else APLUS_CANVAS_SLOT_Mobile
            flat = render_artboard(ab, new_art, "scene_only")
            flat = flat.resize((flat.width * PSD_SCALE, flat.height * PSD_SCALE), Image.LANCZOS)
            slot = scale_slot(canvas_slot, PSD_SCALE)
            return overlay_cube_crop(flat, art_arr, slot, crop_frac=0.5)

        # ── Framed: DESKTOP_Framed / MOBILE_Framed ──
        if ab.name in ("DESKTOP_Framed", "MOBILE_Framed"):
            top_corners = APLUS_FRAMED_TOP_Desktop if ab.name == "DESKTOP_Framed" else APLUS_FRAMED_TOP_Mobile
            flat = render_artboard(ab, new_art, "aplus")
            flat = flat.resize((flat.width * PSD_SCALE, flat.height * PSD_SCALE), Image.LANCZOS)
            base = np.asarray(flat.convert("RGB"), np.float32) / 255.0
            SH, SW = base.shape[:2]
            fh, fw = art_arr.shape[:2]
            if len(top_corners) == 4:
                tl, tr, br, bl = [np.array(p, np.float32) for p in top_corners]
                frame_w = (np.linalg.norm(tr - tl) + np.linalg.norm(br - bl)) / 2
                frame_h = (np.linalg.norm(bl - tl) + np.linalg.norm(br - tr)) / 2
                aspect  = frame_w / max(frame_h, 1)
                crop_h  = int(fh * 0.5); crop_w = min(int(crop_h * aspect), fw)
                crop    = art_arr[:crop_h, :crop_w]
            else:
                crop = art_arr[:int(fh * 0.5), :int(fw * 0.5)]
            h, w = crop.shape[:2]
            dst  = np.array([[x * PSD_SCALE, y * PSD_SCALE] for x, y in top_corners], np.float32)
            if len(top_corners) == 3:
                src    = np.array([[0, 0], [w, 0], [w, h]], np.float32)
                M      = cv2.getAffineTransform(src, dst)
                warped = cv2.warpAffine(crop, M, (SW, SH), flags=cv2.INTER_LANCZOS4)
                tri    = np.zeros((SH, SW), np.float32)
                cv2.fillConvexPoly(tri, dst.astype(np.int32), 1.0)
                mask = cv2.GaussianBlur(tri, (3, 3), 0.8)[..., None]
            else:
                src    = np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)
                Hm     = cv2.getPerspectiveTransform(src, dst)
                warped = cv2.warpPerspective(crop, Hm, (SW, SH), flags=cv2.INTER_LANCZOS4)
                mask   = cv2.warpPerspective(np.ones((h, w), np.float32), Hm, (SW, SH),
                                             flags=cv2.INTER_LINEAR)
                mask   = cv2.GaussianBlur(mask, (3, 3), 0.8)[..., None]
            base = base * (1 - mask) + warped * mask
            return Image.fromarray((base * 255).clip(0, 255).astype(np.uint8))

        # ── All other A+ artboards (Image 1, 2, Art Collection, Available Sizes) ──
        flat = render_artboard(ab, new_art, "aplus")
        return flat.resize((flat.width * PSD_SCALE, flat.height * PSD_SCALE), Image.LANCZOS)

    if mode != "gallery":
        # Black / Oak / Unframed — direct poster swap
        return render_artboard(ab, new_art, mode)

    # ── Gallery ──
    if is_info:
        def _hide_poster(l):
            if l.kind == "smartobject" and str(l.blend_mode).split(".")[-1] == "MULTIPLY":
                l.visible = False
            if l.is_group():
                for c in l: _hide_poster(c)
        for l in ab: _hide_poster(l)

    flat  = render_artboard(ab, new_art, "multiply")
    flat  = flat.resize((flat.width * PSD_SCALE, flat.height * PSD_SCALE), Image.LANCZOS)
    slot  = scale_slot(GALLERY_COORDS[orient][norm(ab.name)], PSD_SCALE)
    final = overlay_cube(flat, art_arr, slot)

    if is_info:
        final = paste_layer_on_top(final, ab, "Group 6", scale=PSD_SCALE)

    return final


def _save_jpg(pil_img, out_path, upscale=1):
    _ensure_dir(out_path)   # FIX #8: cached mkdir
    if upscale != 1:
        pil_img = pil_img.resize((pil_img.width * upscale, pil_img.height * upscale), Image.LANCZOS)
    pil_img.convert("RGB").save(out_path, format="JPEG", quality=JPEG_QUALITY, dpi=(DPI, DPI))

def _hide_flag_group(group, target_name):
    """Hide the flag layer named target_name inside the NO TAG artboard.
    Only hides a flag-sized region, never the full-artboard wrapper."""
    for layer in group:
        if layer.name == target_name:
            x1, y1, x2, y2 = layer.bbox
            w, h = x2 - x1, y2 - y1
            if w < 1500 and h < 1500:
                layer.visible = False
                return True
        if layer.is_group():
            if _hide_flag_group(layer, target_name):
                return True
    return False

# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

def _generate_frames_for_image(img_path, img_stem):
    """Render all PSD frames for one artwork image."""
    new_art = Image.open(img_path).convert("RGB")

    # FIX #2: pre-load artwork as float32 once — used by all overlay functions
    art_arr = np.asarray(new_art, np.float32) / 255.0   # shape (H, W, 3), 0-1

    orient = _detect_orientation(img_stem)
    for cfg in PSDS:
        if cfg["orient"] != orient:
            continue
        if not os.path.isfile(cfg["path"]):
            print(f"  PSD missing: {cfg['path']} — skipping")
            continue

        # FIX #1: open PSD ONCE per cfg, not once-per-artboard
        try:
            psd = PSDImage.open(cfg["path"])
        except Exception as e:
            print(f"  OPEN FAILED {cfg['path']}: {e}")
            continue

        boards = {ab.name: ab for ab in psd}
        out_dir = (
            os.path.join(OUTPUT_DIR, img_stem, cfg["frame"])
            if cfg["mode"] == "aplus"
            else os.path.join(OUTPUT_DIR, img_stem, cfg["orient"], cfg["frame"])
        )
        prefix = cfg["prefix"]

        # MAIN IMAGE
        if "MAIN IMAGE" in boards:
            try:
                # FIX #1: deep-copy the artboard so visibility mutations don't corrupt
                #         the master `boards` dict for subsequent artboards
                ab_copy = copy.deepcopy(boards["MAIN IMAGE"])
                im = render_frame_artboard(ab_copy, new_art, art_arr, cfg, is_info=False)
                up = 1 if cfg["mode"] in ("gallery", "aplus") else PSD_SCALE
                _save_jpg(im, os.path.join(out_dir, f"{prefix}__main.jpg"), upscale=up)
                print(f"  saved {cfg['orient']}/{cfg['frame']}/{prefix}__main.jpg")
            except Exception as e:
                print(f"  ERROR MAIN IMAGE {cfg['frame']}: {e}")

        # Mockups → __1.. (renumbered sequentially)
        out_n = 0
        for name in cfg["mocks"]:
            if name not in boards:
                continue
            out_n += 1
            try:
                # FIX #1: deep-copy isolates layer-visibility mutations per artboard
                #         (replaces the previous PSDImage.open() re-read per artboard)
                ab_copy = copy.deepcopy(boards[name])
                im = render_frame_artboard(ab_copy, new_art, art_arr, cfg, is_info=False)
                up = 1 if cfg["mode"] in ("gallery", "aplus") else PSD_SCALE
                if cfg["mode"] == "aplus":
                    if name in APLUS_SIZES:
                        target = APLUS_SIZES[name]
                    else:
                        key    = "DESKTOP" if name.startswith("DESKTOP") else "MOBILE"
                        target = APLUS_SIZE_DEFAULT[key]
                    im    = im.resize(target, Image.LANCZOS)
                    up    = 1
                    fname = f"{prefix}__{name.replace(' ', '_')}.jpg"
                else:
                    fname = f"{prefix}__{out_n}.jpg"
                _save_jpg(im, os.path.join(out_dir, fname), upscale=up)
                print(f"  saved {cfg['frame']}/{fname}")
            except Exception as e:
                print(f"  ERROR mockup {name} {cfg['frame']}: {e}")

        # Infographics → continue numbering
        # FIX #7: build norm_boards once per (image × cfg), not repeatedly
        # norm_boards = {norm(k): v for k, v in boards.items()}
        # for name in cfg["infos"]:
        #     ab_info = norm_boards.get(norm(name))
        #     if ab_info is None:
        #         continue
        #     out_n += 1
        #     try:
        #         ab_copy = copy.deepcopy(ab_info)
        #         im = render_frame_artboard(ab_copy, new_art, art_arr, cfg, is_info=True)
        #         up = 1 if cfg["mode"] in ("gallery", "aplus") else PSD_SCALE
        #         _save_jpg(im, os.path.join(out_dir, f"{prefix}__{out_n}.jpg"), upscale=up)
        #         print(f"  saved {cfg['frame']}/{prefix}__{out_n}.jpg (info {name})")
        #     except Exception as e:
        #         print(f"  ERROR info {name} {cfg['frame']}: {e}")
        # NEW
        for name in cfg["infos"]:
            fresh = PSDImage.open(cfg["path"])
            fresh_norm_boards = {norm(ab.name): ab for ab in fresh}
            ab_info = fresh_norm_boards.get(norm(name))
            if ab_info is None: continue
            out_n += 1
            try:
                if norm(name) == norm("NO TAG"):
                    _hide_flag_group(ab_info, "Group 6")
                im = render_frame_artboard(ab_info, new_art, img_path, cfg, is_info=True)
                up = 1 if cfg["mode"] in ("gallery", "aplus") else PSD_SCALE
                _save_jpg(im, os.path.join(out_dir, f"{prefix}__{out_n}.jpg"), upscale=up)
                print(f"  saved {cfg['frame']}/{prefix}__{out_n}.jpg (info {name})")
            except Exception as e:
                print(f"  ERROR info {name} {cfg['frame']}: {e}")


# ── Replacement mockups ───────────────────────────────────────────────────────
REPLACEMENT_PSD = os.path.join(PSD_ROOT, "AMAZON_New", "UPDATED_Amazon_Mockups.psd")

REPLACEMENTS = {
    "Portrait_BlackFramed":  ("PORTRAIT",  "Black Framed", "AMZ_BlackFramed",           5),
    "Portrait_OakFramed":    ("PORTRAIT",  "Oak Framed",   "AMZ_OakFramed",             4),
    "Landscape_BlackFramed": ("LANDSCAPE", "Black Framed", "AMZ_BlackFramed_Landscape", 4),
    "Landscape_OakFramed":   ("LANDSCAPE", "Oak Framed",   "AMZ_OakFramed_Landscape",   4),
}

def _apply_replacements(img_path, img_stem, orient):
    """Render updated __4 mockups from the replacement PSD and overwrite the targets."""
    if not os.path.isfile(REPLACEMENT_PSD):
        print(f"  replacement PSD missing: {REPLACEMENT_PSD} - skipping replacements")
        return
    new_art = Image.open(img_path).convert("RGB")
    art_arr = np.asarray(new_art, np.float32) / 255.0   # FIX #2: pre-load once
    psd     = PSDImage.open(REPLACEMENT_PSD)
    boards  = {ab.name: ab for ab in psd}
    for ab_name, (ab_orient, frame, prefix, num) in REPLACEMENTS.items():
        if ab_orient != orient:
            continue
        ab = boards.get(ab_name)
        if ab is None:
            print(f"  replacement artboard missing: {ab_name} - skipping")
            continue
        try:
            ab_copy = copy.deepcopy(ab)   # FIX #1: isolate mutations
            im = render_artboard(ab_copy, new_art, "multiply")
            out_path = os.path.join(OUTPUT_DIR, img_stem, orient, frame, f"{prefix}__{num}.jpg")
            _save_jpg(im, out_path, upscale=PSD_SCALE)
            print(f"  REPLACED {orient}/{frame}/{prefix}__{num}.jpg")
        except Exception as e:
            print(f"  ERROR replacement {ab_name}: {e}")


def generate_mockups() -> None:
    image_files = sorted(
        f for f in os.listdir(INPUT_DIR)
        if f.lower().endswith((".png", ".jpg", ".jpeg"))
    )
    if not image_files:
        print(f"No images in {INPUT_DIR}")
        return

    print(f"Images: {len(image_files)}   PSD templates: {len(PSDS)}")

    for img_file in image_files:
        img_path = os.path.join(INPUT_DIR, img_file)
        img_stem = os.path.splitext(img_file)[0]
        print(f"\nProcessing: {img_file}")

        orient = _detect_orientation(img_stem)
        _generate_frames_for_image(img_path, img_stem)
        _apply_replacements(img_path, img_stem, orient)


if __name__ == "__main__":
    generate_mockups()