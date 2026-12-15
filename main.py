#!/usr/bin/env python3
"""Loaf Achieved -- a flour-dusted robot hoists its first sourdough.

Everything here is hand-rolled on the Python standard library alone:
a tiny scanline rasteriser paints into an RGB bytearray, and the PNG
container is assembled chunk by chunk with zlib and struct.  No image
library, no fonts, no assets, no network.  A fixed seed keeps the flour
specks in the same place, so every run produces identical bytes.

Output goes to /output/entry.png when that folder is usable, otherwise
to ./output/entry.png under the current working directory.
"""

import binascii
import math
import os
import random
import struct
import zlib

SIZE = 1024

# Palette: warm bakery browns against the robot's teal enamel.
INK = (72, 43, 31)
WALL_TOP = (251, 224, 181)
WALL_LOW = (237, 177, 127)
NIGHT = (50, 65, 103)
NIGHT_EDGE = (88, 106, 148)
MOON = (253, 233, 172)
STAR = (255, 241, 201)
WOOD = (167, 107, 63)
WOOD_DARK = (127, 77, 43)
WOOD_LIGHT = (198, 136, 85)
RUST = (191, 93, 53)
TEAL = (62, 144, 139)
TEAL_DARK = (42, 105, 103)
TEAL_LIGHT = (86, 164, 157)
MINT = (197, 231, 215)
MINT_LIGHT = (216, 241, 227)
SCREEN = (30, 57, 63)
AMBER = (255, 191, 75)
AMBER_PALE = (255, 215, 141)
CRUST = (199, 125, 53)
CRUST_DARK = (159, 89, 37)
CRUST_MID = (215, 147, 71)
CRUMB = (245, 197, 121)
FLOUR = (255, 252, 246)
FLOUR_SHADE = (246, 238, 222)
SACK = (239, 223, 193)
SACK_FOLD = (225, 203, 167)
LEAF = (97, 151, 93)
LEAF_DARK = (65, 115, 65)
WHEAT = (223, 173, 89)
WHEAT_DARK = (185, 139, 65)
CHEEK = (241, 141, 111)


