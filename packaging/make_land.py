"""Rebuild local_meta_export/land.js. Usage: python packaging/make_land.py land-50m.json (from the npm package world-atlas)"""

import json
import sys
from pathlib import Path

topo = json.load(open(sys.argv[1]))
(sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
arcs = []
for arc in topo["arcs"]:
    x = y = 0
    points = []
    for dx, dy in arc:
        x, y = x + dx, y + dy
        points.append((x * sx + tx, y * sy + ty))
    arcs.append(points)


def rings(g):
    if g["type"] == "GeometryCollection":
        for x in g["geometries"]:
            yield from rings(x)
    else:
        for polygon in g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]:
            for ring in polygon:
                points = []
                for i in ring:
                    part = arcs[i] if i >= 0 else arcs[~i][::-1]
                    points += part[1:] if points else part
                yield points


def unrolled(points):
    """Follow a coast across the date line without jumping to the other side of the map."""
    out, shift = [points[0]], 0
    for (a, _), (b, lat) in zip(points, points[1:]):
        shift += -360 if b - a > 180 else 360 if a - b > 180 else 0
        out.append((b + shift, lat))
    if abs(out[-1][0] - out[0][0]) > 180:   # Antarctica goes all the way round, so close it at the pole
        out += [(out[-1][0], -90), (out[0][0], -90)]
    return out


result = []
for ring in rings(topo["objects"]["land"]):
    ring = unrolled(ring)
    west, east = min(x for x, _ in ring), max(x for x, _ in ring)
    copies = [0] + ([360] if west < -180.5 else []) + ([-360] if east > 180.5 else [])
    for move in copies:
        grid = []
        for x, y in ring:
            p = (round((x + move) * 20), round(y * 20))
            if not grid or p != grid[-1]:
                grid.append(p)
        if len(grid) >= 4:
            flat = [*grid[0]]
            for a, b in zip(grid, grid[1:]):
                flat += [b[0] - a[0], b[1] - a[1]]
            result.append(flat)
target = Path(__file__).parent.parent / "local_meta_export/land.js"
target.write_text("LAND(" + json.dumps(result, separators=(",", ":")) + ")", "utf-8")
print(len(result), "coastlines,", target.stat().st_size // 1024, "KB")
