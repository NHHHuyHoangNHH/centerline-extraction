"""
Medial-axis cleanup helpers used after thinning.

Zhang-Suen thinning can leave two adjacent tracks on thick diagonal strokes.
Those pixels often have degree >= 3 even though they are not real junctions,
which causes graph tracing to collapse an entire diagonal stroke into a huge
junction cluster. This module removes redundant double-track pixels only when
doing so preserves skeleton connectivity.
"""

from __future__ import annotations

from collections import deque

from skeleton import NEIGHBORS_8, Point, degree


def bfs_distance_transform(mask: set[Point], width: int, height: int) -> dict[Point, int]:
    """Return foreground distance to the nearest background pixel.

    The result is an integer 8-neighbor distance. Boundary foreground pixels get
    distance 1. Deeper interior pixels receive larger values. The cleanup step
    uses this to remove lower-distance skeleton pixels first, which biases the
    skeleton toward the middle of the stroke.
    """
    dist: dict[Point, int] = {}
    queue: deque[tuple[int, int, int]] = deque()

    for x, y in mask:
        if touches_background(x, y, mask, width, height):
            dist[(x, y)] = 1
            queue.append((x, y, 1))

    while queue:
        x, y, d = queue.popleft()
        for dx, dy in NEIGHBORS_8:
            nx, ny = x + dx, y + dy
            point = (nx, ny)
            if point in mask and point not in dist:
                dist[point] = d + 1
                queue.append((nx, ny, d + 1))

    return dist


def touches_background(x: int, y: int, mask: set[Point], width: int, height: int) -> bool:
    """Return whether a foreground pixel touches image background."""
    for dx, dy in NEIGHBORS_8:
        nx, ny = x + dx, y + dy
        if nx < 0 or nx >= width or ny < 0 or ny >= height or (nx, ny) not in mask:
            return True
    return False


def remove_double_tracks(
    skeleton: set[Point], distances: dict[Point, int], max_iterations: int = 10
) -> set[Point]:
    """Remove redundant high-degree pixels while preserving connectivity.

    Only pixels with degree >= 3 are considered, because double-track diagonals
    are the main source of false junctions. Candidates are processed from lower
    distance to higher distance so pixels closer to the foreground boundary are
    removed before more central pixels.
    """
    work = set(skeleton)
    for _ in range(max_iterations):
        candidates = sorted((distances.get(point, 0), point) for point in work if degree(point, work) >= 3)
        changed = False

        for _, point in candidates:
            if point not in work or degree(point, work) < 3:
                continue
            if is_simple_point(point, work):
                work.discard(point)
                changed = True

        if not changed:
            break

    return work


def is_simple_point(point: Point, skeleton: set[Point]) -> bool:
    """Return whether removing a pixel preserves local skeleton connectivity."""
    x, y = point
    neighbors = [
        (x + dx, y + dy)
        for dx, dy in NEIGHBORS_8
        if (x + dx, y + dy) in skeleton
    ]
    if len(neighbors) <= 1:
        return False

    test = skeleton - {point}
    visited = {neighbors[0]}
    queue = deque([neighbors[0]])

    while queue:
        cx, cy = queue.popleft()
        for dx, dy in NEIGHBORS_8:
            neighbor = (cx + dx, cy + dy)
            if neighbor in test and neighbor not in visited:
                visited.add(neighbor)
                queue.append(neighbor)

    return all(neighbor in visited for neighbor in neighbors)
