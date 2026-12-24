"""The being's eyes in a terminal, in ASCII (0.16.5): one big eye with a slit pupil and ten small ones in a ring round
it, going slowly round, as on the dashboard and the site. They look at your mouse, or at the line you're typing on; the
big one blinks; all are shut while Kurooto sleeps or your focus time is on.

Each small eye is one kind of Kurooto's work (brain.py WORK) and lights up in that work's colour when Kurooto does it,
so nothing here moves to pretend: the words under the eye say what the light is.

rows() gives (text, colour) runs like Brain.rows(), and the screen (app.py) draws either. No dependencies.
"""

from __future__ import annotations

import math
import random

from kurooto.tui.brain import SPARK_S, WORK, mix

WHITE = " .,:;+*oO#@"  # from dark to bright: the ball of the eye
SMALL = {  # a small eye, 7 by 3: looking left, at you, right; and shut, with its lashes
    -1: (" .---. ", "<(|)  >", " '---' "),
    0: (" .---. ", "< (|) >", " '---' "),
    1: (" .---. ", "<  (|)>", " '---' "),
    "shut": ("       ", "'-...-'", " ' ' ' "),
}
CHANCE = random.Random()  # noqa: S311 (where it looks and when it blinks, nothing secret)
LONG = 2.05  # a character is about twice as high as it's wide


