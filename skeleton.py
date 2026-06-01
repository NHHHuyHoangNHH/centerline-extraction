"""
Binary skeletonization with Zhang-Suen thinning.

This module turns a filled foreground mask into a one-pixel-wide approximation
of its medial axis. Zhang-Suen removes boundary pixels in two alternating
passes while preserving connectivity. The implementation keeps an active set of
boundary candidates so it does not rescan every foreground pixel after each
deletion pass.

This baseline intentionally does not prune short spurs. Preserving the raw
skeleton makes it easier to inspect topology and avoids deleting real arrowhead
branches, loops, or small stroke features.
"""

from __future__ import annotations


Point = tuple[int, int]

NEIGHBORS_8 = (
    (0, -1),
    (1, -1),
    (1, 0),
    (1, 1),
    (0, 1),
    (-1, 1),
    (-1, 0),
    (-1, -1),
)


def transition_count(values: list[int]) -> int:
    """Count 0-to-1 transitions in a circular 8-neighbor sequence."""
    return sum(1 for i in range(8) if values[i] == 0 and values[(i + 1) % 8] == 1)


def zhang_suen_thinning(mask: set[Point], width: int, height: int) -> set[Point]:
    """Thin a binary mask to a one-pixel skeleton using Zhang-Suen thinning."""
    if not mask:
        return set()

    grid = bytearray(width * height)
    for x, y in mask:
        grid[y * width + x] = 1

    min_x = max(1, min(x for x, _ in mask) - 1)
    max_x = min(width - 2, max(x for x, _ in mask) + 1)
    min_y = max(1, min(y for _, y in mask) - 1)
    max_y = min(height - 2, max(y for _, y in mask) + 1)

    neighbor_offsets = (
        -width,
        -width + 1,
        1,
        width + 1,
        width,
        width - 1,
        -1,
        -width - 1,
    )

    def is_boundary(i: int) -> bool:
        return any(not grid[i + offset] for offset in neighbor_offsets)

    candidates = initial_boundary_candidates(grid, width, min_x, max_x, min_y, max_y, is_boundary)

    while candidates:
        removed_this_round = False
        for sub_iteration in (0, 1):
            to_remove = removable_pixels(grid, width, candidates, sub_iteration)
            if not to_remove:
                continue

            removed_this_round = True
            for i in to_remove:
                grid[i] = 0

            affected = set()
            for i in to_remove:
                for offset in (0, *neighbor_offsets):
                    ni = i + offset
                    if grid[ni] and is_boundary(ni):
                        affected.add(ni)

            candidates.difference_update(to_remove)
            candidates.update(affected)

        if not removed_this_round:
            break

    return grid_to_points(grid, width, min_x, max_x, min_y, max_y)


def initial_boundary_candidates(
    grid: bytearray,
    width: int,
    min_x: int,
    max_x: int,
    min_y: int,
    max_y: int,
    is_boundary,
) -> set[int]:
    """Collect foreground pixels that touch background."""
    candidates: set[int] = set()
    for y in range(min_y, max_y + 1):
        row = y * width
        for x in range(min_x, max_x + 1):
            i = row + x
            if grid[i] and is_boundary(i):
                candidates.add(i)
    return candidates


def removable_pixels(
    grid: bytearray, width: int, candidates: set[int], sub_iteration: int
) -> list[int]:
    """Return candidate pixels removable in one Zhang-Suen sub-iteration."""
    to_remove = []
    for i in candidates:
        if not grid[i]:
            continue

        p2 = grid[i - width]
        p3 = grid[i - width + 1]
        p4 = grid[i + 1]
        p5 = grid[i + width + 1]
        p6 = grid[i + width]
        p7 = grid[i + width - 1]
        p8 = grid[i - 1]
        p9 = grid[i - width - 1]
        p = [p2, p3, p4, p5, p6, p7, p8, p9]
        n = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9

        if n < 2 or n > 6:
            continue
        if transition_count(p) != 1:
            continue

        if sub_iteration == 0:
            if p2 * p4 * p6 != 0:
                continue
            if p4 * p6 * p8 != 0:
                continue
        else:
            if p2 * p4 * p8 != 0:
                continue
            if p2 * p6 * p8 != 0:
                continue

        to_remove.append(i)
    return to_remove


def grid_to_points(
    grid: bytearray, width: int, min_x: int, max_x: int, min_y: int, max_y: int
) -> set[Point]:
    """Convert a binary grid back into foreground point coordinates."""
    skeleton = set()
    for y in range(min_y, max_y + 1):
        row = y * width
        for x in range(min_x, max_x + 1):
            if grid[row + x]:
                skeleton.add((x, y))
    return skeleton


def degree(point: Point, pixels: set[Point]) -> int:
    """Return the 8-neighbor degree of a skeleton pixel."""
    x, y = point
    return sum((x + dx, y + dy) in pixels for dx, dy in NEIGHBORS_8)
