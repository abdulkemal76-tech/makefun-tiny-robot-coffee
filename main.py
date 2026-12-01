#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy — cozy game-icon art, drawn at runtime.

Pure Python standard library only (math, os, struct, zlib). A small
rasterizer draws the picture onto a bytearray RGB buffer at 2x
supersampling, the buffer is box-downsampled to 1024x1024, and a
hand-rolled PNG encoder writes the file. No Pillow, no third-party
packages, no network, no files read — so it runs in a plain CPython
image exactly like the competition grader's.

The picture: the cutest tiny robot buddy holding a cup of coffee —
teal robot, cherry-red scarf knitted too long, dented antenna with a
coffee-bean charm, chipped cream enamel mug with a tiny heart, steam
curling up into a small heart. One unmistakable subject, warm and
expressive, clean enough to work as a game icon.
"""

import math
import os
import struct
import zlib

S = 1024            # final size
SS = 2              # supersampling factor
W = S * SS          # working size
W3 = W * 3          # bytes per working row

# ---------------------------------------------------------------- palette
# Winning variant, hard-coded: teal robot, cherry-red scarf, cream mug.
BODY = (86, 178, 172)
BODY_DARK = (58, 138, 136)
BELLY = (214, 240, 232)
HEAD = (102, 192, 184)
SCARF = (214, 74, 74)
SCARF_DARK = (178, 52, 52)
MUG = (255, 248, 232)
MUG_RIM = (58, 138, 136)
COFFEE = (94, 58, 32)
HEART_C = (226, 84, 96)
BG_TOP = (255, 241, 214)
BG_BOT = (247, 205, 150)
TABLE = (198, 138, 84)
TABLE_DARK = (172, 112, 62)
BEAN = (110, 66, 38)
BLUSH = (244, 150, 140)
WHITE = (255, 255, 255)
CREAM = (255, 240, 210)
DARK = (42, 38, 34)
SMILE = (70, 44, 30)
TONGUE = (214, 96, 110)
SWIRL = (196, 140, 90)
CHIP = (70, 60, 52)
SHADOW_C = (90, 50, 20)
GLOW_C = (255, 252, 235)

BUF = bytearray(W * W3)
TABLE_Y0 = int(W * 0.83)
TABLE_BAND_Y1 = int(W * 0.845)


# ---------------------------------------------------------------- backdrop
def bg_gradient(y):
    """Warm cream-to-amber gradient colour at working row y."""
    t = y / (W - 1)
    return (int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t),
            int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t),
            int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t))


def bg_table(y):
    """Table colour at working row y (dark top edge band, then wood)."""
    if y < TABLE_BAND_Y1:
        return TABLE_DARK
    return TABLE


def bg_frame(y):
    """What lies under the picture frame at row y: gradient or table."""
    if y < TABLE_Y0:
        return bg_gradient(y)
    return bg_table(y)


# ---------------------------------------------------------------- spans
def fill_span(y, x0, x1, color):
    """Opaque horizontal span on row y, x in [x0, x1)."""
    if y < 0 or y >= W:
        return
    x0 = int(x0)
    x1 = int(x1)
    if x0 < 0:
        x0 = 0
    if x1 > W:
        x1 = W
    if x1 <= x0:
        return
    i0 = y * W3 + x0 * 3
    BUF[i0:i0 + (x1 - x0) * 3] = bytes(color) * (x1 - x0)


def blend_span_bg(y, x0, x1, color, alpha, bg):
    """Translucent span over a known uniform background colour."""
    if alpha <= 0:
        return
    if alpha >= 255:
        fill_span(y, x0, x1, color)
        return
    ia = 255 - alpha
    fill_span(y, x0, x1,
              ((color[0] * alpha + bg[0] * ia) // 255,
               (color[1] * alpha + bg[1] * ia) // 255,
               (color[2] * alpha + bg[2] * ia) // 255))


def blend_span_px(y, x0, x1, color, alpha):
    """Translucent span blended per pixel onto whatever is underneath."""
    if alpha <= 0:
        return
    if alpha >= 255:
        fill_span(y, x0, x1, color)
        return
    x0 = int(x0)
    x1 = int(x1)
    if x0 < 0:
        x0 = 0
    if x1 > W:
        x1 = W
    if x1 <= x0 or y < 0 or y >= W:
        return
    ia = 255 - alpha
    r, g, b = color
    buf = BUF
    i = y * W3 + x0 * 3
    for _ in range(x1 - x0):
        buf[i] = (buf[i] * ia + r * alpha) // 255
        buf[i + 1] = (buf[i + 1] * ia + g * alpha) // 255
        buf[i + 2] = (buf[i + 2] * ia + b * alpha) // 255
        i += 3


def span(y, x0, x1, color, alpha=255, bg=None):
    """One horizontal span; bg may be None (per-pixel blend), a constant
    RGB tuple, or a callable bg(y) -> RGB for row-uniform blending."""
    if alpha >= 255:
        fill_span(y, x0, x1, color)
    elif bg is None:
        blend_span_px(y, x0, x1, color, alpha)
    elif callable(bg):
        blend_span_bg(y, x0, x1, color, alpha, bg(y))
    else:
        blend_span_bg(y, x0, x1, color, alpha, bg)


# ---------------------------------------------------------------- shapes
def ellipse(cx, cy, rx, ry, color, alpha=255, bg=None):
    """Filled ellipse."""
    if rx <= 0 or ry <= 0:
        return
    y0 = max(0, int(cy - ry))
    y1 = min(W - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        dy = (y + 0.5 - cy) / ry
        d = 1.0 - dy * dy
        if d <= 0:
            continue
        dx = rx * math.sqrt(d)
        span(y, cx - dx, cx + dx + 1, color, alpha, bg)


def disc(cx, cy, r, color, alpha=255, bg=None):
    ellipse(cx, cy, r, r, color, alpha, bg)


def rect(x0, y0, x1, y1, color):
    for y in range(max(0, int(y0)), min(W, int(y1))):
        fill_span(y, x0, x1, color)


def _rrect_span(y, x0, y0, x1, y1, r):
    """Horizontal extent of a rounded rect on row y, or None."""
    if y < y0 or y > y1:
        return None
    yc = y + 0.5
    cy0 = y0 + r
    cy1 = y1 - r
    if yc < cy0:
        t = cy0 - yc
        dx = r - math.sqrt(max(0.0, r * r - t * t))
        return (x0 + dx, x1 - dx)
    if yc > cy1:
        t = yc - cy1
        dx = r - math.sqrt(max(0.0, r * r - t * t))
        return (x0 + dx, x1 - dx)
    return (x0, x1)


def rrect(x0, y0, x1, y1, radius, color, alpha=255, bg=None):
    """Filled rounded rectangle."""
    r = min(radius, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
    for y in range(max(0, int(y0)), min(W - 1, int(y1)) + 1):
        sp = _rrect_span(y, x0, y0, x1, y1, r)
        if sp is not None:
            span(y, sp[0], sp[1], color, alpha, bg)


def stroke_rrect(x0, y0, x1, y1, radius, width, color, alpha, bgfn):
    """Rounded-rectangle outline (outer minus inner rounded rect)."""
    ix0, iy0, ix1, iy1 = x0 + width, y0 + width, x1 - width, y1 - width
    ir = max(0.0, radius - width)
    for y in range(max(0, int(y0)), min(W - 1, int(y1)) + 1):
        outer = _rrect_span(y, x0, y0, x1, y1, radius)
        if outer is None:
            continue
        inner = None
        if iy0 <= y <= iy1:
            inner = _rrect_span(y, ix0, iy0, ix1, iy1, ir)
        if inner is None:
            span(y, outer[0], outer[1], color, alpha, bgfn)
        else:
            span(y, outer[0], inner[0], color, alpha, bgfn)
            span(y, inner[1], outer[1], color, alpha, bgfn)


def polygon(points, color, alpha=255, bg=None):
    """Filled polygon (even-odd scanline fill)."""
    ys = [p[1] for p in points]
    y0 = max(0, int(min(ys)))
    y1 = min(W - 1, int(max(ys)))
    n = len(points)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            px0, py0 = points[i]
            px1, py1 = points[(i + 1) % n]
            if (py0 <= yc < py1) or (py1 <= yc < py0):
                t = (yc - py0) / (py1 - py0)
                xs.append(px0 + t * (px1 - px0))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            span(y, xs[k], xs[k + 1] + 1, color, alpha, bg)


def line(x0, y0, x1, y1, width, color):
    """Thick line with round caps, drawn as stamped discs."""
    dx = x1 - x0
    dy = y1 - y0
    dist = math.hypot(dx, dy)
    steps = max(2, int(dist / max(1.0, width * 0.4)) + 1)
    r = width / 2.0
    for i in range(steps + 1):
        t = i / steps
        disc(x0 + dx * t, y0 + dy * t, r, color)


def arc(cx, cy, rx, ry, start, end, width, color):
    """Elliptical arc, angles in degrees, 0 at 3 o'clock, clockwise
    (PIL convention). Wraps when end < start."""
    span_deg = (end - start) % 360.0
    if span_deg == 0:
        span_deg = 360.0
    length = math.radians(span_deg) * (rx + ry) / 2.0
    steps = max(12, int(length / 2.5) + 1)
    r = width / 2.0
    for i in range(steps + 1):
        a = math.radians(start + span_deg * i / steps)
        disc(cx + rx * math.cos(a), cy + ry * math.sin(a), r, color)


def pieslice(cx, cy, rx, ry, start, end, color):
    """Filled wedge of an ellipse (PIL pieslice convention)."""
    span_deg = (end - start) % 360.0
    if span_deg == 0:
        span_deg = 360.0
    pts = [(cx, cy)]
    steps = max(8, int(math.radians(span_deg) * (rx + ry) / 2.0 / 3.0) + 1)
    for i in range(steps + 1):
        a = math.radians(start + span_deg * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polygon(pts, color)


def heart(cx, cy, s, color, alpha=255):
    """A small filled heart centred at (cx, cy), size s."""
    r = s * 0.42
    ellipse(cx - r * 0.55, cy - r * 0.35, r * 0.62, r * 0.62,
            color, alpha)
    ellipse(cx + r * 0.55, cy - r * 0.35, r * 0.62, r * 0.62,
            color, alpha)
    polygon([(cx - r * 1.15, cy - r * 0.05),
             (cx + r * 1.15, cy - r * 0.05),
             (cx, cy + r * 1.25)], color, alpha)


def _phi(z):
    """Standard normal CDF, for the soft-edge falloff profile."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def soft_ellipse(cx, cy, rx, ry, color, peak, sigma, bgfn, bands=14):
    """A soft-edged ellipse, faking a Gaussian blur of an alpha-`peak`
    ellipse with blur radius `sigma`: nested ellipses whose cumulative
    alpha follows the normal CDF across the rim, so the inside stays
    flat at `peak` and only the edge fades. bgfn(y) gives the untouched
    background colour of each row, so every band blends exactly once."""
    r_eff = (rx + ry) / 2.0
    f_lo = 1.0 - 3.0 * sigma / r_eff
    f_hi = 1.0 + 3.0 * sigma / r_eff
    factors = [f_hi - (f_hi - f_lo) * k / (bands - 1)
               for k in range(bands)]
    alphas = []
    prev_t = 0.0
    for f in factors:
        t = peak * _phi((1.0 - f) * r_eff / sigma) / 255.0
        a = 1.0 - (1.0 - t) / (1.0 - prev_t) if prev_t < 1.0 else 0.0
        alphas.append(a * 255.0)
        prev_t = t
    n = len(alphas)
    y0 = max(0, int(cy - ry * f_hi))
    y1 = min(W - 1, int(cy + ry * f_hi))
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        hs = []
        for f in factors:
            ry_i = ry * f
            dy = (yc - cy) / ry_i
            if abs(dy) >= 1:
                hs.append(0.0)
            else:
                hs.append(rx * f * math.sqrt(1.0 - dy * dy))
        if hs[0] <= 0:
            continue
        hs.append(0.0)
        bg = bgfn(y)
        prod = 1.0
        for k in range(n):
            prod *= (1.0 - alphas[k] / 255.0)
            a = int(round((1.0 - prod) * 255))
            if hs[k] <= 0:
                continue
            span(y, cx - hs[k], cx - hs[k + 1], color, a, bg)
            span(y, cx + hs[k + 1], cx + hs[k], color, a, bg)