def mix(a, b, t):
    """Blend two RGB tuples; t=0 gives a, t=1 gives b."""
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """A square RGB framebuffer with scanline shape fills.

    Every shape is reduced to horizontal spans, and each span is one
    slice assignment of a repeated 3-byte colour, which keeps pure
    Python comfortably fast at this resolution.  Translucent spans use
    per-channel translation tables applied to strided slices, so glows
    and shadows also avoid per-pixel loops.
    """

    def __init__(self, size=SIZE):
        self.size = size
        self.px = bytearray(size * size * 3)
        self._tables = {}

    # -- span plumbing -------------------------------------------------
    def span(self, y, x0, x1, colour):
        if y < 0 or y >= self.size:
            return
        x0 = max(0, int(round(x0)))
        x1 = min(self.size - 1, int(round(x1)))
        if x1 < x0:
            return
        start = (y * self.size + x0) * 3
        self.px[start:start + (x1 - x0 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)

    def _table(self, target, alpha):
        key = (target, alpha)
        table = self._tables.get(key)
        if table is None:
            table = bytes(round(v + (target - v) * alpha) for v in range(256))
            self._tables[key] = table
        return table

    def blend_span(self, y, x0, x1, colour, alpha):
        if y < 0 or y >= self.size or alpha <= 0:
            return
        if alpha >= 1:
            self.span(y, x0, x1, colour)
            return
        x0 = max(0, int(round(x0)))
        x1 = min(self.size - 1, int(round(x1)))
        if x1 < x0:
            return
        base = (y * self.size + x0) * 3
        end = base + (x1 - x0 + 1) * 3
        for channel in range(3):
            seg = slice(base + channel, end, 3)
            self.px[seg] = bytes(self.px[seg]).translate(
                self._table(colour[channel], alpha))

    def fill_spans(self, spans, colour, alpha=1.0):
        if alpha >= 1:
            for y, x0, x1 in spans:
                self.span(y, x0, x1, colour)
        else:
            for y, x0, x1 in spans:
                self.blend_span(y, x0, x1, colour, alpha)

    # -- span generators -----------------------------------------------
    @staticmethod
    def rect_spans(x0, y0, x1, y1):
        for y in range(int(round(y0)), int(round(y1)) + 1):
            yield y, x0, x1

    @staticmethod
    def ellipse_spans(cx, cy, rx, ry):
        top = int(math.ceil(cy - ry))
        bottom = int(math.floor(cy + ry))
        for y in range(top, bottom + 1):
            t = (y + 0.5 - cy) / ry
            if -1.0 <= t <= 1.0:
                dx = rx * math.sqrt(1.0 - t * t)
                yield y, cx - dx, cx + dx

    @staticmethod
    def rrect_spans(x0, y0, x1, y1, radius):
        r = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        for y in range(int(round(y0)), int(round(y1)) + 1):
            yc = y + 0.5
            if yc < y0 + r:
                dy = (y0 + r) - yc
            elif yc > y1 - r:
                dy = yc - (y1 - r)
            else:
                dy = 0.0
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0.0
            yield y, x0 + inset, x1 - inset

    @staticmethod
    def polygon_spans(points):
        ys = [p[1] for p in points]
        edges = list(zip(points, points[1:] + points[:1]))
        for y in range(int(math.floor(min(ys))), int(math.ceil(max(ys))) + 1):
            yc = y + 0.5
            hits = []
            for (ax, ay), (bx, by) in edges:
                if (ay <= yc < by) or (by <= yc < ay):
                    hits.append(ax + (yc - ay) * (bx - ax) / (by - ay))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                yield y, hits[i], hits[i + 1]

    # -- shapes ---------------------------------------------------------
    def rect(self, x0, y0, x1, y1, colour, alpha=1.0):
        self.fill_spans(self.rect_spans(x0, y0, x1, y1), colour, alpha)

    def ellipse(self, cx, cy, rx, ry, colour, alpha=1.0):
        self.fill_spans(self.ellipse_spans(cx, cy, rx, ry), colour, alpha)

    def circle(self, cx, cy, r, colour, alpha=1.0):
        self.ellipse(cx, cy, r, r, colour, alpha)

    def rrect(self, x0, y0, x1, y1, radius, colour, alpha=1.0):
        self.fill_spans(self.rrect_spans(x0, y0, x1, y1, radius), colour, alpha)

    def polygon(self, points, colour, alpha=1.0):
        self.fill_spans(self.polygon_spans(points), colour, alpha)

    def capsule(self, ax, ay, bx, by, width, colour, alpha=1.0):
        """A thick segment: a quad body with round caps at both ends."""
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(ax + nx, ay + ny), (bx + nx, by + ny),
                      (bx - nx, by - ny), (ax - nx, ay - ny)], colour, alpha)
        self.circle(ax, ay, width / 2, colour, alpha)
        self.circle(bx, by, width / 2, colour, alpha)

    def polyline(self, points, width, colour, alpha=1.0, closed=False):
        pairs = list(zip(points, points[1:]))
        if closed and len(points) > 2:
            pairs.append((points[-1], points[0]))
        for (ax, ay), (bx, by) in pairs:
            self.capsule(ax, ay, bx, by, width, colour, alpha)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, colour, alpha=1.0):
        """Stamp small discs along an elliptical arc (brows, smiles)."""
        sweep = math.radians(end_deg - start_deg)
        steps = max(8, int(abs(sweep) * max(rx, ry) / max(2.0, width * 0.4)))
        for i in range(steps + 1):
            t = math.radians(start_deg) + sweep * i / steps
            self.circle(cx + rx * math.cos(t), cy + ry * math.sin(t),
                        width / 2, colour, alpha)

    def glow(self, cx, cy, radius, colour, strength=0.35):
        """Soft halo: nested translucent discs, faintest on the outside."""
        rings = 9
        for i in range(rings, 0, -1):
            self.circle(cx, cy, radius * i / rings, colour,
                        alpha=strength / rings * 1.6)


def outlined_ellipse(cv, cx, cy, rx, ry, fill, edge=INK, width=5):
    cv.ellipse(cx, cy, rx + width / 2, ry + width / 2, edge)
    cv.ellipse(cx, cy, rx - width / 2, ry - width / 2, fill)


