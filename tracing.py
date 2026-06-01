"""
Trace one-pixel skeletons into SVG-ready graph paths.

The thinning step produces pixels, but SVG wants vector paths. This module
interprets skeleton pixels as an 8-connected graph:

- endpoints and junction clusters are graph nodes,
- chains of degree-2 pixels are path segments,
- adjacent junction pixels are collapsed to one centroid for cleaner joins.

The result is a list of polylines that can be simplified and serialized as SVG
`<path>` elements.
"""

from __future__ import annotations

from collections import deque

from skeleton import NEIGHBORS_8, Point, degree


PointF = tuple[float, float]


def collect_junction_clusters(
    skeleton: set[Point], degrees: dict[Point, int], merge_distance: int = 24
) -> tuple[dict[Point, int], dict[int, PointF]]:
    junctions = {p for p, d in degrees.items() if d >= 3}
    point_to_cluster: dict[Point, int] = {}
    cluster_centers: dict[int, PointF] = {}
    cluster_id = 0
    merge_distance_sq = merge_distance * merge_distance

    while junctions:
        start = junctions.pop()
        queue = deque([start])
        points = [start]
        point_to_cluster[start] = cluster_id

        while queue:
            x, y = queue.popleft()
            nearby = [
                point
                for point in junctions
                if (point[0] - x) ** 2 + (point[1] - y) ** 2 <= merge_distance_sq
            ]
            for point in nearby:
                junctions.remove(point)
                point_to_cluster[point] = cluster_id
                points.append(point)
                queue.append(point)

        cx = sum(x for x, _ in points) / len(points)
        cy = sum(y for _, y in points) / len(points)
        cluster_centers[cluster_id] = (cx, cy)
        cluster_id += 1

    return point_to_cluster, cluster_centers


def trace_skeleton(skeleton: set[Point]) -> list[list[PointF]]:
    if not skeleton:
        return []

    degrees = {p: degree(p, skeleton) for p in skeleton}
    junction_map, junction_centers = collect_junction_clusters(skeleton, degrees)
    endpoints = {p for p, d in degrees.items() if d <= 1}
    key_points = set(junction_map) | endpoints

    if not key_points:
        return trace_closed_paths(skeleton)

    paths, _ = trace_open_paths(skeleton, key_points, junction_map, junction_centers)
    for component in connected_components(skeleton):
        if component.isdisjoint(key_points):
            paths.extend(trace_closed_paths(component))
    return paths


def trace_open_paths(
    skeleton: set[Point],
    key_points: set[Point],
    junction_map: dict[Point, int],
    junction_centers: dict[int, PointF],
) -> tuple[list[list[PointF]], set[frozenset[Point]]]:
    def key_center(p: Point) -> PointF:
        if p in junction_map:
            return junction_centers[junction_map[p]]
        return (float(p[0]), float(p[1]))

    def same_key(a: Point, b: Point) -> bool:
        return a in junction_map and b in junction_map and junction_map[a] == junction_map[b]

    paths: list[list[PointF]] = []
    visited_edges: set[frozenset[Point]] = set()
    starts = list(key_points) if key_points else list(skeleton)

    for start in starts:
        sx, sy = start
        for dx, dy in NEIGHBORS_8:
            nxt = (sx + dx, sy + dy)
            if nxt not in skeleton or same_key(start, nxt):
                continue

            edge = frozenset((start, nxt))
            if edge in visited_edges:
                continue

            path, new_edges = walk_until_key(start, nxt, skeleton, key_points, key_center)
            visited_edges.update(new_edges)
            if len(path) >= 2 and path[0] != path[-1]:
                paths.append(path)

    return paths, visited_edges


def connected_components(skeleton: set[Point]) -> list[set[Point]]:
    """Split skeleton pixels into 8-connected components."""
    remaining = set(skeleton)
    components = []
    while remaining:
        start = remaining.pop()
        component = {start}
        stack = [start]
        while stack:
            x, y = stack.pop()
            for dx, dy in NEIGHBORS_8:
                nxt = (x + dx, y + dy)
                if nxt in remaining:
                    remaining.remove(nxt)
                    component.add(nxt)
                    stack.append(nxt)
        components.append(component)
    return components


def walk_until_key(
    start: Point,
    nxt: Point,
    skeleton: set[Point],
    key_points: set[Point],
    key_center,
) -> tuple[list[PointF], set[frozenset[Point]]]:
    path = [key_center(start)]
    prev = start
    cur = nxt
    visited_edges = {frozenset((start, nxt))}

    while True:
        if cur in key_points:
            path.append(key_center(cur))
            break

        path.append((float(cur[0]), float(cur[1])))
        candidates = next_skeleton_points(cur, prev, skeleton)
        if not candidates:
            break

        next_point = candidates[0]
        visited_edges.add(frozenset((cur, next_point)))
        prev, cur = cur, next_point

    return path, visited_edges


def trace_closed_paths(skeleton: set[Point]) -> list[list[PointF]]:
    paths: list[list[PointF]] = []
    visited_edges: set[frozenset[Point]] = set()
    for start in skeleton:
        sx, sy = start
        for dx, dy in NEIGHBORS_8:
            nxt = (sx + dx, sy + dy)
            edge = frozenset((start, nxt))
            if nxt not in skeleton or edge in visited_edges:
                continue

            path = [(float(start[0]), float(start[1]))]
            prev = start
            cur = nxt
            visited_edges.add(edge)

            while cur != start:
                path.append((float(cur[0]), float(cur[1])))
                candidates = next_skeleton_points(cur, prev, skeleton)
                if not candidates:
                    break
                next_point = candidates[0]
                visited_edges.add(frozenset((cur, next_point)))
                prev, cur = cur, next_point

            if len(path) >= 3:
                paths.append(path)

    return paths


def next_skeleton_points(cur: Point, prev: Point, skeleton: set[Point]) -> list[Point]:
    cx, cy = cur
    return [
        (cx + dx, cy + dy)
        for dx, dy in NEIGHBORS_8
        if (cx + dx, cy + dy) in skeleton and (cx + dx, cy + dy) != prev
    ]
