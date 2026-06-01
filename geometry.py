"""
Geometry helpers for the thinning-only centerline pipeline.

The graph tracer emits dense pixel polylines. This module keeps only the small
post-processing operations needed by the current baseline:

- Ramer-Douglas-Peucker simplification to reduce SVG point count.
- Path length measurement for filtering degenerate paths.
- A simple local-radius stroke-width estimate when no fixed width is supplied.
"""

from __future__ import annotations

import math


PointF = tuple[float, float]


def perpendicular_distance(point: PointF, start: PointF, end: PointF) -> float:
    """Return the shortest distance from a point to a line segment's line."""
    px, py = point
    x1, y1 = start
    x2, y2 = end
    dx = x2 - x1
    dy = y2 - y1
    if dx == 0 and dy == 0:
        return math.hypot(px - x1, py - y1)
    return abs(dy * px - dx * py + x2 * y1 - y2 * x1) / math.hypot(dx, dy)


def simplify_path(points: list[PointF], epsilon: float) -> list[PointF]:
    """Simplify a polyline with Ramer-Douglas-Peucker."""
    if len(points) <= 2:
        return points

    max_distance = -1.0
    split_index = 0
    for i in range(1, len(points) - 1):
        distance = perpendicular_distance(points[i], points[0], points[-1])
        if distance > max_distance:
            max_distance = distance
            split_index = i

    if max_distance <= epsilon:
        return [points[0], points[-1]]

    left = simplify_path(points[: split_index + 1], epsilon)
    right = simplify_path(points[split_index:], epsilon)
    return left[:-1] + right


def path_length(path: list[PointF]) -> float:
    """Return the total Euclidean length of a polyline."""
    total = 0.0
    for index in range(1, len(path)):
        prev = path[index - 1]
        cur = path[index]
        total += math.hypot(cur[0] - prev[0], cur[1] - prev[1])
    return total


def estimate_stroke_width(mask: set[tuple[int, int]], skeleton: set[tuple[int, int]]) -> int:
    """Estimate a presentable SVG stroke width from local skeleton radii."""
    if not skeleton:
        return 45

    sample = list(skeleton)
    step = max(1, len(sample) // 600)
    radii = []
    directions = (
        (1, 0),
        (-1, 0),
        (0, 1),
        (0, -1),
        (1, 1),
        (-1, -1),
        (1, -1),
        (-1, 1),
    )

    for x, y in sample[::step]:
        best = 999
        for dx, dy in directions:
            dist = 0
            cx, cy = x, y
            while (cx, cy) in mask and dist < 120:
                cx += dx
                cy += dy
                dist += 1
            best = min(best, dist)
        if 5 <= best < 120:
            radii.append(best)

    if not radii:
        return 45
    radii.sort()
    return max(12, min(90, int(round(radii[len(radii) // 2] * 2))))
