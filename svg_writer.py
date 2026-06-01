"""
SVG serialization helpers.

This module converts traced centerline paths into stroked SVG `<path>` elements.
Long polylines are written as cubic Bezier curves so curved icons do not look
like stair-stepped pixel traces. Sharp interior angles keep a zero tangent,
which preserves corners and junctions instead of rounding them away.

All geometry is assumed to already be in image coordinates, so the SVG viewBox
matches the source PNG dimensions.
"""

from __future__ import annotations

import math
from pathlib import Path


PointF = tuple[float, float]


def path_to_svg_d(points: list[PointF]) -> str:
    """Serialize one centerline path as SVG path data.

    Tiny paths are emitted as lines. Longer paths use a Catmull-Rom-to-Bezier
    conversion with tangent suppression at sharp points, giving smoother curves
    while keeping important pen-stroke corners intact.
    """
    first = points[0]
    parts = [f"M{first[0]:.2f} {first[1]:.2f}"]
    if len(points) < 4:
        parts.extend(f"L{x:.2f} {y:.2f}" for x, y in points[1:])
        return " ".join(parts)

    tangents = path_tangents(points)
    for index in range(len(points) - 1):
        start = points[index]
        end = points[index + 1]
        start_tangent = tangents[index]
        end_tangent = tangents[index + 1]

        if is_tiny_tangent(start_tangent) and is_tiny_tangent(end_tangent):
            parts.append(f"L{end[0]:.2f} {end[1]:.2f}")
            continue

        c1 = (start[0] + start_tangent[0] / 3.0, start[1] + start_tangent[1] / 3.0)
        c2 = (end[0] - end_tangent[0] / 3.0, end[1] - end_tangent[1] / 3.0)
        parts.append(
            "C"
            f"{c1[0]:.2f} {c1[1]:.2f} "
            f"{c2[0]:.2f} {c2[1]:.2f} "
            f"{end[0]:.2f} {end[1]:.2f}"
        )
    return " ".join(parts)


def path_tangents(points: list[PointF]) -> list[PointF]:
    """Return Bezier tangents for a centerline polyline."""
    tangents = []
    for index, point in enumerate(points):
        if is_sharp_point(points, index):
            tangents.append((0.0, 0.0))
            continue

        if index == 0:
            nxt = points[1]
            tangents.append((nxt[0] - point[0], nxt[1] - point[1]))
        elif index == len(points) - 1:
            prev = points[index - 1]
            tangents.append((point[0] - prev[0], point[1] - prev[1]))
        else:
            prev = points[index - 1]
            nxt = points[index + 1]
            tangents.append(((nxt[0] - prev[0]) * 0.5, (nxt[1] - prev[1]) * 0.5))
    return tangents


def is_sharp_point(points: list[PointF], index: int) -> bool:
    """Detect corners where smoothing should stop."""
    if index == 0 or index == len(points) - 1:
        return False

    prev = points[index - 1]
    cur = points[index]
    nxt = points[index + 1]
    ux, uy = cur[0] - prev[0], cur[1] - prev[1]
    vx, vy = nxt[0] - cur[0], nxt[1] - cur[1]
    u_len = math.hypot(ux, uy)
    v_len = math.hypot(vx, vy)
    if u_len == 0 or v_len == 0:
        return True

    cosine = max(-1.0, min(1.0, (ux * vx + uy * vy) / (u_len * v_len)))
    angle = math.degrees(math.acos(cosine))
    return angle < 120.0


def is_tiny_tangent(tangent: PointF) -> bool:
    """Return whether a tangent is too small to be useful."""
    return abs(tangent[0]) < 0.01 and abs(tangent[1]) < 0.01

def write_svg(
    path: Path,
    width: int,
    height: int,
    paths: list[list[PointF]],
    stroke_width: int,
) -> None:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
        '  <g id="centerline" stroke="#000000" fill="none" '
        f'stroke-width="{stroke_width}" stroke-linecap="round" stroke-linejoin="round">',
    ]
    for index, points in enumerate(paths, start=1):
        d = path_to_svg_d(points)
        lines.append(f'    <path id="path-{index}" d="{d}" />')
    lines.extend(["  </g>", "</svg>", ""])
    path.write_text("\n".join(lines), encoding="utf-8")
