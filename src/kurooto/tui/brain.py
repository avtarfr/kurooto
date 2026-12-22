"""The being in a terminal: its brain as a turning cloud of braille dots, from the dashboard's own mesh (brain.bin, made
by tools/gen_tui_brain.py). As on the dashboard, nothing lights up for show: each spark is something Kurooto just did,
in the part of the brain that does that kind of work.

A turn is STEPS pictures, each worked out once for a size and kept, so a frame costs next to nothing afterwards. No
dependencies: rows() gives (text, colour) runs and the screen (app.py) draws them.
"""

from __future__ import annotations

import math
import struct
from importlib import resources

STEPS = 72  # pictures in a whole turn
SPARK_S = 7.0  # a spark fades over this long
# what each kind of work is called and its colour (as the dashboard's being.js PROC), and its place in the brain
WORK = {
    "think": ("AI requests", "#f2c46d", 0),
    "plan": ("plans, calendar", "#f0a77e", 6),
    "conscience": ("the gate", "#e98fa6", 1),
    "act": ("acting", "#d6a8e8", 7),
    "memory": ("notes, memory", "#a99bf0", 5),
    "speak": ("speaking", "#8fd3e8", 2),
    "hear": ("hearing you", "#7fe0c4", 5),
    "touch": ("touch, phone", "#9fe3a8", 3),
    "see": ("sight", "#c6e88f", 4),
    "feel": ("its body", "#f09090", 8),
}
STARTS = {  # an event's kind starts with -> the work it is
    "job_": "think", "arena_": "think", "ring_": "think", "thread": "think",
    "calendar_": "plan", "deadline_": "plan", "plan_": "plan", "schedule": "plan", "startby_": "plan",
    "mind_gate": "conscience", "calm_": "conscience", "permit": "conscience",
    "action": "act", "setting_": "act", "proposal": "act", "feature_": "act",
    "notes_": "memory", "gbrain_": "memory", "file_": "memory", "integrate_": "memory", "sorter_": "memory",
    "memory": "memory", "profile_": "memory", "book": "memory",
    "notif": "speak", "reminder_": "speak", "voice_said": "speak",
    "message_in": "hear", "call": "hear", "voice_": "hear",
    "phone_": "touch", "senses_": "touch", "lidsafe_": "touch",
    "face_": "see",
}  # fmt: skip


def work_of(kind: str) -> str:
    """Which work an event is; anything else is its body keeping itself going."""
    return next((w for start, w in STARTS.items() if kind.startswith(start)), "feel")


def load() -> list[tuple]:
    try:
        raw = resources.files("kurooto.tui").joinpath("brain.bin").read_bytes()
        n = struct.unpack("<I", raw[4:8])[0] if raw[:4] == b"KBT1" else 0
        return list(struct.iter_unpack("<6bB", raw[8 : 8 + n * 7]))
    except (OSError, ModuleNotFoundError, struct.error):
        return []


def _rgb(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def mix(a: str, b: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(_rgb(a), _rgb(b), strict=True))


DOT = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))  # braille's bit for a dot, by row then column


class Brain:
    def __init__(self, dark: str = "#26311f", light: str = "#a6c07a"):
        self.points = load()
        self.dark, self.light = dark, light
        self.size = (0, 0)
        self._turns: dict[int, list[list[tuple]]] = {}
        self.sparks: dict[str, float] = {}  # work -> when it last happened

    def spark(self, work: str, at: float) -> None:
        if work in WORK:
            self.sparks[work] = at

    def picture(self, step: int, w: int, h: int) -> list[list[tuple]]:
        """One view: rows of cells (character, how lit 0..1, region), or None where there's nothing."""
        if (w, h) != self.size:
            self.size, self._turns = (w, h), {}
        step %= STEPS
        if step in self._turns:
            return self._turns[step]
        yaw, tilt = step * 2 * math.pi / STEPS, 0.22
        cy, sy, ct, st = math.cos(yaw), math.sin(yaw), math.cos(tilt), math.sin(tilt)
        dw, dh = w * 2, h * 4
        s = min(dw / 182.0, dh / 150.0)  # the brain is about 170 long and 140 high; a dot is about square
        ox, oy = dw / 2, dh / 2 - 6 * s
        bits = [[0] * w for _ in range(h)]
        lit = [[0.0] * w for _ in range(h)]
        near = [[-999.0] * w for _ in range(h)]
        part = [[0] * w for _ in range(h)]
        for x, y, z, nx, ny, nz, region in self.points:
            nz1 = nz * cy - nx * sy
            facing = nz1 * ct + ny * st
            if facing <= 6:
                continue
            x1, z1 = x * cy + z * sy, z * cy - x * sy
            y2, z2 = y * ct - z1 * st, z1 * ct + y * st
            px, py = int(ox + x1 * s), int(oy - y2 * s)
            if not (0 <= px < dw and 0 <= py < dh):
                continue
            cx, cyy = px >> 1, py >> 2
            if z2 < near[cyy][cx] - 34:  # behind what's already there
                continue
            if z2 > near[cyy][cx] + 34:
                bits[cyy][cx], lit[cyy][cx] = 0, 0.0
            near[cyy][cx] = max(z2, near[cyy][cx])
            bits[cyy][cx] |= DOT[py & 3][px & 1]
            up = (ny * ct - nz1 * st) / 127
            light = 0.05 + 0.65 * facing / 127 + 0.4 * up
            if light > lit[cyy][cx]:
                lit[cyy][cx], part[cyy][cx] = light, region
        out = [
            [(chr(0x2800 + b), min(1.0, max(0.0, k)), r) if b else None for b, k, r in zip(*row, strict=True)]
            for row in zip(bits, lit, part, strict=True)
        ]
        self._turns[step] = out
        return out

    def rows(self, step: int, w: int, h: int, now: float) -> list[list[tuple[str, str]]]:
        """The picture as rows of (text, colour) runs, with what happened in the last seconds alight."""
        glow: dict[int, tuple[str, float]] = {}
        for work, at in self.sparks.items():
            left = 1 - (now - at) / SPARK_S
            _, colour, region = WORK[work]
            if left > 0 and left > glow.get(region, ("", 0.0))[1]:
                glow[region] = (colour, left)
        shades = [mix(self.dark, self.light, i / 8) for i in range(9)]
        out = []
        for row in self.picture(step, w, h):
            runs: list[list[str]] = []
            for cell in row:
                if cell is None:
                    ch, colour = " ", ""
                else:
                    ch, k, region = cell
                    colour = shades[round(k * 8)]
                    if region in glow:
                        c, left = glow[region]
                        colour = mix(colour, c, min(1.0, left * 1.3) * (0.45 + 0.55 * k))
                if runs and runs[-1][1] == colour:
                    runs[-1][0] += ch
                else:
                    runs.append([ch, colour])
            out.append([(t, c) for t, c in runs])
        return out