def outlined_rrect(cv, x0, y0, x1, y1, radius, fill, edge=INK, width=5):
    w = width / 2
    cv.rrect(x0 - w, y0 - w, x1 + w, y1 + w, radius + w, edge)
    cv.rrect(x0 + w, y0 + w, x1 - w, y1 - w, max(2, radius - w), fill)


def outlined_polygon(cv, points, fill, edge=INK, width=5):
    cv.polygon(points, fill)
    cv.polyline(points, width, edge, closed=True)


def wobbly_outline(cx, cy, rx, ry, wobble, phase, count=90):
    """A closed, slightly irregular loop -- flour heaps, spilt piles."""
    points = []
    for i in range(count):
        t = 2 * math.pi * i / count
        scale = 1 + wobble * math.sin(3 * t + phase) + 0.4 * wobble * math.sin(5 * t)
        points.append((cx + rx * scale * math.cos(t),
                       cy + ry * scale * math.sin(t)))
    return points


def sparkle(cv, x, y, r, colour):
    cv.polygon([(x, y - r), (x + r * 0.27, y - r * 0.27), (x + r, y),
                (x + r * 0.27, y + r * 0.27), (x, y + r),
                (x - r * 0.27, y + r * 0.27), (x - r, y),
                (x - r * 0.27, y - r * 0.27)], colour)


def flour_dust(cv, rng, cx, cy, spread_x, spread_y, count, r_lo, r_hi,
               colour=FLOUR, alpha=1.0):
    """Scatter flattened flour smears around a centre point."""
    for _ in range(count):
        x = rng.gauss(cx, spread_x)
        y = rng.gauss(cy, spread_y)
        r = rng.uniform(r_lo, r_hi)
        cv.ellipse(x, y, r, r * 0.52, colour, alpha=alpha)


def paint_kitchen(cv):
    """The warm night kitchen behind the hero: wall, window, shelf."""
    # Wall: a gentle top-to-bottom warmth gradient, one row at a time.
    for y in range(SIZE):
        cv.span(y, 0, SIZE - 1, mix(WALL_TOP, WALL_LOW, y / SIZE))

    # Checkerboard tiles peeking out behind the counter.
    for row in range(3):
        for col in range(12):
            x, y = col * 88 - 20, 648 + row * 62
            shade = (226, 156, 110) if (row + col) % 2 else (234, 170, 122)
            outlined_rrect(cv, x, y, x + 80, y + 54, 10, shade,
                           edge=(205, 138, 96), width=3)

    # Arched window on the left, night sky and a crescent moon inside.
    outlined_rrect(cv, 66, 96, 306, 520, 120, NIGHT, edge=WOOD_DARK, width=14)
    cv.rrect(90, 120, 282, 496, 96, NIGHT)  # repaint, then an inner rim
    for i in range(3):
        cv.polyline([(90 + i, 496), (90 + i, 216)], 2, NIGHT_EDGE)
        cv.polyline([(282 - i, 496), (282 - i, 216)], 2, NIGHT_EDGE)
    rng = random.Random(7)
    for _ in range(46):
        x, y = rng.uniform(104, 268), rng.uniform(140, 470)
        cv.circle(x, y, rng.uniform(1.6, 3.4), STAR)
    cv.circle(229, 191, 33, MOON)
    cv.circle(206, 179, 30, NIGHT)  # bite taken out of the moon
    cv.capsule(186, 124, 186, 492, 10, WOOD_DARK)   # mullions
    cv.capsule(76, 330, 296, 330, 10, WOOD_DARK)
    outlined_rrect(cv, 52, 512, 320, 540, 12, WOOD, width=4)  # sill

    # A hopeful little herb in a terracotta pot on the sill.
    outlined_polygon(cv, [(128, 512), (140, 470), (184, 470), (196, 512)], RUST, width=4)
    for dx, dy in ((-26, -34), (0, -48), (26, -34), (-13, -52), (13, -52)):
        outlined_ellipse(cv, 162 + dx, 470 + dy, 15, 12, LEAF, edge=LEAF_DARK, width=3)

    # Shelf of jars on the right, lamplight washing in from off-frame.
    cv.glow(900, 60, 300, (255, 196, 96), strength=0.30)
    outlined_rrect(cv, 716, 268, 978, 292, 10, WOOD, width=4)
    for bx in (748, 930):
        outlined_polygon(cv, [(bx, 292), (bx + 26, 292), (bx, 330)], WOOD_DARK, width=3)
    jars = [(736, 176, 796, (240, 214, 160)), (812, 196, 866, (214, 120, 80)),
            (882, 164, 950, (250, 246, 236))]
    for x0, y0, x1, fill in jars:
        outlined_rrect(cv, x0, y0, x1, 268, 16, fill, width=4)
        outlined_rrect(cv, x0 - 3, y0 - 18, x1 + 3, y0 + 4, 8, RUST, width=4)
        cv.capsule(x0 + 14, y0 + 28, x0 + 14, 244, 7, FLOUR, alpha=0.75)

    # Counter top with plank seams, and the robot's soft shadow on it.
    cv.rect(0, 836, SIZE - 1, SIZE - 1, WOOD)
    cv.rect(0, 836, SIZE - 1, 852, WOOD_LIGHT)
    for i in range(5):
        cv.capsule(0, 862 + i * 38, SIZE - 1, 862 + i * 38, 4, WOOD_DARK)
    cv.capsule(0, 836, SIZE - 1, 836, 5, INK)
    for i in range(6, 0, -1):
        cv.ellipse(518, 918, 218 * i / 6 + 30, 34 * i / 6 + 8,
                   (90, 48, 28), alpha=0.10)


