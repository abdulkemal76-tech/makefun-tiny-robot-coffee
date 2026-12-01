#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy — cozy game-icon art, drawn at runtime with PIL.

One square PNG (1024x1024) of the cutest tiny robot buddy holding a cup of
coffee. Drawn at 4x supersampling and downscaled for clean, tidy edges.

Distinctive details (one memorable robot, not a generic cute-bot):
  * chipped enamel mug with a tiny heart on it
  * a scarf knitted too long, pooling at its feet
  * a dented antenna tipped with a coffee-bean charm
  * steam curling up from the mug into a small heart

Variants (env VARIANT=A|B|C) change palette, scarf and charm details so the
best one can be picked by judging. Default (no env) is the winning variant.
"""

import math
import os

from PIL import Image, ImageDraw, ImageFilter

S = 1024            # final size
SS = 4              # supersampling factor
W = S * SS          # working size

# ---------------------------------------------------------------- palettes
VARIANTS = {
    # A: teal robot, cherry-red scarf, heart steam, cream mug
    "A": {
        "body": (86, 178, 172), "body_dark": (58, 138, 136),
        "belly": (214, 240, 232), "head": (102, 192, 184),
        "scarf": (214, 74, 74), "scarf_dark": (178, 52, 52),
        "mug": (255, 248, 232), "mug_rim": (58, 138, 136),
        "coffee": (94, 58, 32), "heart": (226, 84, 96),
        "bg_top": (255, 241, 214), "bg_bot": (247, 205, 150),
        "table": (198, 138, 84), "table_dark": (172, 112, 62),
        "bean": (110, 66, 38), "blush": (244, 150, 140),
        "charm": "bean",
    },
    # B: warm cream robot, mustard scarf, bean charm, terracotta mug heart
    "B": {
        "body": (240, 196, 120), "body_dark": (214, 164, 84),
        "belly": (255, 240, 210), "head": (244, 206, 134),
        "scarf": (222, 138, 44), "scarf_dark": (190, 110, 28),
        "mug": (255, 248, 232), "mug_rim": (196, 92, 60),
        "coffee": (88, 54, 30), "heart": (196, 92, 60),
        "bg_top": (255, 243, 220), "bg_bot": (250, 214, 168),
        "table": (188, 128, 78), "table_dark": (164, 104, 58),
        "bean": (110, 66, 38), "blush": (240, 140, 120),
        "charm": "bean",
    },
    # C: sage robot, terracotta scarf, star charm, dusty-rose mug
    "C": {
        "body": (150, 178, 128), "body_dark": (118, 148, 98),
        "belly": (232, 240, 214), "head": (164, 190, 140),
        "scarf": (198, 96, 66), "scarf_dark": (168, 72, 48),
        "mug": (250, 232, 222), "mug_rim": (150, 178, 128),
        "coffee": (96, 60, 34), "heart": (214, 96, 110),
        "bg_top": (255, 244, 224), "bg_bot": (246, 208, 158),
        "table": (196, 140, 88), "table_dark": (170, 114, 64),
        "bean": (110, 66, 38), "blush": (242, 150, 138),
        "charm": "star",
    },
}

BEST = "A"   # updated after judging the three candidates


# ---------------------------------------------------------------- helpers
def rr(d, box, radius, **kw):
    """Rounded rectangle, box in working coords."""
    d.rounded_rectangle(box, radius=radius, **kw)


def ell(d, cx, cy, rx, ry, **kw):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], **kw)


def heart(d, cx, cy, s, color):
    """A small filled heart centred at (cx, cy), size s (working coords)."""
    r = s * 0.42
    ell(d, cx - r * 0.55, cy - r * 0.35, r * 0.62, r * 0.62, fill=color)
    ell(d, cx + r * 0.55, cy - r * 0.35, r * 0.62, r * 0.62, fill=color)
    d.polygon([(cx - r * 1.15, cy - r * 0.05),
               (cx + r * 1.15, cy - r * 0.05),
               (cx, cy + r * 1.25)], fill=color)


def star(d, cx, cy, r_out, color):
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        r = r_out if i % 2 == 0 else r_out * 0.45
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, fill=color)


def steam(d, x, y_top, y_bot, color, width, phase=0.0):
    """A wavy steam column drawn as overlapping dots, ending in a heart."""
    steps = 46
    for i in range(steps):
        t = i / (steps - 1)
        y = y_bot + (y_top - y_bot) * t
        sway = math.sin(t * math.pi * 2.2 + phase) * 26 * SS * (0.4 + 0.6 * t)
        r = width * (0.55 + 0.45 * t)
        ell(d, x + sway, y, r, r, fill=color)
    heart(d, x + math.sin(math.pi * 2.2 + phase) * 26 * SS,
          y_top - 30 * SS, 44 * SS, color)


# ---------------------------------------------------------------- drawing
def draw(variant):
    P = VARIANTS[variant]
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # --- background: warm vertical gradient + soft sun glow top-left ---
    for y in range(W):
        t = y / W
        c = tuple(int(P["bg_top"][i] + (P["bg_bot"][i] - P["bg_top"][i]) * t)
                  for i in range(3))
        d.line([(0, y), (W, y)], fill=c + (255,))
    glow = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    ell(gd, W * 0.30, W * 0.22, W * 0.42, W * 0.42,
        fill=(255, 252, 235, 120))
    glow = glow.filter(ImageFilter.GaussianBlur(W // 18))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)

    # --- soft dots in the sky, kept faint so nothing competes ---
    for (fx, fy, fr) in [(0.12, 0.16, 7), (0.88, 0.12, 6), (0.90, 0.34, 5),
                         (0.08, 0.42, 5), (0.82, 0.55, 4), (0.14, 0.62, 4)]:
        ell(d, W * fx, W * fy, fr * SS, fr * SS,
            fill=(255, 255, 255, 90))

    # --- wooden table band along the bottom ---
    d.rectangle([0, W * 0.83, W, W], fill=P["table"] + (255,))
    d.rectangle([0, W * 0.83, W, W * 0.845], fill=P["table_dark"] + (255,))
    for gx in (0.18, 0.52, 0.84):
        d.line([(W * gx, W * 0.86), (W * gx, W)],
               fill=P["table_dark"] + (255,), width=3 * SS)

    # --- ground shadow under the robot ---
    sh = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    ell(sd, W * 0.50, W * 0.885, W * 0.30, W * 0.045, fill=(90, 50, 20, 70))
    sh = sh.filter(ImageFilter.GaussianBlur(W // 60))
    img.alpha_composite(sh)
    d = ImageDraw.Draw(img)

    cx = W * 0.50                      # robot centre x
    head_cy = W * 0.335                # head centre y
    head_rx, head_ry = W * 0.235, W * 0.205

    # --- antenna: dented stem with a coffee-bean charm ---
    d.line([(cx, head_cy - head_ry + 6 * SS), (cx - 8 * SS, W * 0.085)],
           fill=P["body_dark"] + (255,), width=9 * SS)
    d.line([(cx - 8 * SS, W * 0.085), (cx - 26 * SS, W * 0.075)],
           fill=P["body_dark"] + (255,), width=9 * SS)   # the dent kink
    bx, by = cx - 30 * SS, W * 0.062
    if P["charm"] == "bean":
        ell(d, bx, by, 26 * SS, 20 * SS, fill=P["bean"] + (255,))
        d.arc([bx - 16 * SS, by - 12 * SS, bx + 16 * SS, by + 12 * SS],
              start=200, end=340, fill=(255, 240, 210, 255), width=5 * SS)
    else:
        star(d, bx, by, 26 * SS, (232, 170, 60, 255))

    # --- ears / side bolts ---
    ell(d, cx - head_rx - 6 * SS, head_cy, 16 * SS, 16 * SS,
        fill=P["body_dark"] + (255,))
    ell(d, cx + head_rx + 6 * SS, head_cy, 16 * SS, 16 * SS,
        fill=P["body_dark"] + (255,))
    ell(d, cx - head_rx - 6 * SS, head_cy, 7 * SS, 7 * SS,
        fill=(255, 240, 200, 255))
    ell(d, cx + head_rx + 6 * SS, head_cy, 7 * SS, 7 * SS,
        fill=(255, 240, 200, 255))

    # --- head ---
    rr(d, [cx - head_rx, head_cy - head_ry, cx + head_rx, head_cy + head_ry],
       radius=90 * SS, fill=P["head"] + (255,))
    # forehead shine: small and soft, not a white patch
    ell(d, cx - head_rx * 0.38, head_cy - head_ry * 0.62,
        head_rx * 0.30, head_ry * 0.11, fill=(255, 255, 255, 55))

    # --- eyes: big, bright, looking slightly up at the steam heart ---
    eye_y = head_cy - head_ry * 0.08
    eye_dx = head_rx * 0.46
    for ex in (cx - eye_dx, cx + eye_dx):
        ell(d, ex, eye_y, 34 * SS, 42 * SS, fill=(42, 38, 34, 255))
        ell(d, ex + 10 * SS, eye_y - 14 * SS, 12 * SS, 12 * SS,
            fill=(255, 255, 255, 255))
        ell(d, ex - 13 * SS, eye_y + 16 * SS, 5 * SS, 5 * SS,
            fill=(255, 255, 255, 200))
    # happy closed-eye lashes above
    d.arc([cx - eye_dx - 30 * SS, eye_y - 58 * SS, cx - eye_dx + 30 * SS,
           eye_y - 6 * SS], start=200, end=340,
          fill=P["body_dark"] + (255,), width=6 * SS)
    d.arc([cx + eye_dx - 30 * SS, eye_y - 58 * SS, cx + eye_dx + 30 * SS,
           eye_y - 6 * SS], start=200, end=340,
          fill=P["body_dark"] + (255,), width=6 * SS)

    # --- blush cheeks ---
    ell(d, cx - head_rx * 0.78, head_cy + head_ry * 0.42,
        30 * SS, 16 * SS, fill=P["blush"] + (200,))
    ell(d, cx + head_rx * 0.78, head_cy + head_ry * 0.42,
        30 * SS, 16 * SS, fill=P["blush"] + (200,))

    # --- smile: open, warm, with a tiny tongue ---
    d.arc([cx - 52 * SS, head_cy + head_ry * 0.28, cx + 52 * SS,
           head_cy + head_ry * 0.92], start=15, end=165,
          fill=(70, 44, 30, 255), width=8 * SS)
    d.pieslice([cx - 30 * SS, head_cy + head_ry * 0.48, cx + 30 * SS,
                head_cy + head_ry * 0.86], start=0, end=180,
               fill=(214, 96, 110, 255))

    # --- scarf: wrapped band + one end knitted too long, pooling at feet ---
    rr(d, [cx - head_rx - 14 * SS, head_cy + head_ry - 26 * SS,
           cx + head_rx + 14 * SS, head_cy + head_ry + 34 * SS],
       radius=30 * SS, fill=P["scarf"] + (255,))
    for sx in (-0.62, -0.20, 0.22, 0.64):
        d.line([(cx + head_rx * sx, head_cy + head_ry - 24 * SS),
                (cx + head_rx * sx, head_cy + head_ry + 32 * SS)],
               fill=P["scarf_dark"] + (255,), width=5 * SS)
    # (the long scarf tail is drawn after the body, draped in front of it)

    # --- body ---
    body_top = head_cy + head_ry + 8 * SS
    body_bot = W * 0.83
    body_rx = W * 0.20
    rr(d, [cx - body_rx, body_top, cx + body_rx, body_bot],
       radius=80 * SS, fill=P["body"] + (255,))
    # belly panel
    rr(d, [cx - body_rx * 0.62, body_top + 46 * SS,
           cx + body_rx * 0.62, body_bot - 30 * SS],
       radius=56 * SS, fill=P["belly"] + (255,))
    # little heart gauge on the belly, below the mug where it shows
    heart(d, cx, body_top + 238 * SS, 32 * SS, P["heart"] + (255,))

    # --- feet ---
    ell(d, cx - body_rx * 0.52, body_bot - 4 * SS, 46 * SS, 22 * SS,
        fill=P["body_dark"] + (255,))
    ell(d, cx + body_rx * 0.52, body_bot - 4 * SS, 46 * SS, 22 * SS,
        fill=P["body_dark"] + (255,))

    # --- scarf tail: knitted too long, draping in front of the body ---
    top_y = head_cy + head_ry + 10 * SS
    tip_y = body_bot - 6 * SS
    tail = [(cx - head_rx * 0.72, top_y),
            (cx - head_rx * 0.88, top_y + 90 * SS),
            (cx - head_rx * 0.80, tip_y - 30 * SS),
            (cx - head_rx * 0.62, tip_y),
            (cx - head_rx * 0.52, tip_y - 60 * SS),
            (cx - head_rx * 0.50, top_y + 40 * SS)]
    d.polygon(tail, fill=P["scarf"] + (255,))
    # a fold down the tail so it reads as cloth, not a flat slab
    d.line([(cx - head_rx * 0.70, top_y + 30 * SS),
            (cx - head_rx * 0.68, tip_y - 40 * SS)],
           fill=P["scarf_dark"] + (255,), width=4 * SS)
    d.line([(cx - head_rx * 0.84, top_y + 110 * SS),
            (cx - head_rx * 0.68, top_y + 110 * SS)],
           fill=P["scarf_dark"] + (255,), width=5 * SS)
    # fringe at the tail tip, dangling onto the table
    for fx in range(4):
        x0 = cx - head_rx * (0.78 - fx * 0.06)
        d.line([(x0, tip_y - 4 * SS), (x0, tip_y + 14 * SS)],
               fill=P["scarf_dark"] + (255,), width=5 * SS)

    # --- mug: chipped enamel, held with both hands at chest height ---
    mug_cx, mug_cy = cx, body_top + 118 * SS
    mug_w, mug_h = 118 * SS, 96 * SS
    # arms reaching in from the sides to the mug
    d.line([(cx - body_rx + 6 * SS, body_top + 96 * SS),
            (mug_cx - mug_w + 10 * SS, mug_cy + 6 * SS)],
           fill=P["body_dark"] + (255,), width=26 * SS)
    d.line([(cx + body_rx - 6 * SS, body_top + 96 * SS),
            (mug_cx + mug_w - 26 * SS, mug_cy + 10 * SS)],
           fill=P["body_dark"] + (255,), width=26 * SS)
    # hands (little mitt paws) gripping the mug sides
    ell(d, mug_cx - mug_w + 4 * SS, mug_cy + 10 * SS, 24 * SS, 22 * SS,
        fill=P["body_dark"] + (255,))
    ell(d, mug_cx + mug_w - 4 * SS, mug_cy + 10 * SS, 24 * SS, 22 * SS,
        fill=P["body_dark"] + (255,))
    # mug body
    rr(d, [mug_cx - mug_w, mug_cy - mug_h, mug_cx + mug_w, mug_cy + mug_h],
       radius=26 * SS, fill=P["mug"] + (255,))
    # rim band + coffee surface
    rr(d, [mug_cx - mug_w, mug_cy - mug_h, mug_cx + mug_w, mug_cy - mug_h + 30 * SS],
       radius=26 * SS, fill=P["mug_rim"] + (255,))
    d.rectangle([mug_cx - mug_w, mug_cy - mug_h + 14 * SS,
                 mug_cx + mug_w, mug_cy - mug_h + 30 * SS],
                fill=P["mug_rim"] + (255,))
    ell(d, mug_cx, mug_cy - mug_h + 14 * SS, mug_w - 14 * SS, 12 * SS,
        fill=P["coffee"] + (255,))
    # coffee swirl
    d.arc([mug_cx - 52 * SS, mug_cy - mug_h + 2 * SS, mug_cx + 52 * SS,
           mug_cy - mug_h + 26 * SS], start=180, end=420,
          fill=(196, 140, 90, 255), width=5 * SS)
    # the chip on the rim: a small dark notch, enamel missing
    d.polygon([(mug_cx + mug_w - 34 * SS, mug_cy - mug_h - 2 * SS),
               (mug_cx + mug_w - 8 * SS, mug_cy - mug_h - 2 * SS),
               (mug_cx + mug_w - 18 * SS, mug_cy - mug_h + 18 * SS)],
              fill=(70, 60, 52, 255))
    # tiny heart on the mug
    heart(d, mug_cx, mug_cy + 22 * SS, 46 * SS, P["heart"] + (255,))
    # handle: a clean cream loop with a dark outline, attached to the
    # mug's right edge and bulging out past the body silhouette, so it
    # reads as a handle — not as part of the arm. The arc's endpoints
    # sit just inside the mug's right edge; its rightmost point sticks
    # out beyond the body, and the teal arm/hand stop at the mug side,
    # leaving a clear gap between hand and handle.
    d.arc([mug_cx + mug_w - 140 * SS, mug_cy - 80 * SS,
           mug_cx + mug_w + 130 * SS, mug_cy + 80 * SS],
          start=270, end=90, fill=P["mug_rim"] + (255,), width=34 * SS)
    d.arc([mug_cx + mug_w - 140 * SS, mug_cy - 80 * SS,
           mug_cx + mug_w + 130 * SS, mug_cy + 80 * SS],
          start=270, end=90, fill=P["mug"] + (255,), width=20 * SS)

    # --- steam curling up into a small heart, floating beside the chin ---
    # offset to the side so the heart never covers the smile
    steam(d, mug_cx + 72 * SS, body_top - 64 * SS, mug_cy - mug_h - 6 * SS,
          (255, 255, 255, 215), 9 * SS, phase=0.4)

    # --- soft frame: warm rounded border, like a game icon ---
    frame = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    fd = ImageDraw.Draw(frame)
    fd.rounded_rectangle([10 * SS, 10 * SS, W - 10 * SS, W - 10 * SS],
                         radius=64 * SS, outline=(255, 255, 255, 160),
                         width=6 * SS)
    img.alpha_composite(frame)

    return img.convert("RGB").resize((S, S), Image.LANCZOS)


def main():
    variant = os.environ.get("VARIANT", BEST).upper()
    if variant not in VARIANTS:
        variant = BEST
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    img = draw(variant)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out, "PNG", optimize=True)
    print(f"variant={variant} wrote {out} "
          f"{img.size[0]}x{img.size[1]} {os.path.getsize(out)} bytes")


if __name__ == "__main__":
    main()