class Eyes:
    def __init__(self, dark: str = "#26311f", light: str = "#dad3c8", iris: str = "#a6c07a", back: str = "#0b0f0a"):
        self.colours(dark, light, iris, back)
        self.sparks: dict[str, float] = {}  # work -> when it last happened
        self.gx = self.gy = 0.0  # where it looks, -1..1 each way
        self.tx = self.ty = 0.0  # where it's about to
        self.open, self.want = 0.0, 1.0  # the lids: 0 shut, 1 open
        self.wide = self.want_wide = 0.24  # how wide the slit is: wider while it thinks
        self.born = 0.0  # when it was first drawn: the small eyes wake one after another
        self.turn = 0.6  # how far round the rings are
        self.blink_at, self.next_blink, self.next_look = -9.0, 0.0, 0.0
        self.last = 0.0
        self.key: tuple = ()

    def colours(self, dark: str, light: str, iris: str, back: str) -> None:
        self.dark, self.light, self.iris, self.back = dark, light, iris, back
        self.key = ()

    def spark(self, work: str, at: float) -> None:
        if work in WORK:
            self.sparks[work] = at

    def look(self, x: float, y: float) -> None:
        self.tx, self.ty = max(-1.0, min(1.0, x)), max(-1.0, min(1.0, y))

    def step(self, now: float, moving: bool = True, idle: bool = False) -> bool:
        """Move on to now. True when there's something new to draw."""
        dt = min(0.5, max(0.0, now - self.last)) if self.last else 0.1
        self.last = now
        self.born = self.born or now
        self.wide += (self.want_wide - self.wide) * min(1.0, dt * 2.5 if moving else 1.0)
        if not moving:  # still: open or shut, straight ahead
            self.open, self.gx, self.gy, self.blink_at = self.want, self.tx, self.ty, -9.0
        else:
            if idle and now > self.next_look:  # nothing to follow: it looks about, mostly at you
                self.next_look = now + CHANCE.uniform(1.5, 5.0)
                home = CHANCE.random() < 0.6
                self.look(0 if home else CHANCE.uniform(-0.9, 0.9), 0 if home else CHANCE.uniform(-0.6, 0.6))
            if now > self.next_blink:
                self.blink_at, self.next_blink = now, now + CHANCE.uniform(3.0, 9.0)
            k = min(1.0, dt * 9)  # quick, as eyes are
            self.gx += (self.tx - self.gx) * k
            self.gy += (self.ty - self.gy) * k
            self.open += max(-dt * 5, min(dt * 2.2, self.want - self.open))
            self.turn += dt * 0.05
        key = (
            *(round(self.gx * 12), round(self.gy * 8), round(self.lids(now) * 8)),
            *(round(self.wide * 20), round(self.turn * 24)),
            int(min(3.0, now - self.born) * 8),
            tuple(sorted((w, int((now - at) * 2)) for w, at in self.sparks.items() if now - at < SPARK_S + 1)),
        )  # fmt: skip
        if key == self.key:
            return False
        self.key = key
        return True

    def lids(self, now: float) -> float:
        shut = max(0.0, 1 - abs(now - self.blink_at - 0.12) / 0.14)
        return max(0.0, self.open * (1 - shut))

    # -------------------------------------------------------------------------------------------------- drawing
    def rows(self, w: int, h: int, now: float) -> list[list[tuple[str, str]]]:
        grid: list[list[tuple[str, str] | None]] = [[None] * w for _ in range(h)]
        cx, cy = (w - 1) / 2, (h - 1) / 2
        r = min(cy - 2.8, (w / 2 - 8) / LONG)  # the big eye, in rows: the ring needs the rest
        r = max(r, min(cy, w / 2 / LONG) * 0.5, 0.5)
        line, small = self.ring(w, h, cx, cy, r, now)
        for x, y, cell in line:
            grid[y][x] = cell
        self.ball(grid, w, h, cx, cy, r, now)
        for x, y, cell in small:
            grid[y][x] = cell
        out = []
        for line in grid:
            runs: list[list[str]] = []
            for cell in line:
                ch, colour = cell or (" ", "")
                if runs and (runs[-1][1] == colour or ch == " "):
                    runs[-1][0] += ch
                else:
                    runs.append([ch, colour])
            out.append([(t, c) for t, c in runs])
        return out

    def ball(self, grid, w: int, h: int, cx: float, cy: float, r: float, now: float) -> None:
        lids = self.lids(now)
        ix, iy, ir = self.gx * r * 0.42, self.gy * r * 0.34, r * 0.6  # the iris: where it is and how big
        for y in range(max(0, int(cy - r - 1)), min(h, int(cy + r + 2))):
            for x in range(max(0, int(cx - r * LONG - 1)), min(w, int(cx + r * LONG + 2))):
                dx, dy = (x - cx) / LONG, y - cy
                d = math.hypot(dx, dy) / r
                if d > 1.0:
                    continue
                edge = 1 - (dx / r) ** 2
                top, low = -r * lids * math.sqrt(max(0.0, edge)) * 0.98, r * lids * math.sqrt(max(0.0, edge)) * 0.9
                if not top <= dy <= low:  # the lid's skin, creased along its curve
                    seam = min(abs(dy - top), abs(dy - low)) < 0.6
                    ch = "=" if seam and lids > 0.05 else "~" if seam else "-" if (y + x // 3) % 3 == 0 else "."
                    k = 0.75 if seam else 0.34 * (1 - d * d) + 0.12
                    grid[y][x] = (ch, mix(self.dark, self.light, k))
                    continue
                ex, ey = dx - ix, dy - iy
                e = math.hypot(ex, ey) / ir
                if abs(ex) / (ir * self.wide) + abs(ey) / (ir * 0.92) < 1:  # the slit: nothing at all
                    grid[y][x] = (" ", "")
                elif e < 1:
                    a = math.atan2(ey, ex)
                    way = "-\\|/"[round(a / (math.pi / 4)) % 4]  # the iris's threads run out from the slit
                    k = 0.95 - 0.55 * e + 0.16 * math.sin(a * 23)
                    ch = "#" if e > 0.9 else way
                    grid[y][x] = (ch, mix(self.dark, self.iris, k if e <= 0.9 else 0.3))
                else:
                    light = 1.02 - 0.62 * d**3 - 0.24 * (dx + dy) / r
                    light -= 0.3 * max(0.0, 1.16 - e) / 0.16  # the shadow round the iris
                    ch = WHITE[max(1, min(len(WHITE) - 1, round(light * (len(WHITE) - 1))))]
                    grid[y][x] = (ch, mix(self.dark, self.light, max(0.2, min(1.0, light))))

    def ring(self, w: int, h: int, cx: float, cy: float, r: float, now: float) -> tuple[list, list]:
        """The ring round the big eye and the ten small eyes on it, evenly apart: none covers another or the big one."""
        tall = 3 if h >= 12 and w >= 40 else 1  # no room for lids: only the iris and the slit
        a, b = cx - 3, cy - (tall - 1) / 2
        spots, far = [], [0.0]  # all the way round, and how far along each spot is, counted in small eyes
        for i in range(361):
            spots.append((cx + a * math.cos(math.radians(i)), cy + b * math.sin(math.radians(i))))
            if i:
                (x0, y0), (x1, y1) = spots[-2:]
                far.append(far[-1] + math.hypot((x1 - x0) / 7.5, (y1 - y0) / tall))
        line, seen = [], set()
        for x, y in spots:
            xi, yi = round(x), round(y)
            if 0 <= xi < w and 0 <= yi < h and (xi, yi) not in seen:
                seen.add((xi, yi))
                ch = "." if y - yi > 0.18 else "'" if y - yi < -0.18 else "-"
                line.append((xi, yi, (ch, mix(self.dark, self.light, 0.25))))
        cells, look = [], max(-1, min(1, round(self.gx * 1.3)))
        for i, (name, (_, colour, _)) in enumerate(WORK.items()):
            at = (self.turn / 9 + i / len(WORK)) % 1 * far[-1]
            x, y = spots[next(n for n, d in enumerate(far) if d >= at)]
            left = 1 - (now - self.sparks.get(name, -99.0)) / SPARK_S
            shut = left <= 0 and (self.open < 0.35 or now - self.born < 0.5 + 0.22 * (i * 7 % 10))
            shape = SMALL["shut" if shut else look]
            for dy, chars in enumerate(shape if tall == 3 else shape[1:2]):
                for dx, ch in enumerate(chars):
                    xi, yi = round(x) - 3 + dx, round(y) - tall // 2 + dy
                    if not (0 <= xi < w and 0 <= yi < h):
                        continue
                    if ch == " ":  # the ring stops short of it
                        line.append((xi, yi, (" ", "")))
                        continue
                    c = self.iris if ch in "()" else mix(self.dark, self.light, 0.95 if ch == "|" else 0.6)
                    if left > 0:  # it's doing this now
                        ch, c = ch.replace("|", "O"), mix(c, colour, min(1.0, left * 1.6))
                    cells.append((xi, yi, (ch, c)))
        return line, cells
