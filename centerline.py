#!/usr/bin/env python3
"""
Command-line entrypoint for centerline extraction.

This file intentionally stays thin: it parses user-facing CLI options, expands
either a single PNG path or a directory of PNG files, and delegates each actual
conversion to `converter.convert_png`.

Keeping the entrypoint small makes the algorithmic modules easier to test and
explain separately during review.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from converter import convert_png


def iter_png_inputs(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    return sorted(p for p in path.iterdir() if p.suffix.lower() == ".png")


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract PNG centerlines as SVG paths.")
    parser.add_argument("input", type=Path, help="PNG file or directory containing PNG files")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=Path("outputs"),
        help="Output SVG file or directory",
    )
    parser.add_argument("--threshold", type=int, default=180, help="Foreground luminance threshold")
    parser.add_argument("--epsilon", type=float, default=2.0, help="Path simplification tolerance")
    parser.add_argument(
        "--stroke-width",
        type=int,
        default=45,
        help="SVG stroke width; pass 0 to estimate from the image",
    )
    args = parser.parse_args()

    inputs = iter_png_inputs(args.input)
    if not inputs:
        raise SystemExit(f"No PNG files found in {args.input}")

    output_is_file = args.output.suffix.lower() == ".svg"
    if output_is_file and len(inputs) != 1:
        raise SystemExit("An SVG output path can only be used with one PNG input")

    fixed_width = args.stroke_width if args.stroke_width > 0 else None
    for input_path in inputs:
        output_path = args.output if output_is_file else args.output / f"{input_path.stem}.svg"
        convert_png(
            input_path=input_path,
            output_path=output_path,
            threshold=args.threshold,
            simplify_epsilon=args.epsilon,
            fixed_stroke_width=fixed_width,
        )


if __name__ == "__main__":
    main()
