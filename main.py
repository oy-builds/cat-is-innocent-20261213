#!/usr/bin/env python3
"""The Cat Is Innocent.

A serene, eyes-closed cat sits with its paws neatly together, acting
perfectly blameless -- while wearing the goldfish bowl on its head,
water, bubbles and one very unimpressed goldfish included.

Pure standard library. A small scanline rasterizer draws bold flat
shapes at 2x resolution, box-downsamples to 1024x1024 for clean
edges, and encodes the PNG by hand (zlib + struct). Fully
deterministic: same bytes on every run.
"""

import math
import os
import struct
import zlib

S = 2                # supersampling factor
W = H = 1024         # final size
CW, CH = W * S, H * S

# Palette -------------------------------------------------------------
CREAM = (247, 232, 195)
DISC = (244, 197, 140)
TEAL = (38, 140, 132)
TEAL_D = (29, 112, 106)
RUG = (232, 106, 90)
RUG_IN = (240, 139, 116)
SLATE = (61, 64, 91)
SLATE_D = (45, 48, 70)
SLATE_L = (84, 88, 118)
FUR_CREAM = (250, 243, 226)
PINK = (240, 140, 160)
NOSE = (224, 100, 130)
WATER = (86, 180, 225)
GLASS = (190, 235, 245)
GLASS_EDGE = (120, 205, 225)
FISH = (255, 122, 0)
FISH_D = (232, 92, 0)
WHITE = (255, 255, 255)
INK = (32, 34, 52)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def _span(self, y, x0, x1, color, alpha=255):
        """Fill one horizontal span (canvas coords), clipped."""
        if y < 0 or y >= CH:
            return
        x0 = max(0, x0)
        x1 = min(CW - 1, x1)
        if x1 < x0:
            return
        base = (y * CW + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            inv = 255 - alpha
            r, g, b = color
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = (r * alpha + px[i] * inv) // 255
                px[i + 1] = (g * alpha + px[i + 1] * inv) // 255
                px[i + 2] = (b * alpha + px[i + 2] * inv) // 255

    def rect(self, x, y, w, h, color):
        for yy in range(int(y * S), int((y + h) * S)):
            self._span(yy, int(x * S), int((x + w) * S) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self._span(yy, int(cx - dx), int(cx + dx), color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def ring(self, cx, cy, r, width, color, alpha=255,
             a0=0.0, a1=2 * math.pi):
        """Thick circular arc (angles in radians, y down)."""
        cx, cy, r, width = cx * S, cy * S, r * S, width * S
        ro, ri = r + width / 2, r - width / 2
        for yy in range(int(cy - ro), int(cy + ro) + 1):
            dy = yy - cy
            if abs(dy) >= ro:
                continue
            dxo = math.sqrt(ro * ro - dy * dy)
            dxi = math.sqrt(ri * ri - dy * dy) if abs(dy) < ri else 0.0
            for x0, x1 in ((cx - dxo, cx - dxi), (cx + dxi, cx + dxo)):
                # angle filter, sampled per span end/midpoint
                for xx in range(int(x0), int(x1) + 1):
                    ang = math.atan2(dy, xx - cx) % (2 * math.pi)
                    lo, hi = a0 % (2 * math.pi), a1 % (2 * math.pi)
                    inside = (lo <= ang <= hi) if lo <= hi else \
                        (ang >= lo or ang <= hi)
                    if inside:
                        self._span(yy, xx, xx, color, alpha)

    def polygon(self, pts, color, alpha=255):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i]), int(nodes[i + 1]),
                           color, alpha)

    def capsule(self, x1, y1, x2, y2, width, color, alpha=255):
        """Thick line segment with round caps."""
        x1, y1, x2, y2 = x1 * S, y1 * S, x2 * S, y2 * S
        r = width * S / 2
        dx, dy = x2 - x1, y2 - y1
        length2 = dx * dx + dy * dy or 1.0
        for yy in range(int(min(y1, y2) - r), int(max(y1, y2) + r) + 1):
            for xx in range(int(min(x1, x2) - r),
                            int(max(x1, x2) + r) + 1):
                t = max(0.0, min(1.0,
                                 ((xx - x1) * dx + (yy - y1) * dy) / length2))
                ddx, ddy = xx - (x1 + t * dx), yy - (y1 + t * dy)
                if ddx * ddx + ddy * ddy <= r * r:
                    self._span(yy, xx, xx, color, alpha)

    def curve(self, pts, width, color, alpha=255):
        for i in range(len(pts) - 1):
            self.capsule(pts[i][0], pts[i][1], pts[i + 1][0],
                         pts[i + 1][1], width, color, alpha)

    def water_in_bowl(self, cx, cy, r, level):
        """Translucent water clipped to the bowl, wavy surface."""
        cx, cy, r = cx * S, cy * S, r * S
        for yy in range(int(cy - r), int(cy + r) + 1):
            dy = yy - cy
            if abs(dy) >= r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            x0, x1 = int(cx - dx), int(cx + dx)
            # per-column wave test only near the surface band
            wave_top = (level - 14) * S
            if yy > (level + 14) * S:
                self._span(yy, x0, x1, WATER, alpha=88)
            elif yy >= wave_top:
                for xx in range(x0, x1 + 1):
                    surf = (level + 10 * math.sin(xx / S / 55.0)) * S
                    if yy >= surf:
                        self._span(yy, xx, xx, WATER, alpha=88)


