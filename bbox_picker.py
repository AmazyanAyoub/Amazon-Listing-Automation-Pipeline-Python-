"""
Coordinate Picker — universal mockup slot annotator.

Usage:
    python bbox_picker.py
    python bbox_picker.py --backgrounds-dir "PORTRAIT/Black Framed"
    python bbox_picker.py --backgrounds-dir "LANDSCAPE/Gallery Wrapped Canvas" --all-cube

Arguments:
    --backgrounds-dir   Subfolder under Data/Backgrounds/ to annotate (default: root)
    --all-cube          Treat every image in the folder as 6-corner 3D mode
    --cube-files        Specific filenames to treat as 6-corner (others stay 4-corner)

Controls:
    Left-click        place corner point
    Right-click       undo last point
    Scroll wheel      zoom in / out  (centered on cursor)
    Middle-drag       pan the view
    S                 skip current image
    Q / Esc           save & quit
"""

import argparse
import json
import os
import re
import sys

import cv2
import numpy as np

# ── Constants ─────────────────────────────────────────────────────────────────
SLOT_COLOURS = [
    (0,   255,   0),
    (0,   128, 255),
    (255,   0, 128),
    (0,   255, 255),
    (255, 128,   0),
    (128,   0, 255),
    (255, 255,   0),
    (0,   200, 200),
    (200,  80, 255),
]
CORNER_NAMES_4 = ["TL", "TR", "BR", "BL"]
CORNER_NAMES_6 = ["TL", "TRF", "TRB", "BRB", "BRF", "BL"]

FONT      = cv2.FONT_HERSHEY_SIMPLEX
MAX_W     = 1400
MAX_H     = 900
ZOOM_STEP = 1.15
ZOOM_MIN  = 0.05
ZOOM_MAX  = 30.0

BACKGROUNDS_DIR = "Backgrounds"
OUTPUT_JSON     = "coords.json"
NUM_SLOTS       = 1


# ── Argument parsing ──────────────────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser(description="Mockup coordinate picker")
    p.add_argument("--backgrounds-dir", default="",
                   help="Subfolder under Data/Backgrounds/ to annotate (default: root)")
    p.add_argument("--all-cube", action="store_true",
                   help="Treat every image in the folder as 6-corner 3D mode")
    p.add_argument("--cube-files", nargs="*", default=[],
                   help="Specific filenames to treat as 6-corner (others stay 4-corner)")
    return p.parse_args()


def compact_json(data):
    """Dump JSON with top-level indentation but coordinate arrays on one line."""
    text = json.dumps(data, indent=2)
    text = re.sub(r'\[\s*(-?\d+),\s*(-?\d+)\s*\]', r'[\1, \2]', text)
    return text


# ── View: zoom + pan ──────────────────────────────────────────────────────────

class View:
    def __init__(self, img):
        h, w = img.shape[:2]
        self._img   = img
        self.img_w  = w
        self.img_h  = h
        self.scale  = min(MAX_W / w, MAX_H / h, 1.0)
        self.ox     = 0.0
        self.oy     = 0.0

    def zoom_at(self, sx, sy, factor):
        new_scale = max(ZOOM_MIN, min(ZOOM_MAX, self.scale * factor))
        ratio = new_scale / self.scale
        self.ox    = sx - (sx - self.ox) * ratio
        self.oy    = sy - (sy - self.oy) * ratio
        self.scale = new_scale

    def pan(self, dx, dy):
        self.ox += dx
        self.oy += dy

    def s2i(self, sx, sy):
        return (int(round((sx - self.ox) / self.scale)),
                int(round((sy - self.oy) / self.scale)))

    def i2s(self, ix, iy):
        return (int(ix * self.scale + self.ox),
                int(iy * self.scale + self.oy))

    def render(self):
        nw = max(1, int(self.img_w * self.scale))
        nh = max(1, int(self.img_h * self.scale))
        scaled = cv2.resize(self._img, (nw, nh), interpolation=cv2.INTER_LINEAR)
        canvas = np.zeros((MAX_H, MAX_W, 3), dtype=np.uint8)
        sx0, sy0 = int(self.ox), int(self.oy)
        src_x = max(0, -sx0);  src_y = max(0, -sy0)
        dst_x = max(0,  sx0);  dst_y = max(0,  sy0)
        cw = min(nw - src_x, MAX_W - dst_x)
        ch = min(nh - src_y, MAX_H - dst_y)
        if cw > 0 and ch > 0:
            canvas[dst_y:dst_y+ch, dst_x:dst_x+cw] = scaled[src_y:src_y+ch, src_x:src_x+cw]
        return canvas


