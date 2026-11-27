#!/usr/bin/env python3

import math
import time
import tkinter as tk
import tkinter.font as tkfont



WIN_W, WIN_H = 1000, 850
BG = "#0F0F1A"
FONT_PX = 17               # text height in pixels
ROW_GAP = 7                # extra vertical space between lines (px)
WORD_GAP = 12              # minimum horizontal space between words (px)
MAX_WORD_GAP = 34          # words are spread out evenly, but never further apart than this
EDGE_PAD = 10              # clear margin between text and the heart's outline (px)
EDGE_MARGIN = 26           # empty border around the heart inside the window (px)
ANIMATE = True
DELAY = 0.03               # seconds between words
ROW_DELAY = 0.06           # extra pause between lines
SHOW_OUTLINE = False       # draw a faint heart outline too

GRADIENT_SHIFT_STRENGTH = 1.0   # 0 = stay crimson, 1 = full shift to rose
GRADIENT_CURVE = 0.88           # <1 shifts to rose sooner, >1 keeps crimson longer
GRADIENT_STOPS = [
    (201, 24, 74),    # deep crimson
    (230, 57, 86),    # rich crimson-red
    (255, 92, 138),   # vibrant rose-pink
    (255, 111, 97),   # warm coral
    (255, 143, 163),  # soft rose
    (255, 179, 193),  # pale petal rose
]

FONT_CHOICES = ["Segoe UI", "Helvetica Neue", "Noto Sans", "DejaVu Sans",
                "Arial", "Liberation Sans"]

ARABIC_PRESHAPED = True
ARABIC_LOVE = "ﺐﺣ" if ARABIC_PRESHAPED else "حب"

WORDS = [
    "Love", "Amour", "Amore", "Liebe", "Amor", "Любовь", "愛", "사랑",
    ARABIC_LOVE, "प्यार", "Amor", "Liefde", "Cinta", "爱", "Aşk", "Αγάπη",
    "Kärlek", "Miłość", "Rakkaus", "Mahal", "Upendo", "Cariad", "Szeretet",
    "Aloha",
]



# Colour

def _lerp(a, b, t):
    return a + (b - a) * t


def _ch(v):
    return max(0, min(255, int(round(v))))


def depth_color(depth, jitter):
    """depth: 0 = at the outline, 1 = deepest inside. Returns '#RRGGBB'."""
    strength = max(0.0, min(1.0, GRADIENT_SHIFT_STRENGTH))
    p = (max(0.0, min(1.0, depth)) ** max(0.15, GRADIENT_CURVE)) * strength
    scaled = p * (len(GRADIENT_STOPS) - 1)
    i = min(int(scaled), len(GRADIENT_STOPS) - 2)
    f = scaled - i
    (r1, g1, b1), (r2, g2, b2) = GRADIENT_STOPS[i], GRADIENT_STOPS[i + 1]
    d = ((jitter % 3) - 1) * 9.0
    return "#{:02X}{:02X}{:02X}".format(
        _ch(_lerp(r1, r2, f) + d), _ch(_lerp(g1, g2, f) + d * 0.6),
        _ch(_lerp(b1, b2, f) + d * 0.6))



# Heart geometry (canvas coordinates: y grows downward)

def heart_polygon(width, height, line_h):
    pts = []
    n = 1600
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((x, -y))                      # flip so up is up on screen
    ys = [p[1] for p in pts]
    ymin, ymax = min(ys), max(ys)
    avail_w = width - 2 * EDGE_MARGIN
    avail_h = height - 2 * EDGE_MARGIN
    scale = min(avail_w / 32.0, avail_h / (ymax - ymin))
    cx, cy = width / 2, height / 2
    ymid = (ymin + ymax) / 2
    return [(cx + x * scale, cy + (y - ymid) * scale) for x, y in pts]


def intervals_at(poly, y):
    """Horizontal [x0, x1] spans inside the polygon on the line at height y."""
    xs = []
    j = len(poly) - 1
    for i in range(len(poly)):
        (xi, yi), (xj, yj) = poly[i], poly[j]
        if (yi > y) != (yj > y):
            xs.append(xi + (y - yi) * (xj - xi) / (yj - yi))
        j = i
    xs.sort()
    return [(xs[k], xs[k + 1]) for k in range(0, len(xs) - 1, 2)]


