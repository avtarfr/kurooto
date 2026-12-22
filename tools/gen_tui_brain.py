"""Make the terminal screen's brain (0.14.0, src/kurooto/tui/brain.py) from the dashboard's anatomy.bin: a few thousand
points of its surface, taken from the crowns of the folds, so the grooves between them stay dark and it reads as a brain
in braille dots.

Run once by hand; the result is checked in at src/kurooto/tui/brain.bin (nothing runs this):

    uv run --no-project --with numpy --with scipy python tools/gen_tui_brain.py

File: b"KBT1", a uint32 count, then per point int8 x, y, z (1 = 1/100 of 100 mm), int8 normal x, y, z (127 = 1), uint8
region (gen_body_meshes.py REGIONS).
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parents[1] / "src" / "kurooto"
MESHES = {"grey": 24000, "cerebellum": 4000, "brainstem": 900}  # points from each


def meshes() -> dict:
    raw = (HERE / "web" / "static" / "body" / "anatomy.bin").read_bytes()
    n = struct.unpack("<I", raw[4:8])[0]
    head, base, out = json.loads(raw[8 : 8 + n]), 8 + n, {}
    for m in head["meshes"]:
        at, v, t = base + m["off"], m["verts"], m["tris"]
        pos = np.frombuffer(raw, "<i2", v * 3, at).reshape(-1, 3) * m["scale"]
        at += v * 6
        tri = np.frombuffer(raw, "<u4", t * 3, at).reshape(-1, 3)
        out[m["name"]] = (pos, tri, np.frombuffer(raw, "u1", v, at + t * 12))
    return out


def points(pos, tri, region, count: int, sharp: float) -> bytes:
    face = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    norm = np.zeros_like(pos)
    for i in range(3):
        np.add.at(norm, tri[:, i], face)
    norm /= np.linalg.norm(norm, axis=1, keepdims=True) + 1e-12
    if ((pos - pos.mean(0)) * norm).sum(1).mean() < 0:
        norm = -norm
    tree = cKDTree(pos)
    rng = np.random.default_rng(14)
    pick = rng.permutation(len(pos))[: count * 9]
    near = tree.query(pos[pick], k=160)[1]
    crown = ((pos[pick] - pos[near].mean(1)) * norm[pick]).sum(1)  # above its neighbourhood: a fold's crown
    pick = pick[crown > np.quantile(crown, sharp)]
    kept, taken = [], cKDTree(pos[pick])
    gone = np.zeros(len(pick), bool)
    gap = np.sqrt(np.linalg.norm(face, axis=1).sum() / 2 / count) * 0.2
    for i in range(len(pick)):  # evenly spread
        if not gone[i]:
            kept.append(pick[i])
            gone[taken.query_ball_point(pos[pick[i]], gap)] = True
    kept = np.array(kept[:count])
    p = np.clip(np.round(pos[kept] * 100), -127, 127).astype("i1")
    q = np.round(norm[kept] * 127).astype("i1")
    return b"".join(p[i].tobytes() + q[i].tobytes() + bytes([region[kept[i]]]) for i in range(len(kept)))


def main() -> None:
    all_, body = meshes(), b""
    for name, count in MESHES.items():
        body += points(*all_[name], count, 0.0 if name == "brainstem" else 0.8)
    out = HERE / "tui" / "brain.bin"
    out.write_bytes(b"KBT1" + struct.pack("<I", len(body) // 7) + body)
    print(out, len(body) // 7, "points", out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