# ── Drawing ───────────────────────────────────────────────────────────────────

def draw_state(canvas, view, img_clicks, cpslot):
    names = CORNER_NAMES_4 if cpslot == 4 else CORNER_NAMES_6
    for i, (ix, iy) in enumerate(img_clicks):
        slot_idx   = i // cpslot
        corner_idx = i % cpslot
        col        = SLOT_COLOURS[slot_idx % len(SLOT_COLOURS)]
        sx, sy     = view.i2s(ix, iy)
        cv2.circle(canvas, (sx, sy), 6, col, -1)
        label = f"S{slot_idx+1} {names[corner_idx]}"
        cv2.putText(canvas, label, (sx + 8, sy - 6), FONT, 0.4, col, 1, cv2.LINE_AA)
        if corner_idx == cpslot - 1:
            base    = slot_idx * cpslot
            pts_scr = np.array([view.i2s(x, y) for x, y in img_clicks[base:base+cpslot]],
                               dtype=np.int32)
            cv2.polylines(canvas, [pts_scr], True, col, 2, cv2.LINE_AA)


def draw_hud(canvas, view, label, img_clicks, num_slots, cpslot):
    done  = len(img_clicks)
    total = num_slots * cpslot
    names = CORNER_NAMES_4 if cpslot == 4 else CORNER_NAMES_6
    slot  = done // cpslot + 1
    cidx  = done % cpslot

    if done >= total:
        status = "DONE — press any key for next image"
    else:
        status = f"Slot {slot}/{num_slots}  click: {names[cidx]}"

    lines = [
        f"Image: {label}   ({done}/{total} clicks)   Zoom: {view.scale:.2f}x",
        status,
        "[L-click] place   [R-click] undo   [Scroll] zoom   [Mid-drag] pan   [S] skip   [Q/Esc] quit",
    ]
    y = 22
    for line in lines:
        cv2.rectangle(canvas, (4, y-16), (4 + len(line)*8, y+5), (0, 0, 0), -1)
        cv2.putText(canvas, line, (5, y), FONT, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        y += 24


# ── Per-image session ─────────────────────────────────────────────────────────

def collect_clicks(win, img_path, label, num_slots, cpslot):
    view        = View(cv2.imdecode(np.fromfile(img_path, dtype=np.uint8), cv2.IMREAD_COLOR))
    img_clicks  = []
    done        = [False]
    quit_flag   = [False]
    skip_flag   = [False]
    mid_drag    = [False]
    last_mid    = [0, 0]
    mouse_pos   = [MAX_W // 2, MAX_H // 2]   # track cursor for keyboard zoom

    def redraw():
        canvas = view.render()
        draw_state(canvas, view, img_clicks, cpslot)
        draw_hud(canvas, view, label, img_clicks, num_slots, cpslot)
        cv2.imshow(win, canvas)

    def mouse_cb(event, x, y, flags, _):
        mouse_pos[0] = x
        mouse_pos[1] = y

        if event == cv2.EVENT_LBUTTONDOWN:
            if len(img_clicks) < num_slots * cpslot:
                img_clicks.append(view.s2i(x, y))
            if len(img_clicks) == num_slots * cpslot:
                done[0] = True
            redraw()

        elif event == cv2.EVENT_RBUTTONDOWN:
            if img_clicks:
                img_clicks.pop()
                done[0] = False
            redraw()

        elif event == cv2.EVENT_MBUTTONDOWN:
            mid_drag[0]  = True
            last_mid[0]  = x
            last_mid[1]  = y

        elif event == cv2.EVENT_MBUTTONUP:
            mid_drag[0] = False

        elif event == cv2.EVENT_MOUSEMOVE:
            if mid_drag[0]:
                view.pan(x - last_mid[0], y - last_mid[1])
                last_mid[0] = x
                last_mid[1] = y
                redraw()

    cv2.setMouseCallback(win, mouse_cb)
    redraw()

    while True:
        key = cv2.waitKey(30) & 0xFF
        if key in (ord('q'), 27):
            quit_flag[0] = True
            break
        if key == ord('s'):
            skip_flag[0] = True
            break
        # Zoom in: + or =
        if key in (ord('+'), ord('=')):
            view.zoom_at(mouse_pos[0], mouse_pos[1], ZOOM_STEP)
            redraw()
        # Zoom out: - or _
        elif key in (ord('-'), ord('_')):
            view.zoom_at(mouse_pos[0], mouse_pos[1], 1.0 / ZOOM_STEP)
            redraw()
        # Reset zoom: r
        elif key == ord('r'):
            view.scale = min(MAX_W / view.img_w, MAX_H / view.img_h, 1.0)
            view.ox    = 0.0
            view.oy    = 0.0
            redraw()

        if done[0] and key != 255:
            break

    return img_clicks, quit_flag[0], skip_flag[0]


# ── Build slot dicts from clicks ──────────────────────────────────────────────

def clicks_to_slots(img_clicks, num_slots, cpslot):
    names  = CORNER_NAMES_4 if cpslot == 4 else CORNER_NAMES_6
    slots  = []
    for s in range(num_slots):
        base = s * cpslot
        if base + cpslot - 1 >= len(img_clicks):
            break
        group = img_clicks[base: base + cpslot]
        if cpslot == 4:
            slots.append({name: list(pt) for name, pt in zip(names, group)})
        else:
            slots.append({name: list(pt) for name, pt in zip(names, group)})
    return slots


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    args       = parse_args()
    cube_set   = set(args.cube_files)
    sub_dir    = args.backgrounds_dir.strip("/\\")

    # Actual folder to read images from
    scan_dir = os.path.join(BACKGROUNDS_DIR, sub_dir) if sub_dir else BACKGROUNDS_DIR

    files = sorted(
        f for f in os.listdir(scan_dir)
        if f.lower().endswith((".png", ".jpg", ".jpeg"))
    )
    if not files:
        print(f"No images found in {scan_dir}")
        sys.exit(1)

    print(f"Folder        : {scan_dir}")
    print(f"Images found  : {len(files)}")
    print(f"Mode          : {'all 6-corner (3D)' if args.all_cube else '4-corner (flat)'}")
    for f in files:
        tag = "3D" if (args.all_cube or f in cube_set) else "2D"
        print(f"  [{tag}] {f}")

    WIN = "Coordinate Picker"
    cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WIN, MAX_W, MAX_H)

    coords = {}
    if os.path.exists(OUTPUT_JSON):
        with open(OUTPUT_JSON) as f:
            coords = json.load(f)
        print(f"\nLoaded existing {OUTPUT_JSON} ({len(coords)} entries)")

    aborted = False

    for filename in files:
        # Key = "subfolder/filename"  or just "filename" when at root
        key = f"{sub_dir}/{filename}" if sub_dir else filename

        if key in coords:
            print(f"\nSkipping (already done): {key}")
            continue

        cpslot   = 6 if (args.all_cube or filename in cube_set) else 4
        img_path = os.path.join(scan_dir, filename)
        print(f"\nAnnotating: {key}  ({cpslot}-corner mode)")

        img_clicks, quit_flag, skip_flag = collect_clicks(
            WIN, img_path, key, NUM_SLOTS, cpslot
        )

        if quit_flag:
            aborted = True
            break

        if skip_flag:
            print(f"  Skipped: {key}")
            continue

        slots = clicks_to_slots(img_clicks, NUM_SLOTS, cpslot)
        coords[key] = {
            "mode":  "3d" if cpslot == 6 else "simple",
            "slots": slots,
        }
        print(f"  Saved {len(slots)} slot(s)")

    cv2.destroyAllWindows()

    out_dir = os.path.dirname(OUTPUT_JSON)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(OUTPUT_JSON, "w") as f:
        f.write(compact_json(coords))

    status = "partial save" if aborted else "complete"
    print(f"\n[{status}] → {OUTPUT_JSON}")


if __name__ == "__main__":
    main()