def paint_props(cv):
    """Flour sack spilling on the left; bowl and rolling pin on the right."""
    # Spilt flour first, so the sack sits in its own mess.
    cv.polygon(wobbly_outline(200, 868, 138, 36, 0.10, 1.2), FLOUR)
    cv.polyline(wobbly_outline(200, 868, 138, 36, 0.10, 1.2), 3,
                (214, 200, 178), closed=True)
    sack = [(118, 706), (230, 706), (256, 782), (248, 848), (214, 866),
            (134, 866), (98, 846), (94, 778)]
    outlined_polygon(cv, sack, SACK, width=5)
    outlined_polygon(cv, [(118, 706), (230, 706), (238, 742), (110, 742)],
                     SACK_FOLD, width=4)
    cv.polygon(wobbly_outline(174, 712, 52, 16, 0.12, 0.4), FLOUR)
    # Wheat emblem stencilled on the sack.
    cv.capsule(174, 846, 174, 762, 6, WHEAT_DARK)
    for i in range(4):
        y = 838 - i * 20
        outlined_ellipse(cv, 156, y - 5, 16, 11, WHEAT, edge=WHEAT_DARK, width=3)
        outlined_ellipse(cv, 192, y - 5, 16, 11, WHEAT, edge=WHEAT_DARK, width=3)
    outlined_ellipse(cv, 174, 759, 16, 17, WHEAT, edge=WHEAT_DARK, width=3)

    # Mixing bowl with a pale pool of batter, rolling pin in front.
    outlined_polygon(cv, [(782, 792), (956, 792), (922, 868), (816, 868)], RUST, width=5)
    outlined_ellipse(cv, 869, 786, 93, 20, (250, 240, 222), width=5)
    cv.ellipse(869, 786, 63, 12, FLOUR)
    cv.capsule(724, 920, 948, 886, 40, INK)
    cv.capsule(724, 920, 948, 886, 34, (222, 182, 130))
    cv.capsule(690, 926, 728, 919, 15, WOOD_DARK)
    cv.capsule(944, 887, 984, 880, 15, WOOD_DARK)
    cv.capsule(760, 908, 910, 884, 9, FLOUR, alpha=0.9)


