"""Crop each grid photo in img/ into one JPEG per album cover.

The covers lie on a patterned rug in slightly crooked rows, so a uniform grid
doesn't fit. Instead, LAYOUT below gives approximate boundaries for every row
of every photo (read by eye, in full-resolution pixels), and OVERRIDES gives
exact boxes for covers that sit off their row. Each crop is inset slightly so
slivers of neighbouring covers or rug don't show.

Output: img/covers/<photo>_r<row>c<col>.jpg, matching the Photo / Grid Row /
Grid Col columns of the catalog. Also writes contact sheets to
img/covers/_contact/ for a quick visual check (not needed by the web app).

    python scripts/crop_covers.py            # all photos in LAYOUT
    python scripts/crop_covers.py IMG_5190   # just one
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "img"
OUT = IMG / "covers"
SNAP = 35        # search radius (px) for left/right edges
SNAP_Y = 55      # search radius (px) for top/bottom edges (rows are less even)
EDGE_T = 14      # gradient strength that counts as an edge pixel
INSET = 0.015    # trim this fraction from each side after snapping

# photo -> list of rows; each row = (y_top, y_bottom, [x boundaries]).
# A row with N covers has N+1 x boundaries.
USE_SNAP = False  # automatic edge snapping; unreliable on this rug, so off

# Per-cover corrections where a cover sits off its row: (photo, row, col) ->
# (x_left, x_right, y_top, y_bottom) in full-resolution pixels.
OVERRIDES = {
    ("IMG_5180", 1, 3): (690, 1010, 145, 480),
    ("IMG_5180", 1, 4): (1010, 1330, 135, 480),
    ("IMG_5180", 1, 5): (1335, 1674, 128, 446),
    ("IMG_5180", 2, 5): (1356, 1696, 448, 811),
    ("IMG_5181", 1, 3): (670, 1000, 103, 415),
    ("IMG_5181", 1, 4): (1000, 1310, 100, 410),
    ("IMG_5181", 1, 5): (1310, 1630, 92, 410),
    ("IMG_5184", 1, 4): (990, 1300, 134, 440),
    ("IMG_5184", 1, 5): (1300, 1610, 132, 440),
    ("IMG_5184", 2, 5): (1320, 1660, 425, 745),
    ("IMG_5187", 2, 5): (1340, 1670, 452, 790),
    ("IMG_5191", 1, 5): (1300, 1624, 160, 475),
    ("IMG_5191", 2, 5): (1336, 1680, 462, 795),
    ("IMG_5191", 3, 5): (1360, 1700, 805, 1125),
    ("IMG_5196", 2, 2): (600, 1110, 615, 1150),
}

LAYOUT = {
    "IMG_5176": [(175, 465, [70, 392, 704, 1018, 1346, 1680]),
                 (465, 800, [70, 392, 704, 1018, 1346, 1680]),
                 (800, 1130, [60, 392, 704, 1018, 1346, 1680])],
    "IMG_5177": [(150, 455, [65, 358, 676, 995, 1312, 1645]),
                 (455, 790, [25, 358, 690, 1010, 1345, 1690]),
                 (790, 1140, [0, 345, 680, 1015, 1350, 1705])],
    "IMG_5178": [(135, 420, [80, 405, 715, 1015, 1310, 1650]),
                 (420, 745, [40, 370, 695, 1030, 1340, 1690]),
                 (745, 1110, [0, 345, 700, 1020, 1345, 1690])],
    "IMG_5179": [(100, 397, [115, 425, 730, 1040, 1360, 1690]),
                 (397, 735, [90, 390, 710, 1040, 1360, 1720]),
                 (735, 1085, [30, 375, 700, 1040, 1380, 1730])],
    "IMG_5180": [(160, 490, [40, 360, 690, 1010, 1330, 1680]),
                 (490, 820, [20, 350, 680, 1010, 1350, 1700]),
                 (820, 1175, [0, 340, 680, 1020, 1370, 1720])],
    "IMG_5181": [(130, 420, [20, 350, 670, 1000, 1310, 1630]),
                 (420, 775, [20, 350, 680, 1010, 1330, 1670]),
                 (775, 1120, [0, 330, 680, 1010, 1360, 1700])],
    "IMG_5182": [(120, 415, [30, 370, 700, 1010, 1340, 1670]),
                 (415, 755, [10, 350, 680, 1010, 1340, 1700]),
                 (755, 1120, [0, 320, 680, 1010, 1380, 1720])],
    "IMG_5183": [(110, 405, [60, 380, 690, 1000, 1310, 1630]),
                 (405, 730, [40, 370, 690, 1000, 1320, 1650]),
                 (730, 1080, [0, 340, 680, 1010, 1340, 1680])],
    "IMG_5184": [(140, 440, [90, 400, 700, 990, 1300, 1610]),
                 (440, 755, [60, 400, 700, 1010, 1320, 1660]),
                 (755, 1090, [50, 380, 700, 1030, 1360, 1690])],
    "IMG_5185": [(150, 460, [50, 370, 690, 1000, 1300, 1640]),
                 (460, 775, [10, 340, 670, 990, 1310, 1660]),
                 (775, 1120, [0, 330, 660, 1000, 1330, 1700])],
    "IMG_5186": [(130, 440, [50, 376, 696, 1016, 1330, 1676]),
                 (440, 770, [30, 364, 696, 1020, 1360, 1710]),
                 (770, 1120, [10, 356, 696, 1030, 1376, 1720])],
    "IMG_5187": [(150, 485, [70, 400, 710, 1024, 1336, 1664]),
                 (485, 800, [40, 370, 690, 1010, 1340, 1670]),
                 (800, 1150, [20, 360, 696, 1030, 1370, 1700])],
    "IMG_5188": [(150, 480, [10, 340, 670, 1000, 1330, 1676]),
                 (480, 805, [0, 336, 670, 1000, 1344, 1680]),
                 (805, 1160, [0, 330, 664, 1000, 1350, 1700])],
    "IMG_5189": [(190, 500, [90, 410, 720, 1036, 1356, 1690]),
                 (500, 830, [70, 400, 716, 1044, 1380, 1710]),
                 (830, 1170, [60, 396, 710, 1044, 1380, 1720])],
    "IMG_5190": [(190, 500, [70, 400, 710, 1024, 1336, 1680]),
                 (500, 820, [50, 380, 710, 1036, 1370, 1700]),
                 (820, 1170, [50, 390, 710, 1040, 1376, 1716])],
    "IMG_5191": [(200, 500, [70, 390, 690, 1000, 1300, 1624]),
                 (500, 820, [60, 380, 700, 1010, 1336, 1680]),
                 (820, 1170, [30, 370, 700, 1030, 1360, 1700])],
    "IMG_5192": [(110, 410, [50, 340, 650, 960]),
                 (410, 740, [10, 330, 650, 960]),
                 (740, 1090, [10, 330, 650, 970])],
    "IMG_5193": [(60, 430, [100, 476, 850, 1220, 1600]),
                 (430, 810, [80, 470, 850, 1230, 1620]),
                 (810, 1200, [70, 460, 850, 1240])],
    "IMG_5194": [(160, 460, [60, 370, 680, 990, 1300, 1610]),
                 (460, 765, [50, 360, 680, 994, 1310, 1630]),
                 (765, 1100, [40, 350, 676, 994, 1320, 1650])],
    "IMG_5195": [(120, 445, [10, 330, 664, 990, 1320, 1660]),
                 (445, 780, [10, 340, 674, 1000, 1330, 1660]),
                 (780, 1130, [10, 340, 674, 1000, 1336, 1680])],
    "IMG_5196": [(100, 625, [50, 596, 1104, 1610]),
                 (625, 1160, [60, 600, 1110])],
}


def edge_maps(img):
    """Return |d/dx| and |d/dy| of a lightly blurred grayscale image."""
    g = np.asarray(img.convert("L").filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32)
    gx = np.zeros_like(g)
    gy = np.zeros_like(g)
    gx[:, 1:-1] = np.abs(g[:, 2:] - g[:, :-2])
    gy[1:-1, :] = np.abs(g[2:, :] - g[:-2, :])
    return gx, gy


def peaks(profile, guess, radius, k=6):
    """Top-k local maxima of profile within guess +/- radius, as (pos, score)."""
    lo, hi = max(1, guess - radius), min(len(profile) - 2, guess + radius)
    seg = profile[lo:hi + 1]
    if seg.size == 0:
        return [(guess, 0.0)]
    top = seg.max() or 1.0
    cands = []
    for i in range(len(seg)):
        left = seg[i - 1] if i else -1
        right = seg[i + 1] if i + 1 < len(seg) else -1
        if seg[i] >= left and seg[i] >= right:
            cands.append((lo + i, float(seg[i] / top)))
    cands.sort(key=lambda t: -t[1])
    return cands[:k] + [(guess, 0.0)]


def cell_box(gx, gy, x0, x1, y0, y1):
    """Find the cover's four edges near the guessed box.

    Edge strength = fraction of pixels along the line with a strong
    gradient (long straight cover edges score high; rug texture doesn't).
    Candidate edges are combined with a prior that covers are square and
    that the guess is roughly right.
    """
    h, w = gx.shape

    my0, my1 = max(0, int(y0 + (y1 - y0) * .15)), min(h, int(y1 - (y1 - y0) * .15))
    mx0, mx1 = max(0, int(x0 + (x1 - x0) * .15)), min(w, int(x1 - (x1 - x0) * .15))
    vprof = (gx[my0:my1, :] > EDGE_T).mean(axis=0)   # per column
    hprof = (gy[:, mx0:mx1] > EDGE_T).mean(axis=1)   # per row

    Ls, Rs = peaks(vprof, x0, SNAP), peaks(vprof, x1, SNAP)
    Ts, Bs = peaks(hprof, y0, SNAP_Y), peaks(hprof, y1, SNAP_Y)
    best, best_score = (x0, y0, x1, y1), -1e9
    for L, sl in Ls:
        for R, sr in Rs:
            wd = R - L
            if wd < 100:
                continue
            for T, st in Ts:
                for B, sb in Bs:
                    ht = B - T
                    if ht < 100:
                        continue
                    square = abs(wd - ht) / wd
                    drift = (abs(L - x0) + abs(R - x1) + abs(T - y0) + abs(B - y1)) / (4 * SNAP_Y)
                    score = sl + sr + st + sb - 6 * max(0, square - 0.04) - 0.8 * drift
                    if score > best_score:
                        best, best_score = (L, T, R, B), score
    L, T, R, B = best
    dx, dy = (R - L) * INSET, (B - T) * INSET
    return int(L + dx), int(T + dy), int(R - dx), int(B - dy)


def guess_box(x0, x1, y0, y1):
    dx, dy = (x1 - x0) * INSET, (y1 - y0) * INSET
    return int(x0 + dx), int(y0 + dy), int(x1 - dx), int(y1 - dy)


def crop_photo(photo):
    img = Image.open(IMG / f"{photo}.jpg")
    img.load()
    from PIL import ImageOps
    img = ImageOps.exif_transpose(img)
    gx, gy = edge_maps(img)
    boxes = {}
    for r, (y0, y1, xs) in enumerate(LAYOUT[photo], start=1):
        for c in range(1, len(xs)):
            if (photo, r, c) in OVERRIDES:
                box = guess_box(*OVERRIDES[(photo, r, c)])
            elif USE_SNAP:
                box = cell_box(gx, gy, xs[c - 1], xs[c], y0, y1)
            else:
                box = guess_box(xs[c - 1], xs[c], y0, y1)
            boxes[(r, c)] = box
            img.crop(box).convert("RGB").save(OUT / f"{photo}_r{r}c{c}.jpg", quality=88)
    return img, boxes


def contact_sheet(photo, img, boxes):
    sheet = img.convert("RGB").copy()
    d = ImageDraw.Draw(sheet)
    for v in range(0, max(sheet.size), 50):  # coordinate grid for fixing boxes
        col = (255, 255, 0) if v % 100 else (255, 60, 60)
        d.line([(v, 0), (v, sheet.height)], fill=col, width=1)
        d.line([(0, v), (sheet.width, v)], fill=col, width=1)
        if v % 100 == 0:
            d.text((v + 2, 2), str(v), fill=(255, 60, 60))
            d.text((2, v + 2), str(v), fill=(255, 60, 60))
    for (r, c), b in boxes.items():
        d.rectangle(b, outline=(255, 0, 255), width=4)
        d.text((b[0] + 8, b[1] + 8), f"r{r}c{c}", fill=(255, 0, 255))
    sheet.thumbnail((1400, 1400))
    (OUT / "_contact").mkdir(exist_ok=True)
    sheet.save(OUT / "_contact" / f"{photo}.jpg", quality=80)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    photos = sys.argv[1:] or list(LAYOUT)
    total = 0
    for photo in photos:
        img, boxes = crop_photo(photo)
        contact_sheet(photo, img, boxes)
        total += len(boxes)
        print(f"{photo}: {len(boxes)} covers")
    print(f"Wrote {total} covers to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