def draw():
    c = Canvas()

    # Room: cream wall, coral sun disc, teal floor, rug.
    c.rect(0, 0, W, H, CREAM)
    c.circle(512, 440, 372, DISC)
    c.rect(0, 768, W, H - 768, TEAL)
    c.rect(0, 756, W, 12, TEAL_D)
    c.ellipse(512, 902, 392, 92, RUG)
    c.ellipse(512, 902, 318, 68, RUG_IN)

    # Sitting body: haunches, pear body, cream chest.
    c.ellipse(330, 845, 118, 105, SLATE)
    c.ellipse(694, 845, 118, 105, SLATE)
    c.ellipse(512, 712, 232, 238, SLATE)
    c.ellipse(512, 762, 124, 148, FUR_CREAM)

    # Front legs straight down, paws neatly together: pure innocence.
    c.polygon([(448, 640), (502, 640), (502, 892), (448, 892)], SLATE)
    c.polygon([(522, 640), (576, 640), (576, 892), (522, 892)], SLATE)
    c.ellipse(475, 900, 52, 32, FUR_CREAM)
    c.ellipse(549, 900, 52, 32, FUR_CREAM)
    for x in (458, 475, 492, 532, 549, 566):
        c.capsule(x, 884, x, 902, 5, SLATE_L)

    # Tail curled primly around the front paws, tip tucked in.
    tail = [(716, 838), (806, 884), (792, 940), (682, 962),
            (588, 950), (540, 928)]
    c.curve(tail, 58, SLATE_D)                 # outline against the haunch
    c.curve(tail, 46, SLATE_L)
    for p in [(786, 902), (742, 944), (648, 958)]:
        c.circle(p[0], p[1], 13, SLATE)
    c.circle(540, 928, 25, FUR_CREAM)          # tail tip

    # Ears (inside the bowl, tips in the air pocket).
    c.polygon([(372, 300), (404, 158), (502, 238)], SLATE)
    c.polygon([(652, 300), (620, 158), (522, 238)], SLATE)
    c.polygon([(400, 272), (420, 196), (472, 240)], PINK)
    c.polygon([(624, 272), (604, 196), (552, 240)], PINK)

    # Head.
    c.circle(512, 392, 178, SLATE)
    for x in (468, 512, 556):                  # forehead stripes
        c.capsule(x, 238, x, 282, 13, SLATE_D)
    c.ellipse(512, 468, 98, 68, FUR_CREAM)     # muzzle

    # Serene closed eyes, tiny nose, smug little mouth.
    c.ring(428, 372, 34, 11, INK, a0=0.15 * math.pi, a1=0.85 * math.pi)
    c.ring(596, 372, 34, 11, INK, a0=0.15 * math.pi, a1=0.85 * math.pi)
    c.ellipse(512, 448, 20, 14, NOSE)
    c.ring(488, 458, 24, 8, INK, a0=0.1 * math.pi, a1=0.75 * math.pi)
    c.ring(536, 458, 24, 8, INK, a0=0.25 * math.pi, a1=0.9 * math.pi)
    # Whiskers.
    for dy, tilt in ((-16, -26), (2, 0), (20, 26)):
        c.capsule(432, 462 + dy, 322, 462 + dy + tilt, 6, WHITE)
        c.capsule(592, 462 + dy, 702, 462 + dy + tilt, 6, WHITE)
    # The evidence: water, then the goldfish, then the glass.
    c.water_in_bowl(512, 368, 248, level=262)
    # Blush over the water tint: butter wouldn't melt.
    c.ellipse(392, 452, 30, 17, PINK, alpha=140)
    c.ellipse(632, 452, 30, 17, PINK, alpha=140)
    # Goldfish swimming past the cat's cheek, staring at the viewer.
    c.polygon([(684, 338), (754, 288), (738, 338), (754, 388)], FISH_D)  # forked tail
    c.ellipse(632, 338, 76, 46, FISH)
    c.polygon([(620, 300), (656, 268), (668, 306)], FISH_D)   # fin
    c.circle(588, 326, 15, WHITE)
    c.circle(584, 326, 8, INK)
    c.circle(581, 322, 3, WHITE)
    c.ring(566, 352, 10, 5, FISH_D, a0=0.6 * math.pi, a1=1.5 * math.pi)
    c.ring(618, 338, 30, 6, FISH_D, a0=0.65 * math.pi, a1=1.35 * math.pi)
    # Bubbles.
    for bx, by, br in [(352, 300, 13), (330, 248, 9), (372, 212, 7),
                       (688, 452, 10), (716, 402, 7)]:
        c.circle(bx, by, br, WHITE, alpha=110)
        c.ring(bx, by, br, 3, WHITE, alpha=170)
    # Glass dome + rim + highlight.
    c.circle(512, 368, 248, GLASS, alpha=34)
    c.ring(512, 368, 248, 15, (92, 192, 216), alpha=245)
    c.ring(512, 368, 214, 17, WHITE, alpha=150,
           a0=1.08 * math.pi, a1=1.42 * math.pi)
    c.ellipse(512, 612, 168, 34, (92, 192, 216), alpha=215)
    c.ellipse(512, 606, 168, 34, GLASS, alpha=165)
    c.ellipse(512, 602, 142, 25, WATER, alpha=115)

    # A few drips escaping onto the rug.
    for dx, dy in [(322, 676), (702, 676)]:
        c.polygon([(dx, dy - 26), (dx - 13, dy + 8), (dx + 13, dy + 8)],
                  WATER)
        c.circle(dx, dy + 8, 13, WATER)
    c.ellipse(212, 938, 48, 11, WATER, alpha=130)
    c.ellipse(838, 918, 42, 10, WATER, alpha=130)

    return c


def downsample(c):
    """Box-average the 2x canvas down to 1024x1024 RGB bytes."""
    src, out = c.px, bytearray(W * H * 3)
    row = CW * 3
    for y in range(H):
        a = (2 * y) * row
        b = a + row
        o = y * W * 3
        for x in range(W):
            i = x * 6
            j = o + x * 3
            out[j] = (src[a + i] + src[a + i + 3] +
                      src[b + i] + src[b + i + 3]) >> 2
            out[j + 1] = (src[a + i + 1] + src[a + i + 4] +
                          src[b + i + 1] + src[b + i + 4]) >> 2
            out[j + 2] = (src[a + i + 2] + src[a + i + 5] +
                          src[b + i + 2] + src[b + i + 5]) >> 2
    return bytes(out)


def encode_png(rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)                       # filter: none
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    png = encode_png(downsample(draw()))
    os.makedirs("/output", exist_ok=True)
    with open("/output/entry.png", "wb") as f:
        f.write(png)
    print(f"wrote /output/entry.png ({len(png)} bytes)")


if __name__ == "__main__":
    main()
