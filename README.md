# Centerline Extraction

This project converts solid black PNG icons into SVG paths that follow the centerline / medial axis of the shape rather than the outline.

The current codebase intentionally keeps one baseline method: Zhang-Suen thinning with no skeleton pruning, plus topology-safe cleanup for double-track pixels that can appear on thick diagonal strokes.

## Usage

```bash
python3 centerline.py pictographic-challenge/challenge_sample -o outputs
```

This writes one SVG per PNG using the same basename:

```text
outputs/letter_H.svg
outputs/letter_K.svg
...
```

The generated SVGs use `viewBox="0 0 1024 1024"` for the supplied challenge images, `fill="none"`, round caps and joins, and a default stroke width of `45`, matching the reference style. Pass `--stroke-width 0` to estimate the stroke width from the image instead.

## Command Arguments

The CLI is intentionally small. It only exposes parameters that are useful for running the selected baseline pipeline.

```bash
python3 centerline.py INPUT [-o OUTPUT] [--threshold N] [--epsilon N] [--stroke-width N]
```

### `INPUT`

Required. This is either one PNG file or a directory containing PNG files.

Use a single file when you want to debug one icon:

```bash
python3 centerline.py pictographic-challenge/challenge_sample/letter_H.png -o outputs/letter_H.svg
```

Use a directory when you want to convert the full sample set:

```bash
python3 centerline.py pictographic-challenge/challenge_sample -o outputs
```

If `INPUT` is a directory, the script only reads files whose extension is `.png`.

### `-o`, `--output`

Optional. Default: `outputs`.

This controls where SVG files are written.

If `INPUT` is a directory, `--output` should be a directory too:

```bash
python3 centerline.py pictographic-challenge/challenge_sample -o outputs
```

Each input file keeps its basename:

```text
letter_H.png -> outputs/letter_H.svg
number_6.png -> outputs/number_6.svg
```

If `INPUT` is one PNG file, `--output` may be a single `.svg` path:

```bash
python3 centerline.py pictographic-challenge/challenge_sample/number_6.png -o outputs/number_6.svg
```

The script rejects this case:

```bash
python3 centerline.py pictographic-challenge/challenge_sample -o result.svg
```

That command has many input PNGs but only one output SVG path, so the mapping would be ambiguous.

### `--threshold`

Optional. Default: `180`.

This controls which pixels become foreground in the binary mask. The input is expected to be a black shape on a white or transparent background. A pixel is treated as part of the shape when it is dark enough and visible enough.

Use the default for the provided challenge images:

```bash
python3 centerline.py pictographic-challenge/challenge_sample -o outputs --threshold 180
```

Use a lower value when the output includes too much gray edge noise:

```bash
python3 centerline.py icon.png -o icon.svg --threshold 120
```

Use a higher value when the source has antialiased or slightly gray stroke edges that should still be included:

```bash
python3 centerline.py icon.png -o icon.svg --threshold 220
```

Tradeoff: a high threshold can preserve soft edges, but it can also make the shape thicker. A low threshold can remove noise, but it can also erode useful edge pixels.

### `--epsilon`

Optional. Default: `2.0`.

This is the simplification tolerance for the traced SVG paths. After thinning, the skeleton is a dense pixel path. The script uses Ramer-Douglas-Peucker simplification to remove points that do not change the path shape much.

Use a smaller value when you want to preserve more detail:

```bash
python3 centerline.py icon.png -o icon.svg --epsilon 1.0
```

Use a larger value when you want shorter SVG paths:

```bash
python3 centerline.py icon.png -o icon.svg --epsilon 4.0
```

Tradeoff: small values produce more accurate but longer path data. Large values produce cleaner files, but curves and junction details can become too coarse.

### `--stroke-width`

Optional. Default: `45`.

This controls the rendered SVG stroke width. The centerline geometry is the thin skeleton; `stroke-width` is what makes the SVG visually resemble the original filled icon.

Use the default for reference-like challenge output:

```bash
python3 centerline.py pictographic-challenge/challenge_sample -o outputs --stroke-width 45
```

Use `0` to estimate stroke width from the source mask:

```bash
python3 centerline.py icon.png -o icon.svg --stroke-width 0
```