def paint_robot(cv):
    """The baker itself: teal body, floury apron, one very proud eye."""
    cx = 512
    # Stubby legs and rust-red boots planted on the counter.
    for fx in (438, 540):
        outlined_rrect(cv, fx, 812, fx + 46, 884, 16, TEAL_DARK, width=5)
        outlined_rrect(cv, fx - 18, 872, fx + 72, 912, 20, RUST, width=5)

    # Arms sweep up OUTSIDE the head so the hoist reads instantly;
    # ink underlay first gives each arm its cartoon outline.
    for sx, ex, hx in ((400, 306, 302), (624, 718, 722)):
        cv.polyline([(sx, 648), (ex, 512), (hx, 396)], 64, INK)
        cv.polyline([(sx, 648), (ex, 512), (hx, 396)], 54, TEAL)
        outlined_ellipse(cv, ex, 512, 30, 30, TEAL_DARK, width=5)

    # Rounded body with a lighter panel down its left side.
    outlined_rrect(cv, 382, 588, 642, 848, 86, TEAL, width=6)
    cv.rrect(390, 596, 466, 840, 78, TEAL_LIGHT)

    # Apron: neck strap, trapezoid bib, pocket, and a lot of flour.
    cv.capsule(448, 616, cx, 566, 20, FLOUR)
    cv.capsule(576, 616, cx, 566, 20, FLOUR)
    outlined_polygon(cv, [(448, 616), (576, 616), (612, 838), (412, 838)],
                     FLOUR, width=5)
    cv.rrect(468, 736, 556, 812, 14, FLOUR)
    cv.polyline([(468, 750), (468, 798), (482, 812), (542, 812),
                 (556, 798), (556, 750)], 5, (196, 182, 164))
    rng = random.Random(11)
    for _ in range(26):
        x, y = rng.uniform(440, 590), rng.uniform(640, 826)
        r = rng.uniform(6, 20)
        cv.ellipse(x, y, r, r * 0.55, FLOUR_SHADE)
    cv.ellipse(cx, 684, 26, 16, (250, 244, 230))  # one proud handprint smudge

    # Head: mint dome, ear knobs, and a bent antenna with a lit tip.
    cv.glow(cx, 452, 240, (255, 206, 110), strength=0.16)
    outlined_rrect(cv, 364, 330, 660, 600, 104, MINT, width=6)
    cv.rrect(372, 338, 448, 592, 96, MINT_LIGHT)
    for ex in (332, 660):
        outlined_rrect(cv, ex, 438, ex + 34, 522, 14, RUST, width=5)
    cv.capsule(690, 452, 792, 374, 9, INK)
    cv.glow(804, 362, 62, AMBER, strength=0.45)
    outlined_ellipse(cv, 804, 362, 24, 24, AMBER, width=5)
    cv.circle(801, 357, 9, (255, 240, 200))
    # Flour settled on the crown and both cheeks.
    for x, y, r in ((430, 344, 46), (512, 332, 58), (592, 348, 42),
                    (388, 420, 30), (636, 428, 28), (398, 540, 34), (628, 548, 30)):
        cv.ellipse(x, y, r, r * 0.5, FLOUR)

    # Face screen, smudged in one corner where a hand wiped it.
    outlined_rrect(cv, 404, 384, 620, 562, 72, SCREEN, width=5)
    for x, y, r in ((428, 420, 30), (452, 404, 20), (416, 448, 18)):
        cv.ellipse(x, y, r, r * 0.6, (238, 240, 234), alpha=0.9)

    # THE eye: a big amber disc squinting under a heavy, pleased lid.
    cv.glow(cx, 462, 120, AMBER, strength=0.45)
    outlined_ellipse(cv, cx, 463, 76, 67, AMBER, width=5)
    cv.ellipse(cx, 478, 26, 32, (120, 66, 20))        # pupil, low in the squint
    cv.ellipse(cx - 6, 462, 10, 10, (255, 244, 210))  # sparkle
    lid = [(cx - 82, 406)]
    for i in range(25):
        t = i / 24
        lid.append((cx - 82 + 164 * t, 406 + 36 * math.sin(math.pi * t)))
    lid += [(cx + 82, 382), (cx - 82, 382)]
    cv.polygon(lid, SCREEN)
    cv.polyline(lid[1:26], 9, INK)
    cv.arc(cx, 425, 84, 53, 208, 332, 10, AMBER_PALE)   # raised brow
    cv.arc(cx, 526, 42, 30, 18, 162, 9, AMBER_PALE)     # smug little smile
    for chx in (446, 578):
        cv.ellipse(chx, 516, 26, 16, CHEEK, alpha=0.9)