def steam(x, y_top, y_bot, color, width, phase=0.0):
    """A wavy steam column drawn as overlapping dots, ending in a heart.
    Opaque white, as the original ImageDraw fill lands."""
    steps = 46
    for i in range(steps):
        t = i / (steps - 1)
        y = y_bot + (y_top - y_bot) * t
        sway = math.sin(t * math.pi * 2.2 + phase) * 26 * SS * (0.4 + 0.6 * t)
        r = width * (0.55 + 0.45 * t)
        disc(x + sway, y, r, color)
    heart(x + math.sin(math.pi * 2.2 + phase) * 26 * SS,
          y_top - 30 * SS, 44 * SS, color)


# ---------------------------------------------------------------- drawing
def draw():
    # --- background: warm vertical gradient + soft sun glow top-left ---
    for y in range(W):
        BUF[y * W3:(y + 1) * W3] = bytes(bg_gradient(y)) * W
    soft_ellipse(W * 0.30, W * 0.22, W * 0.42, W * 0.42, GLOW_C,
                 120, W // 18, bg_gradient)

    # NOTE: the original PIL program drew its "translucent" fills with
    # ImageDraw, which replaces pixels instead of blending them — so a
    # fill of (255,255,255,90) lands as pure white in the final RGB
    # image. The dots, shine, blush and steam are opaque here on purpose.
    for (fx, fy, fr) in [(0.12, 0.16, 7), (0.88, 0.12, 6), (0.90, 0.34, 5),
                         (0.08, 0.42, 5), (0.82, 0.55, 4), (0.14, 0.62, 4)]:
        disc(W * fx, W * fy, fr * SS, WHITE)

    # --- wooden table band along the bottom ---
    rect(0, W * 0.83, W, W, TABLE)
    rect(0, W * 0.83, W, W * 0.845, TABLE_DARK)
    for gx in (0.18, 0.52, 0.84):
        line(W * gx, W * 0.86, W * gx, W, 3 * SS, TABLE_DARK)

    # --- ground shadow under the robot ---
    soft_ellipse(W * 0.50, W * 0.885, W * 0.30, W * 0.045, SHADOW_C,
                 70, W // 60, bg_table)

    cx = W * 0.50                      # robot centre x
    head_cy = W * 0.335                # head centre y
    head_rx, head_ry = W * 0.235, W * 0.205

    # --- antenna: dented stem with a coffee-bean charm ---
    line(cx, head_cy - head_ry + 6 * SS, cx - 8 * SS, W * 0.085,
         9 * SS, BODY_DARK)
    line(cx - 8 * SS, W * 0.085, cx - 26 * SS, W * 0.075,
         9 * SS, BODY_DARK)   # the dent kink
    bx, by = cx - 30 * SS, W * 0.062
    ellipse(bx, by, 26 * SS, 20 * SS, BEAN)
    arc(bx, by, 16 * SS, 12 * SS, 200, 340, 5 * SS, CREAM)

    # --- ears / side bolts ---
    disc(cx - head_rx - 6 * SS, head_cy, 16 * SS, BODY_DARK)
    disc(cx + head_rx + 6 * SS, head_cy, 16 * SS, BODY_DARK)
    disc(cx - head_rx - 6 * SS, head_cy, 7 * SS, CREAM)
    disc(cx + head_rx + 6 * SS, head_cy, 7 * SS, CREAM)

    # --- head ---
    rrect(cx - head_rx, head_cy - head_ry, cx + head_rx, head_cy + head_ry,
          90 * SS, HEAD)
    # forehead shine: opaque white, as the original ImageDraw fill lands
    ellipse(cx - head_rx * 0.38, head_cy - head_ry * 0.62,
            head_rx * 0.30, head_ry * 0.11, WHITE)

    # --- eyes: big, bright, looking slightly up at the steam heart ---
    eye_y = head_cy - head_ry * 0.08
    eye_dx = head_rx * 0.46
    for ex in (cx - eye_dx, cx + eye_dx):
        ellipse(ex, eye_y, 34 * SS, 42 * SS, DARK)
        ellipse(ex + 10 * SS, eye_y - 14 * SS, 12 * SS, 12 * SS, WHITE)
        ellipse(ex - 13 * SS, eye_y + 16 * SS, 5 * SS, 5 * SS, WHITE)
    # happy closed-eye lashes above
    arc(cx - eye_dx, eye_y - 32 * SS, 30 * SS, 26 * SS, 200, 340,
        6 * SS, BODY_DARK)
    arc(cx + eye_dx, eye_y - 32 * SS, 30 * SS, 26 * SS, 200, 340,
        6 * SS, BODY_DARK)

    # --- blush cheeks (opaque, as the original ImageDraw fill lands) ---
    ellipse(cx - head_rx * 0.78, head_cy + head_ry * 0.42,
            30 * SS, 16 * SS, BLUSH)
    ellipse(cx + head_rx * 0.78, head_cy + head_ry * 0.42,
            30 * SS, 16 * SS, BLUSH)

    # --- smile: open, warm, with a tiny tongue ---
    arc(cx, head_cy + head_ry * 0.60, 52 * SS, 32 * SS, 15, 165,
        8 * SS, SMILE)
    pieslice(cx, head_cy + head_ry * 0.67, 30 * SS, head_ry * 0.19, 0, 180,
             TONGUE)

    # --- scarf: wrapped band + one end knitted too long, pooling at feet ---
    rrect(cx - head_rx - 14 * SS, head_cy + head_ry - 26 * SS,
          cx + head_rx + 14 * SS, head_cy + head_ry + 34 * SS,
          30 * SS, SCARF)
    for sx in (-0.62, -0.20, 0.22, 0.64):
        line(cx + head_rx * sx, head_cy + head_ry - 24 * SS,
             cx + head_rx * sx, head_cy + head_ry + 32 * SS,
             5 * SS, SCARF_DARK)

    # --- body ---
    body_top = head_cy + head_ry + 8 * SS
    body_bot = W * 0.83
    body_rx = W * 0.20
    rrect(cx - body_rx, body_top, cx + body_rx, body_bot,
          80 * SS, BODY)
    # belly panel
    rrect(cx - body_rx * 0.62, body_top + 46 * SS,
          cx + body_rx * 0.62, body_bot - 30 * SS,
          56 * SS, BELLY)
    # little heart gauge on the belly, below the mug where it shows
    heart(cx, body_top + 238 * SS, 32 * SS, HEART_C)

    # --- feet ---
    ellipse(cx - body_rx * 0.52, body_bot - 4 * SS, 46 * SS, 22 * SS,
            BODY_DARK)
    ellipse(cx + body_rx * 0.52, body_bot - 4 * SS, 46 * SS, 22 * SS,
            BODY_DARK)

    # --- scarf tail: knitted too long, draping in front of the body ---
    top_y = head_cy + head_ry + 10 * SS
    tip_y = body_bot - 6 * SS
    tail = [(cx - head_rx * 0.72, top_y),
            (cx - head_rx * 0.88, top_y + 90 * SS),
            (cx - head_rx * 0.80, tip_y - 30 * SS),
            (cx - head_rx * 0.62, tip_y),
            (cx - head_rx * 0.52, tip_y - 60 * SS),
            (cx - head_rx * 0.50, top_y + 40 * SS)]
    polygon(tail, SCARF)
    # a fold down the tail so it reads as cloth, not a flat slab
    line(cx - head_rx * 0.70, top_y + 30 * SS,
         cx - head_rx * 0.68, tip_y - 40 * SS, 4 * SS, SCARF_DARK)
    line(cx - head_rx * 0.84, top_y + 110 * SS,
         cx - head_rx * 0.68, top_y + 110 * SS, 5 * SS, SCARF_DARK)
    # fringe at the tail tip, dangling onto the table
    for fx in range(4):
        x0 = cx - head_rx * (0.78 - fx * 0.06)
        line(x0, tip_y - 4 * SS, x0, tip_y + 14 * SS, 5 * SS, SCARF_DARK)

    # --- mug: chipped enamel, held with both hands at chest height ---
    mug_cx, mug_cy = cx, body_top + 118 * SS
    mug_w, mug_h = 118 * SS, 96 * SS
    # arms reaching in from the sides to the mug
    line(cx - body_rx + 6 * SS, body_top + 96 * SS,
         mug_cx - mug_w + 10 * SS, mug_cy + 6 * SS, 26 * SS, BODY_DARK)
    line(cx + body_rx - 6 * SS, body_top + 96 * SS,
         mug_cx + mug_w - 26 * SS, mug_cy + 10 * SS, 26 * SS, BODY_DARK)
    # hands (little mitt paws) gripping the mug sides
    ellipse(mug_cx - mug_w + 4 * SS, mug_cy + 10 * SS, 24 * SS, 22 * SS,
            BODY_DARK)
    ellipse(mug_cx + mug_w - 4 * SS, mug_cy + 10 * SS, 24 * SS, 22 * SS,
            BODY_DARK)
    # mug body
    rrect(mug_cx - mug_w, mug_cy - mug_h, mug_cx + mug_w, mug_cy + mug_h,
          26 * SS, MUG)
    # rim band + coffee surface
    rrect(mug_cx - mug_w, mug_cy - mug_h, mug_cx + mug_w,
          mug_cy - mug_h + 30 * SS, 26 * SS, MUG_RIM)
    rect(mug_cx - mug_w, mug_cy - mug_h + 14 * SS,
         mug_cx + mug_w, mug_cy - mug_h + 30 * SS, MUG_RIM)
    ellipse(mug_cx, mug_cy - mug_h + 14 * SS, mug_w - 14 * SS, 12 * SS,
            COFFEE)
    # coffee swirl
    arc(mug_cx, mug_cy - mug_h + 14 * SS, 52 * SS, 12 * SS, 180, 420,
        5 * SS, SWIRL)
    # the chip on the rim: a small dark notch, enamel missing
    polygon([(mug_cx + mug_w - 34 * SS, mug_cy - mug_h - 2 * SS),
             (mug_cx + mug_w - 8 * SS, mug_cy - mug_h - 2 * SS),
             (mug_cx + mug_w - 18 * SS, mug_cy - mug_h + 18 * SS)],
            CHIP)
    # tiny heart on the mug
    heart(mug_cx, mug_cy + 22 * SS, 46 * SS, HEART_C)
    # handle: a clean cream loop with a dark outline, attached to the
    # mug's right edge and bulging out past the body silhouette, so it
    # reads as a handle — not as part of the arm.
    arc(mug_cx + mug_w - 5 * SS, mug_cy, 135 * SS, 80 * SS, 270, 90,
        34 * SS, MUG_RIM)
    arc(mug_cx + mug_w - 5 * SS, mug_cy, 135 * SS, 80 * SS, 270, 90,
        20 * SS, MUG)

    # --- steam curling up into a small heart, floating beside the chin ---
    # offset to the side so the heart never covers the smile
    steam(mug_cx + 72 * SS, body_top - 64 * SS, mug_cy - mug_h - 6 * SS,
          WHITE, 9 * SS, phase=0.4)

    # --- soft frame: warm rounded border, like a game icon ---
    stroke_rrect(10 * SS, 10 * SS, W - 10 * SS, W - 10 * SS,
                 64 * SS, 6 * SS, WHITE, 160, bg_frame)


# ---------------------------------------------------------------- output
def downsample():
    """Box-average the 2x working buffer down to SxS RGB bytes."""
    out = bytearray(S * S * 3)
    buf = BUF
    for oy in range(S):
        b0 = (2 * oy) * W3
        b1 = b0 + W3
        o = oy * S * 3
        for ox in range(S):
            i = b0 + ox * 6
            j = b1 + ox * 6
            out[o + ox * 3] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3] + 2) // 4
            out[o + ox * 3 + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4] + 2) // 4
            out[o + ox * 3 + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5] + 2) // 4
    return out


def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def encode_png(rgb, w, h):
    """Minimal PNG encoder: 8-bit RGB, filter 0 scanlines, zlib IDAT."""
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) +
            _chunk(b"IDAT", zlib.compress(bytes(raw), 6)) +
            _chunk(b"IEND", b""))


def main():
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    draw()
    data = encode_png(downsample(), S, S)
    d = os.path.dirname(out)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    print(f"wrote {out} {S}x{S} {len(data)} bytes")


if __name__ == "__main__":
    main()
