#!/usr/bin/env python3
"""Loaf Achieved — a flour-dusted robot's first sourdough.

Procedural picture drawn with Pillow at 2x and downscaled for smooth edges.
Deterministic: fixed seed, no network, no fonts, no external assets.
Writes /output/entry.png when that directory exists/is writable, else
./output/entry.png. Canvas 1024x1024, well under 1 MiB.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

S = 2                      # supersample factor
W = H = 1024
INK = (74, 44, 32)         # warm brown outline
CREAM = (252, 240, 214)
TEAL = (63, 143, 138)
TEAL_D = (43, 105, 104)
MINT = (196, 230, 214)
SCREEN = (31, 58, 64)
AMBER = (255, 190, 74)
RUST = (190, 92, 52)
WOOD = (166, 106, 62)
WOOD_D = (128, 78, 44)
CRUST = (198, 124, 52)
CRUST_D = (160, 90, 38)
CRUMB = (244, 196, 120)
WHITE = (255, 252, 246)


def sc(v):
    return v * S


def box(x0, y0, x1, y1):
    return [sc(x0), sc(y0), sc(x1), sc(y1)]


def pts(seq):
    return [(sc(x), sc(y)) for x, y in seq]


def blob(cx, cy, rx, ry, wobble, phase, n=90):
    """Closed organic blob outline (for the sagging loaf, flour piles)."""
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        r = 1 + wobble * math.sin(3 * t + phase) + 0.4 * wobble * math.sin(5 * t)
        out.append((cx + rx * r * math.cos(t), cy + ry * r * math.sin(t)))
    return out


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def glow(base, cx, cy, r, colour, alpha):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse(box(cx - r, cy - r, cx + r, cy + r), fill=colour + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(sc(r * 0.55)))
    base.alpha_composite(layer)


def draw_scene():
    img = Image.new("RGBA", (sc(W), sc(H)), CREAM + (255,))
    d = ImageDraw.Draw(img)

    # --- warm kitchen wall: vertical gradient ---------------------------
    top, bottom = (250, 222, 178), (238, 178, 128)
    for y in range(sc(H)):
        d.line([(0, y), (sc(W), y)], fill=lerp(top, bottom, y / sc(H)))

    # tile band behind the counter
    for row in range(3):
        for col in range(12):
            x, y = col * 88 - 20, 648 + row * 62
            shade = (226, 156, 110) if (row + col) % 2 else (234, 170, 122)
            d.rounded_rectangle(box(x, y, x + 80, y + 54), sc(10),
                                fill=shade, outline=(205, 138, 96), width=sc(3))

    # --- arched window, left: night outside, moon -----------------------
    d.rounded_rectangle(box(66, 96, 306, 520), sc(120), fill=(52, 66, 104),
                        outline=WOOD_D, width=sc(14))
    d.rounded_rectangle(box(90, 120, 282, 496), sc(96), outline=(86, 104, 146),
                        width=sc(4))
    rng = random.Random(7)
    for _ in range(46):
        x, y = rng.uniform(104, 268), rng.uniform(140, 470)
        r = rng.uniform(1.6, 3.4)
        d.ellipse(box(x - r, y - r, x + r, y + r), fill=(255, 240, 200))
    d.ellipse(box(196, 158, 262, 224), fill=(252, 232, 170))          # moon
    d.ellipse(box(176, 146, 236, 212), fill=(52, 66, 104))            # crescent bite
    d.line(pts([(186, 120), (186, 496)]), fill=WOOD_D, width=sc(10))  # mullions
    d.line(pts([(72, 330), (300, 330)]), fill=WOOD_D, width=sc(10))
    d.rounded_rectangle(box(52, 512, 320, 540), sc(12), fill=WOOD, outline=INK, width=sc(4))
    # little plant on the sill
    d.polygon(pts([(128, 512), (140, 470), (184, 470), (196, 512)]), fill=RUST, outline=INK)
    for dx, dy in ((-26, -34), (0, -48), (26, -34), (-13, -52), (13, -52)):
        d.ellipse(box(162 + dx - 15, 470 + dy - 12, 162 + dx + 15, 470 + dy + 12),
                  fill=(96, 150, 92), outline=(66, 116, 66), width=sc(3))

    # --- shelf with jars, right -----------------------------------------
    d.rounded_rectangle(box(716, 268, 978, 292), sc(10), fill=WOOD, outline=INK, width=sc(4))
    for bx in (748, 930):
        d.polygon(pts([(bx, 292), (bx + 26, 292), (bx, 330)]), fill=WOOD_D, outline=INK)
    jars = [(736, 176, 796, 268, (240, 214, 160)), (812, 196, 866, 268, (214, 120, 80)),
            (882, 164, 950, 268, (250, 246, 236))]
    for x0, y0, x1, y1, fill in jars:
        d.rounded_rectangle(box(x0, y0, x1, y1), sc(16), fill=fill, outline=INK, width=sc(4))
        d.rounded_rectangle(box(x0 - 3, y0 - 18, x1 + 3, y0 + 4), sc(8),
                            fill=RUST, outline=INK, width=sc(4))
        d.line(pts([(x0 + 14, y0 + 26), (x0 + 14, y1 - 24)]), fill=(255, 255, 255), width=sc(7))

    # warm lamplight wash from the top right (fixture itself stays off-frame
    # so it never collides with the shelf)
    glow(img, 900, 60, 300, (255, 196, 96), 80)
    d = ImageDraw.Draw(img)

    # --- counter ----------------------------------------------------------
    d.rectangle(box(0, 836, W, H), fill=WOOD)
    for i in range(5):
        y = 862 + i * 38
        d.line(pts([(0, y), (W, y)]), fill=WOOD_D, width=sc(4))
    d.rectangle(box(0, 836, W, 852), fill=(196, 134, 84))
    d.line(pts([(0, 836), (W, 836)]), fill=INK, width=sc(5))

    # soft shadow under the robot
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse(box(300, 884, 736, 952), fill=(90, 48, 28, 110))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(sc(18))))
    d = ImageDraw.Draw(img)

    # --- tipped flour sack, left, spilling --------------------------------
    d.polygon(pts(blob(200, 868, 138, 36, 0.10, 1.2)), fill=WHITE, outline=(214, 200, 178))
    # slumped sack: narrow folded mouth, bulging belly, sagging base
    sack = [(118, 706), (230, 706), (256, 782), (248, 848), (214, 866),
            (134, 866), (98, 846), (94, 778)]
    d.polygon(pts(sack), fill=(238, 222, 192), outline=INK)
    d.polygon(pts([(118, 706), (230, 706), (238, 742), (110, 742)]), fill=(224, 202, 166), outline=INK)
    d.polygon(pts(blob(174, 712, 52, 16, 0.12, 0.4)), fill=WHITE)  # flour heaped in the mouth
    # wheat stalk emblem on the sack
    d.line(pts([(174, 846), (174, 762)]), fill=(186, 140, 66), width=sc(6))
    for i in range(4):
        y = 838 - i * 20
        d.ellipse(box(140, y - 16, 172, y + 6), fill=(222, 172, 88), outline=(186, 140, 66), width=sc(3))
        d.ellipse(box(176, y - 16, 208, y + 6), fill=(222, 172, 88), outline=(186, 140, 66), width=sc(3))
    d.ellipse(box(158, 742, 190, 776), fill=(222, 172, 88), outline=(186, 140, 66), width=sc(3))

    # --- mixing bowl + rolling pin, right ---------------------------------
    d.polygon(pts([(782, 792), (956, 792), (922, 868), (816, 868)]), fill=RUST, outline=INK)
    d.ellipse(box(776, 766, 962, 806), fill=(250, 240, 222), outline=INK, width=sc(5))
    d.ellipse(box(806, 774, 932, 798), fill=WHITE)
    # rolling pin resting diagonally in front of the bowl, dusted white
    d.line(pts([(724, 920), (948, 886)]), fill=(222, 182, 130), width=sc(34))
    d.line(pts([(690, 926), (728, 919)]), fill=WOOD_D, width=sc(15))
    d.line(pts([(944, 887), (984, 880)]), fill=WOOD_D, width=sc(15))
    d.line(pts([(760, 908), (910, 884)]), fill=WHITE, width=sc(9))

    # ============================ THE ROBOT ==============================
    cx = 512
    # legs + feet
    for fx in (438, 540):
        d.rounded_rectangle(box(fx, 812, fx + 46, 884), sc(16), fill=TEAL_D, outline=INK, width=sc(5))
        d.rounded_rectangle(box(fx - 18, 872, fx + 72, 912), sc(20), fill=RUST, outline=INK, width=sc(5))

    # arms raised overhead, routed OUTSIDE the head silhouette so the hoist
    # reads at a glance; hands are drawn later, in front of the board
    for sx, ex, hx in ((400, 306, 302), (624, 718, 722)):
        d.line(pts([(sx, 648), (ex, 512), (hx, 396)]), fill=TEAL, width=sc(54), joint="curve")
        d.ellipse(box(ex - 30, 482, ex + 30, 542), fill=TEAL_D, outline=INK, width=sc(5))

    # body
    d.rounded_rectangle(box(382, 588, 642, 848), sc(86), fill=TEAL, outline=INK, width=sc(6))
    d.rounded_rectangle(box(382, 588, 470, 848), sc(86), fill=(84, 162, 156))  # side light
    # apron, dusted with flour
    d.polygon(pts([(448, 616), (576, 616), (612, 838), (412, 838)]), fill=WHITE, outline=INK)
    d.line(pts([(448, 616), (512, 566), (576, 616)]), fill=WHITE, width=sc(20))  # neck strap
    d.rounded_rectangle(box(468, 736, 556, 812), sc(14), outline=(196, 182, 164), width=sc(5))
    d.line(pts([(412, 838), (612, 838)]), fill=(196, 182, 164), width=sc(6))
    rng = random.Random(11)
    for _ in range(26):  # flour smears on the apron
        x, y = rng.uniform(440, 590), rng.uniform(640, 826)
        r = rng.uniform(6, 20)
        d.ellipse(box(x - r, y - r * 0.55, x + r, y + r * 0.55), fill=(246, 238, 222))
    d.ellipse(box(486, 668, 538, 700), fill=(250, 244, 230))  # one proud handprint-ish smudge

    # head
    glow(img, cx, 452, 240, (255, 206, 110), 46)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box(364, 330, 660, 600), sc(104), fill=MINT, outline=INK, width=sc(6))
    d.rounded_rectangle(box(364, 330, 452, 600), sc(104), fill=(214, 240, 226))
    # ear knobs
    for ex in (332, 660):
        d.rounded_rectangle(box(ex, 438, ex + 34, 522), sc(14), fill=RUST, outline=INK, width=sc(5))
    # antenna sprouting from the right ear knob (the board hides the crown),
    # tilted like it lost the same fight with the flour bag
    d.line(pts([(690, 452), (792, 374)]), fill=INK, width=sc(9))
    glow(img, 804, 362, 62, (255, 190, 74), 120)
    d = ImageDraw.Draw(img)
    d.ellipse(box(780, 338, 828, 386), fill=AMBER, outline=INK, width=sc(5))
    d.ellipse(box(792, 348, 810, 366), fill=(255, 240, 200))
    # flour dusting: crown (peeking over the board line) + both cheeks
    for x, y, r in ((430, 344, 46), (512, 332, 58), (592, 348, 42),
                    (388, 420, 30), (636, 428, 28), (398, 540, 34), (628, 548, 30)):
        d.ellipse(box(x - r, y - r * 0.5, x + r, y + r * 0.5), fill=WHITE)

    # face screen
    d.rounded_rectangle(box(404, 384, 620, 562), sc(72), fill=SCREEN, outline=INK, width=sc(5))
    # flour smudge on the screen corner
    for x, y, r in ((428, 420, 30), (452, 404, 20), (416, 448, 18)):
        d.ellipse(box(x - r, y - r * 0.6, x + r, y + r * 0.6), fill=(238, 240, 234))
    # ONE glowing eye, squinting with pride: bright crescent under a lid
    glow(img, cx, 462, 120, (255, 190, 74), 130)
    d = ImageDraw.Draw(img)
    d.ellipse(box(cx - 76, 396, cx + 76, 530), fill=AMBER, outline=INK, width=sc(5))
    d.ellipse(box(cx - 26, 446, cx + 26, 510), fill=(120, 66, 20))       # pupil, low in the squint
    d.ellipse(box(cx - 16, 452, cx + 4, 472), fill=(255, 244, 210))      # sparkle
    # heavy proud lid: a curved sweep dipping lowest in the middle, so the
    # glowing eye reads as a smug crescent rather than a flat cap
    lid = [(cx - 82, 406)]
    for i in range(25):
        t = i / 24
        lid.append((cx - 82 + 164 * t, 406 + 36 * math.sin(math.pi * t)))
    lid += [(cx + 82, 384), (cx - 82, 384)]
    d.polygon(pts(lid), fill=SCREEN)
    lid_edge = [(cx - 82 + 164 * (i / 24), 406 + 36 * math.sin(math.pi * i / 24))
                for i in range(25)]
    d.line(pts(lid_edge), fill=INK, width=sc(9), joint="curve")
    # raised brow arc above the lid
    d.arc(box(cx - 84, 372, cx + 84, 478), 208, 332, fill=(255, 214, 140), width=sc(10))
    # small, extremely pleased smile
    d.arc(box(cx - 42, 496, cx + 42, 556), 18, 162, fill=(255, 214, 140), width=sc(9))
    # rosy cheeks on the screen
    for chx in (446, 578):
        d.ellipse(box(chx - 26, 500, chx + 26, 532), fill=(240, 140, 110))

    # --- the board + the lopsided loaf, hoisted high ----------------------
    d.rounded_rectangle(box(268, 330, 756, 362), sc(16), fill=WOOD, outline=INK, width=sc(5))
    d.line(pts([(292, 346), (732, 346)]), fill=WOOD_D, width=sc(4))
    # loaf body: a tall domed boule gone lopsided — crown leaning right,
    # right flank sagging down toward the board like it might slide off
    loaf = []
    for i in range(110):
        t = 2 * math.pi * i / 110
        x = 514 + 188 * math.cos(t) - 38 * math.sin(t)          # crown leans right
        sag = 44 * max(0.0, math.cos(t)) ** 2 if math.sin(t) > -0.2 else 0
        y = 222 + 122 * math.sin(t) + sag
        loaf.append((x, min(y, 344)))
    d.polygon(pts(loaf), fill=CRUST, outline=INK)
    inner = [(514 + (x - 514) * 0.87, 214 + (y - 222) * 0.84) for x, y in loaf]
    d.polygon(pts(inner), fill=(214, 146, 70))
    # shaded underside so the dome has weight (kept inside the loaf outline)
    d.arc(box(376, 150, 684, 372), 38, 142, fill=CRUST_D, width=sc(13))
    # scored slashes: curved cuts opening to pale crumb
    for sx, sy, ln in ((424, 188, 96), (522, 158, 110), (618, 192, 90)):
        cut = [(sx - ln / 2 + ln * (i / 16),
                sy + 20 * math.sin(math.pi * i / 16) - 10 * (i / 16))
               for i in range(17)]
        d.line(pts(cut), fill=CRUMB, width=sc(18), joint="curve")
        d.line(pts([(x, y + 9) for x, y in cut]), fill=CRUST_D, width=sc(4), joint="curve")
    # flour dusting on the crust
    rng = random.Random(23)
    for _ in range(30):
        x, y = rng.gauss(520, 120), rng.gauss(216, 52)
        r = rng.uniform(4, 15)
        d.ellipse(box(x - r, y - r * 0.5, x + r, y + r * 0.5), fill=(250, 240, 222))
    # a heroic drip of dough sliding off the right edge
    d.polygon(pts([(694, 278), (740, 296), (728, 368), (698, 336)]), fill=CRUST, outline=INK)
    d.ellipse(box(702, 350, 736, 388), fill=CRUST, outline=INK, width=sc(4))
    # hands gripping the board from the front, fingers curled over the top
    for hx in (302, 722):
        d.ellipse(box(hx - 36, 344, hx + 36, 414), fill=MINT, outline=INK, width=sc(5))
        for f in (-20, 0, 20):
            d.line(pts([(hx + f, 362), (hx + f, 330)]), fill=MINT, width=sc(18))
            d.ellipse(box(hx + f - 10, 318, hx + f + 10, 340), fill=MINT, outline=INK, width=sc(3))
        d.ellipse(box(hx - 22, 366, hx + 14, 392), fill=WHITE)  # floury palm

    # --- celebration sparkles + drifting flour motes ----------------------
    def sparkle(x, y, r, colour):
        d.polygon(pts([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                       (x + r * 0.28, y + r * 0.28), (x, y + r),
                       (x - r * 0.28, y + r * 0.28), (x - r, y),
                       (x - r * 0.28, y - r * 0.28)]), fill=colour)
    for x, y, r in ((268, 168, 26), (772, 140, 30), (716, 420, 20),
                    (300, 430, 18), (640, 84, 20), (392, 92, 16)):
        sparkle(x, y, r, (255, 206, 96))
    rng = random.Random(41)
    for _ in range(90):  # flour still hanging in the air
        x, y = rng.uniform(240, 800), rng.uniform(90, 760)
        r = rng.uniform(1.8, 4.6)
        d.ellipse(box(x - r, y - r, x + r, y + r), fill=(255, 250, 238))

    return img.convert("RGB").resize((W, H), Image.LANCZOS)


def main() -> None:
    img = draw_scene()
    out_dir = "/output" if os.path.isdir("/output") and os.access("/output", os.W_OK) \
        else os.path.join(os.getcwd(), "output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    img.save(path, format="PNG", optimize=True)
    print(f"Loaf Achieved: wrote {path} ({img.width}x{img.height}, "
          f"{os.path.getsize(path)} bytes)")


if __name__ == "__main__":
    main()