def paint_loaf(cv):
    """The trophy: a lopsided scored boule on a board, held overhead."""
    # Wooden board the loaf rides on.
    outlined_rrect(cv, 268, 330, 756, 362, 16, WOOD, width=5)
    cv.capsule(292, 346, 732, 346, 4, WOOD_DARK)

    # Loaf silhouette: crown leaning right, right flank sagging toward
    # the board as if it might make a break for it.
    loaf = []
    for i in range(110):
        t = 2 * math.pi * i / 110
        x = 514 + 188 * math.cos(t) - 38 * math.sin(t)
        sag = 44 * max(0.0, math.cos(t)) ** 2 if math.sin(t) > -0.2 else 0
        loaf.append((x, min(222 + 122 * math.sin(t) + sag, 344)))
    outlined_polygon(cv, loaf, CRUST, width=6)
    inner = [(514 + (x - 514) * 0.87, 214 + (y - 222) * 0.84) for x, y in loaf]
    cv.polygon(inner, CRUST_MID)
    cv.arc(526, 238, 150, 86, 38, 142, 13, CRUST_DARK)  # shaded underside

    # Three scored slashes opening onto pale crumb.
    for sx, sy, length in ((424, 188, 96), (522, 158, 110), (618, 192, 90)):
        cut = [(sx - length / 2 + length * i / 16,
                sy + 20 * math.sin(math.pi * i / 16) - 10 * i / 16)
               for i in range(17)]
        cv.polyline(cut, 18, CRUMB)
        cv.polyline([(x, y + 9) for x, y in cut], 4, CRUST_DARK)
    flour_dust(cv, random.Random(23), 520, 216, 120, 52, 30, 4, 15,
               colour=(250, 240, 222), alpha=0.9)

    # A heroic drip of dough escaping over the right edge.
    outlined_polygon(cv, [(694, 278), (740, 296), (728, 368), (698, 336)],
                     CRUST, width=4)
    outlined_ellipse(cv, 719, 369, 17, 19, CRUST, width=4)

    # Mint hands gripping the board from the front, fingers curled over.
    for hx in (302, 722):
        outlined_ellipse(cv, hx, 379, 36, 35, MINT, width=5)
        for f in (-20, 0, 20):
            cv.capsule(hx + f, 362, hx + f, 330, 18, MINT)
            outlined_ellipse(cv, hx + f, 329, 10, 11, MINT, width=3)
        cv.ellipse(hx - 4, 379, 18, 13, FLOUR)  # floury palm


def paint_celebration(cv):
    """Sparkles and the flour still hanging in the air."""
    for x, y, r in ((268, 168, 26), (772, 140, 30), (716, 420, 20),
                    (300, 430, 18), (640, 84, 20), (392, 92, 16)):
        sparkle(cv, x, y, r, (255, 206, 96))
    rng = random.Random(41)
    for _ in range(90):
        cv.circle(rng.uniform(240, 800), rng.uniform(90, 760),
                  rng.uniform(1.8, 4.6), (255, 250, 238), alpha=0.95)


def render():
    cv = Canvas()
    paint_kitchen(cv)
    paint_props(cv)
    paint_robot(cv)
    paint_loaf(cv)
    paint_celebration(cv)
    return cv


def encode_png(cv):
    """Serialise the framebuffer as a truecolour PNG, filter 0 rows."""
    row = cv.size * 3
    raw = b"".join(b"\x00" + bytes(cv.px[y * row:(y + 1) * row])
                   for y in range(cv.size))

    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload
                + struct.pack(">I", binascii.crc32(kind + payload) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", cv.size, cv.size, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def main():
    data = encode_png(render())
    if os.path.isdir("/output") and os.access("/output", os.W_OK):
        folder = "/output"
    else:
        folder = os.path.join(os.getcwd(), "output")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "entry.png")
    with open(path, "wb") as handle:
        handle.write(data)
    os.chmod(path, 0o644)
    print(f"Loaf Achieved: wrote {path} ({SIZE}x{SIZE}, {len(data)} bytes)")


if __name__ == "__main__":
    main()
