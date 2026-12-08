# Mesh Quality

## Overview

Mesh quality assessment evaluates every 2D fluid element using Gmsh-native
quality metrics plus heuristic proxy metrics. Statistics are provided
separately for triangles, quadrilaterals, and the combined fluid mesh.

## Gmsh-Native Quality Metrics

These metrics are computed directly by Gmsh via `getElementQualities()`:

| Metric | Range | Interpretation |
|--------|-------|----------------|
| minSICN | 1 = ideal, 0 = degenerate, < 0 = inverted | Minimum Scaled Inverse Condition Number |
| minSJ | 1 = ideal, 0 = degenerate, < 0 = inverted | Minimum Scaled Jacobian |
| gamma | 1 = ideal equilateral, > 1 = distorted | Gamma shape measure |
| minDetJac | > 0 valid, <= 0 invalid | Minimum Determinant of Jacobian |
| angleShape | 1 = ideal, 0 = degenerate | Angle shape measure |
| minEdge | > 0 | Minimum edge length per element |
| maxEdge | > 0 | Maximum edge length per element |

## Heuristic Proxy Metrics

These are approximations derived from Gmsh-native measures, clearly labeled
as proxies. They are NOT ANSYS Fluent metrics:

| Metric | Formula | Description |
|--------|---------|-------------|
| aspect_ratio | 1 / minSICN | Approximation from minSICN |
| skewness | 1 - minSICN | Rough proxy from minSICN |
| orthogonality | (1 - minSICN) * 60° | Degrees deviation from orthogonal |

## Statistics

For each metric, the following statistics are reported:

| Statistic | Description |
|-----------|-------------|
| min | Minimum value |
| max | Maximum value |
| mean | Arithmetic mean |
| median | Median value |
| p5 | 5th percentile |
| p95 | 95th percentile |
| invalid_count | Number of elements below validity threshold |
| total_count | Total number of elements assessed |

An element is invalid if its quality value <= 0.0 (for minSICN, minSJ,
minDetJac, etc.).

## Per-Element-Type Assessment

Quality is assessed separately for:

1. **Triangles** (Gmsh type 2)
2. **Quadrilaterals** (Gmsh type 3)
3. **Combined** (all 2D fluid elements)

This ensures quadrilaterals are not excluded from quality assessment and
enables comparison between element types.

## API

- `assess_quality(config, metrics, entity_tag)` — Combined assessment for all elements
- `assess_quality_by_type(config, metrics)` — Separate assessment for triangles, quads, combined
- Individual metric functions: `compute_minSICN()`, `compute_minSJ()`, `compute_gamma()`, `compute_minDetJac()`, `compute_angleShape()`, `compute_minEdge()`, `compute_maxEdge()`

## Limitations

- Gmsh-native quality metrics for quadrilaterals may have different numerical behaviour than for triangles
- Proxy metrics (aspect_ratio, skewness, orthogonality) are approximations and should not be used as substitutes for true geometric quality measures
- Quality assessment covers dimension-2 elements only; boundary (1D) elements are not assessed