def intersect(a, b):
    out = []
    for a0, a1 in a:
        for b0, b1 in b:
            lo, hi = max(a0, b0), min(a1, b1)
            if hi > lo:
                out.append((lo, hi))
    return sorted(out)


def row_spans(poly, yc, line_h):
    """Where a full text line centred at yc fits: must be inside at top, middle, bottom."""
    h = line_h / 2
    spans = intervals_at(poly, yc)
    for y in (yc - h, yc + h):
        spans = intersect(spans, intervals_at(poly, y))
    return [(x0 + EDGE_PAD, x1 - EDGE_PAD) for x0, x1 in spans
            if x1 - x0 > 2 * EDGE_PAD]



# Layout: fill each line with words, spread evenly, nothing overlapping

def layout(poly, widths, line_h):
    ys = [p[1] for p in poly]
    top, bottom = min(ys), max(ys)
    xs = [p[0] for p in poly]
    cx = (min(xs) + max(xs)) / 2
    cy = (top + bottom) / 2
    half_w = (max(xs) - min(xs)) / 2
    half_h = (bottom - top) / 2

    pitch = line_h + ROW_GAP
    rows = []
    yc = top + line_h / 2 + EDGE_PAD
    # nudge so rows are centred vertically in the heart
    n_rows = int((bottom - top - 2 * EDGE_PAD) // pitch) + 1
    yc += ((bottom - top - 2 * EDGE_PAD) - (n_rows - 1) * pitch - line_h) / 2

    pointer = 0
    order_len = len(WORDS)
    for r in range(n_rows):
        y = yc + r * pitch
        row_items = []
        for x0, x1 in row_spans(poly, y, line_h):
            span = x1 - x0
            chosen = []
            used = 0.0
            tries = 0
            while tries < order_len:
                idx = (pointer + tries) % order_len
                w = widths[idx]
                need = w if not chosen else w + WORD_GAP
                if used + need <= span:
                    chosen.append(idx)
                    used += need
                    pointer = (idx + 1) % order_len
                    tries = 0
                else:
                    tries += 1
            if not chosen:
                continue
            total_w = sum(widths[i] for i in chosen)
            if len(chosen) == 1:
                gap = 0.0
                start = x0 + (span - total_w) / 2
            else:
                gap = min((span - total_w) / (len(chosen) - 1), MAX_WORD_GAP)
                start = x0 + (span - (total_w + gap * (len(chosen) - 1))) / 2
            x = start
            for idx in chosen:
                w = widths[idx]
                row_items.append((r, WORDS[idx], x + w / 2, y))
                x += w + gap
        rows.extend(row_items)

    # depth: 0 at the outline, 1 near the middle of the heart
    result = []
    for r, text, x, y in rows:
        d = math.hypot((x - cx) / half_w, (y - cy) / half_h)
        result.append((r, text, x, y, max(0.0, 1.0 - d)))
    return result



# Main

def pick_font_family(root):
    installed = set(tkfont.families(root))
    for name in FONT_CHOICES:
        if name in installed:
            return name
    return tkfont.nametofont("TkDefaultFont").actual("family")


def main():
    root = tk.Tk()
    root.title("Love in Every Language")
    root.geometry(f"{WIN_W}x{WIN_H}")
    root.configure(bg=BG)
    canvas = tk.Canvas(root, bg=BG, highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    root.update()

    font = tkfont.Font(root=root, family=pick_font_family(root),
                       size=-FONT_PX, weight="bold")
    line_h = font.metrics("linespace")
    width, height = canvas.winfo_width(), canvas.winfo_height()

    poly = heart_polygon(width, height, line_h)
    widths = [font.measure(w) for w in WORDS]
    items = layout(poly, widths, line_h)

    if SHOW_OUTLINE:
        canvas.create_polygon(poly, outline="#3a2030", fill="", width=1)

    try:
        last_row = None
        for k, (row, text, x, y, depth) in enumerate(items):
            if ANIMATE and last_row is not None and row != last_row:
                root.update()
                time.sleep(ROW_DELAY)
            last_row = row
            canvas.create_text(x, y, text=text, font=font,
                               fill=depth_color(depth, k), anchor="center")
            if ANIMATE:
                root.update()
                time.sleep(DELAY)
        root.update()
    except tk.TclError:
        return
    root.mainloop()


if __name__ == "__main__":
    main()