Use a custom value when the output looks too thin or too thick:

```bash
python3 centerline.py icon.png -o icon.svg --stroke-width 32
python3 centerline.py icon.png -o icon.svg --stroke-width 60
```

This option changes only SVG rendering thickness. It does not change the skeleton extraction itself.

## Common Runs

Convert all challenge samples:

```bash
python3 centerline.py pictographic-challenge/challenge_sample -o outputs
```

Debug one icon:

```bash
python3 centerline.py pictographic-challenge/challenge_sample/letter_K.png -o outputs/letter_K.svg
```

Keep more path detail:

```bash
python3 centerline.py pictographic-challenge/challenge_sample -o outputs_detail --epsilon 1.0
```

Estimate stroke width instead of using fixed `45`:

```bash
python3 centerline.py pictographic-challenge/challenge_sample -o outputs_estimated_width --stroke-width 0
```

## Approach

The pipeline is deliberately implemented with only the Python standard library:

1. Parse the PNG file directly: read chunks, inflate `IDAT`, and undo PNG scanline filters.
2. Convert pixels into a binary foreground mask. Dark pixels with visible alpha become shape pixels.
3. Compute a simple foreground distance transform. Boundary pixels have smaller distance; pixels closer to the stroke center have larger distance.
4. Apply Zhang-Suen thinning to reduce the filled shape to a one-pixel skeleton.
5. Remove double-track pixels from diagonal strokes when the removal preserves skeleton connectivity. Candidates closer to the boundary are removed first.
6. Do not prune the skeleton. This keeps loops, arrowhead branches, and small stroke features visible for inspection.
7. Interpret the skeleton as an 8-connected graph. Endpoints and junction clusters become graph nodes; degree-2 chains become SVG paths.
8. Simplify each traced polyline with Ramer-Douglas-Peucker.
9. Emit stroked SVG paths with round caps and joins.

## Code Layout

- `centerline.py` - command-line argument parsing and batch input/output handling.
- `converter.py` - end-to-end orchestration for one PNG.
- `png_reader.py` - PNG parsing, filter decoding, and binary mask creation.
- `skeleton.py` - Zhang-Suen thinning.
- `medial_axis.py` - distance transform and topology-safe double-track cleanup.
- `tracing.py` - skeleton graph tracing and junction clustering.
- `geometry.py` - path simplification, length, and stroke-width helpers.
- `svg_writer.py` - SVG path serialization.

## Why This Works

The input icons are filled shapes made from thick strokes. Zhang-Suen thinning is a topology-preserving approximation of the medial axis: it peels the shape inward from its boundary but avoids deleting pixels that would split a connected component. Once the filled shape has been reduced to a skeleton, the remaining pixels can be traced as the strokes a person would have drawn with a pen.

The no-prune baseline is intentionally noisy in places. That tradeoff is useful because it preserves evidence of the original skeleton. If output looks wrong, the next debugging target is graph tracing, double-track cleanup, or path fitting, not a pruning step that may already have deleted the missing geometry.

One issue with plain thinning is diagonal double-tracking. On thick diagonal strokes, Zhang-Suen can leave two adjacent skeleton tracks. Those pixels often look like high-degree junction pixels to the graph tracer even though they are part of a normal stroke. The cleanup step removes a high-degree pixel only when its neighboring skeleton pixels remain connected after deletion. This keeps real T/X junctions while reducing false junction clusters along diagonal strokes.

## Known Divergences From The Reference

- Some curves remain angular because the centerline starts from pixel thinning.
- Junctions are represented by clustered skeleton pixels, so they may not match hand-authored connector paths point-for-point.
- No skeleton branches are pruned, so tiny contour artifacts can appear as extra short paths.
- The double-track cleanup is conservative: it removes only topology-safe pixels, so some diagonal artifacts may remain if removing them would split the graph.
- The default stroke width is fixed at `45`; use `--stroke-width 0` to estimate it from the source mask.

## Improvements With More Time

- Improve junction modeling by solving explicit intersection nodes.
- Fit higher-quality Bezier curves after topology is stable.
- Add visual regression tests that rasterize the generated SVG over the source PNG and compare coverage/topology.
