"""
End-to-end conversion orchestration for one PNG file.

This module intentionally keeps only the selected baseline pipeline:

1. Decode the PNG into a binary foreground mask.
2. Skeletonize the mask with Zhang-Suen thinning.
3. Remove topology-safe double-track pixels from diagonal strokes.
4. Trace the one-pixel skeleton into graph paths.
5. Simplify the traced polylines.
6. Write stroked SVG paths.
"""

from __future__ import annotations

from pathlib import Path

from geometry import estimate_stroke_width, path_length, simplify_path
from medial_axis import bfs_distance_transform, remove_double_tracks
from png_reader import png_to_mask
from skeleton import zhang_suen_thinning
from svg_writer import write_svg
from tracing import trace_skeleton


def convert_png(
    input_path: Path,
    output_path: Path,
    threshold: int,
    simplify_epsilon: float,
    fixed_stroke_width: int | None,
) -> None:
    """Convert one solid-shape PNG into a centerline SVG."""
    width, height, mask = png_to_mask(input_path, threshold)
    distances = bfs_distance_transform(mask, width, height)
    skeleton = zhang_suen_thinning(mask, width, height)
    skeleton = remove_double_tracks(skeleton, distances)
    stroke_width = fixed_stroke_width or estimate_stroke_width(mask, skeleton)

    paths = trace_skeleton(skeleton)
    paths = [simplify_path(path, simplify_epsilon) for path in paths]
    paths = [path for path in paths if len(path) >= 2 and path_length(path) > 1.0]
    paths.sort(key=lambda p: (min(y for _, y in p), min(x for x, _ in p), len(p)))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    write_svg(output_path, width, height, paths, stroke_width)

    print(
        f"{input_path.name}: {len(mask)} foreground px, "
        f"{len(skeleton)} skeleton px, {len(paths)} SVG paths, "
        f"stroke {stroke_width}px",
        flush=True,
    )
