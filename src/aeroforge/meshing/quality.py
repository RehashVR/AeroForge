"""Mesh quality assessment for 2D computational meshes.

Provides functions for computing standard mesh quality metrics using
Gmsh's built-in quality evaluation tools, plus higher-level assessment
functions that return actionable summaries for engineering decision‑making.

All metrics are computed on the current Gmsh model and assume an active
mesh has been generated via :func:`~backend_gmsh.generate_mesh`.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np

import gmsh

from aeroforge.meshing.config import MeshConfiguration

# Gmsh element type constants
ELEMENT_TYPE_TRIANGLE = 2
ELEMENT_TYPE_QUADRILATERAL = 3
ELEMENT_TYPE_QUADLINE = 15


# Gmsh-native quality metric names supported in Gmsh 4.15+
GMSH_QUALITY_METRICS = {
    "minSICN": "Minimum Scaled Inverse Condition Number (1 = ideal, 0 = degenerate, < 0 = inverted)",
    "minSJ": "Minimum Scaled Jacobian (1 = ideal, 0 = degenerate, < 0 = inverted)",
    "gamma": "Gamma shape measure (1 = ideal equilateral, > 1 = distorted)",
    "minDetJac": "Minimum Determinant of Jacobian (> 0 valid, <= 0 invalid)",
    "angleShape": "Angle shape measure (1 = ideal, 0 = degenerate)",
    "minEdge": "Minimum edge length",
    "maxEdge": "Maximum edge length",
}


def _get_2d_element_tags(entity_tag: Optional[int] = None) -> np.ndarray:
    """Retrieve all dimension-2 element tags from the current mesh.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag (surface). If provided, only elements
        belonging to this entity are returned.

    Returns
    -------
    np.ndarray
        Array of element tags (uint64), dtype int64. Empty if no elements.

    Raises
    ------
    RuntimeError
        If Gmsh is not initialized or no model exists.
    """
    try:
        if entity_tag is not None:
            elem_types, elem_tags, elem_nodes = gmsh.model.mesh.getElements(2, entity_tag)
        else:
            elem_types, elem_tags, elem_nodes = gmsh.model.mesh.getElements(2)
    except Exception as e:
        raise RuntimeError(f"Failed to retrieve elements from Gmsh model: {e}")

    if not elem_tags:
        return np.array([], dtype=np.int64)

    # Filter to only triangle (type 2) and quadrilateral (types 3, 15) elements
    valid_types = {2, 3, 15}
    filtered_tags = []
    for etype, tags in zip(elem_types, elem_tags):
        if int(etype) in valid_types:
            filtered_tags.append(tags)

    if not filtered_tags:
        return np.array([], dtype=np.int64)

    return np.concatenate(filtered_tags)


def _get_2d_elements_by_type(
    entity_tag: Optional[int] = None,
) -> Dict[int, np.ndarray]:
    """Retrieve dimension-2 element tags separated by element type.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag (surface). If provided, only elements
        belonging to this entity are returned.

    Returns
    -------
    Dict[int, np.ndarray]
        Mapping from Gmsh element type (2=triangle, 3=quadrilateral,
        etc.) to array of element tags. Only triangle and quadrilateral
        types are included.
    """
    try:
        if entity_tag is not None:
            elem_types, elem_tags, elem_nodes = gmsh.model.mesh.getElements(2, entity_tag)
        else:
            elem_types, elem_tags, elem_nodes = gmsh.model.mesh.getElements(2)
    except Exception as e:
        raise RuntimeError(f"Failed to retrieve elements from Gmsh model: {e}")

    if not elem_tags:
        return {}

    valid_types = {ELEMENT_TYPE_TRIANGLE, ELEMENT_TYPE_QUADRILATERAL}
    result: Dict[int, np.ndarray] = {}
    for etype, tags in zip(elem_types, elem_tags):
        et = int(etype)
        if et in valid_types:
            if isinstance(tags, np.ndarray):
                result[et] = tags if tags.size > 0 else np.array([], dtype=np.int64)
            else:
                result[et] = np.concatenate(tags) if len(tags) > 0 else np.array([], dtype=np.int64)

    return result


def _get_element_qualities(
    element_tags: np.ndarray,
    quality_name: str,
) -> np.ndarray:
    """Retrieve quality values for the given element tags.

    Parameters
    ----------
    element_tags
        Array of element tags.
    quality_name
        Gmsh quality metric name (e.g., "minSICN", "minSJ", "gamma", etc.)

    Returns
    -------
    np.ndarray
        Array of quality values, one per element tag.

    Raises
    ------
    ValueError
        If quality_name is not supported.
    RuntimeError
        If Gmsh quality query fails.
    """
    if quality_name not in GMSH_QUALITY_METRICS:
        raise ValueError(
            f"Unsupported quality metric '{quality_name}'. "
            f"Supported: {list(GMSH_QUALITY_METRICS.keys())}"
        )

    if element_tags.size == 0:
        return np.array([], dtype=float)

    try:
        qualities = gmsh.model.mesh.getElementQualities(
            element_tags.astype(np.int64),
            qualityName=quality_name,
        )
    except Exception as e:
        raise RuntimeError(f"Gmsh quality query failed for '{quality_name}': {e}")

    return np.asarray(qualities, dtype=float)


def _compute_statistics(
    values: np.ndarray,
    validity_threshold: float = 0.0,
) -> Dict[str, float]:
    """Compute standard statistics for a quality array.

    Parameters
    ----------
    values
        Array of quality values.
    validity_threshold
        Threshold below which elements are considered invalid
        (e.g., 0.0 for minSICN, minSJ, minDetJac).

    Returns
    -------
    Dict[str, float]
        Statistics dictionary with min, max, mean, median, p5, p95,
        invalid_count, total_count.
    """
    if values.size == 0:
        return {
            "min": float("nan"),
            "max": float("nan"),
            "mean": float("nan"),
            "median": float("nan"),
            "p5": float("nan"),
            "p95": float("nan"),
            "invalid_count": 0,
            "total_count": 0,
        }

    # Remove NaN values for statistics
    finite_mask = np.isfinite(values)
    if not np.any(finite_mask):
        return {
            "min": float("nan"),
            "max": float("nan"),
            "mean": float("nan"),
            "median": float("nan"),
            "p5": float("nan"),
            "p95": float("nan"),
            "invalid_count": int(np.sum(~finite_mask)),
            "total_count": int(values.size),
        }

    v = values[finite_mask]

    invalid_count = int(np.sum(values <= validity_threshold))
    total_count = int(values.size)

    return {
        "min": float(np.min(v)),
        "max": float(np.max(v)),
        "mean": float(np.mean(v)),
        "median": float(np.median(v)),
        "p5": float(np.percentile(v, 5)),
        "p95": float(np.percentile(v, 95)),
        "invalid_count": invalid_count,
        "total_count": total_count,
    }


def compute_minSICN(
    entity_tag: Optional[int] = None,
) -> Dict[str, float]:
    """Compute Minimum Scaled Inverse Condition Number (minSICN).

    minSICN = 1 for ideal equilateral triangles and square quadrilaterals.
    minSICN = 0 for degenerate elements (zero area/volume).
    minSICN < 0 for inverted/tangled elements.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, float]
        Statistics: min, max, mean, median, p5, p95, invalid_count, total_count.
    """
    element_tags = _get_2d_element_tags(entity_tag)
    qualities = _get_element_qualities(element_tags, "minSICN")
    return _compute_statistics(qualities, validity_threshold=0.0)


def compute_minSJ(
    entity_tag: Optional[int] = None,
) -> Dict[str, float]:
    """Compute Minimum Scaled Jacobian (minSJ).

    minSJ = 1 for ideal elements.
    minSJ = 0 for degenerate elements.
    minSJ < 0 for inverted elements.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, float]
        Statistics: min, max, mean, median, p5, p95, invalid_count, total_count.
    """
    element_tags = _get_2d_element_tags(entity_tag)
    qualities = _get_element_qualities(element_tags, "minSJ")
    return _compute_statistics(qualities, validity_threshold=0.0)


def compute_gamma(
    entity_tag: Optional[int] = None,
) -> Dict[str, float]:
    """Compute Gamma shape measure.

    Gamma = 1 for ideal equilateral triangles / squares.
    Gamma > 1 for distorted elements.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, float]
        Statistics: min, max, mean, median, p5, p95, invalid_count, total_count.
    """
    element_tags = _get_2d_element_tags(entity_tag)
    qualities = _get_element_qualities(element_tags, "gamma")
    return _compute_statistics(qualities, validity_threshold=0.0)


def compute_minDetJac(
    entity_tag: Optional[int] = None,
) -> Dict[str, float]:
    """Compute Minimum Determinant of Jacobian.

    minDetJac > 0 for valid elements.
    minDetJac <= 0 for invalid/inverted elements.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, float]
        Statistics: min, max, mean, median, p5, p95, invalid_count, total_count.
    """
    element_tags = _get_2d_element_tags(entity_tag)
    qualities = _get_element_qualities(element_tags, "minDetJac")
    return _compute_statistics(qualities, validity_threshold=0.0)


def compute_angleShape(
    entity_tag: Optional[int] = None,
) -> Dict[str, float]:
    """Compute Angle Shape measure.

    angleShape = 1 for ideal elements (60° angles for triangles, 90° for quads).
    angleShape = 0 for degenerate elements.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, float]
        Statistics: min, max, mean, median, p5, p95, invalid_count, total_count.
    """
    element_tags = _get_2d_element_tags(entity_tag)
    qualities = _get_element_qualities(element_tags, "angleShape")
    return _compute_statistics(qualities, validity_threshold=0.0)


def compute_minEdge(
    entity_tag: Optional[int] = None,
) -> Dict[str, float]:
    """Compute minimum edge length per element.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, float]
        Statistics: min, max, mean, median, p5, p95, invalid_count, total_count.
    """
    element_tags = _get_2d_element_tags(entity_tag)
    qualities = _get_element_qualities(element_tags, "minEdge")
    return _compute_statistics(qualities, validity_threshold=0.0)


def compute_maxEdge(
    entity_tag: Optional[int] = None,
) -> Dict[str, float]:
    """Compute maximum edge length per element.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, float]
        Statistics: min, max, mean, median, p5, p95, invalid_count, total_count.
    """
    element_tags = _get_2d_element_tags(entity_tag)
    qualities = _get_element_qualities(element_tags, "maxEdge")
    return _compute_statistics(qualities, validity_threshold=0.0)


def compute_aspect_ratio(
    entity_tag: Optional[int] = None,
) -> Dict[str, float]:
    """Compute element aspect ratio from minSICN and minSJ.

    For triangles, aspect ratio ≈ 1 / minSICN when minSICN > 0.
    For quadrilaterals, aspect ratio ≈ maxSJ / minSJ (approximation).

    This is a proxy metric derived from Gmsh-native measures.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, float]
        Statistics: min, max, mean, median, p5, p95, invalid_count, total_count.
    """
    element_tags = _get_2d_element_tags(entity_tag)
    if element_tags.size == 0:
        return _compute_statistics(np.array([]), validity_threshold=0.0)

    # Get minSICN and minSJ for each element
    sicn = _get_element_qualities(element_tags, "minSICN")
    sj = _get_element_qualities(element_tags, "minSJ")

    # Approximate aspect ratio: 1/sicn for triangles (sicn > 0)
    # Note: this is a proxy; true aspect ratio requires element geometry
    with np.errstate(divide="ignore", invalid="ignore"):
        ar_proxy = np.where(sicn > 0, 1.0 / sicn, np.inf)

    return _compute_statistics(ar_proxy, validity_threshold=0.0)


def compute_skewness(
    entity_tag: Optional[int] = None,
) -> Dict[str, float]:
    """Compute skewness proxy from minSICN.

    For triangles, skewness ≈ 1 - minSICN (rough proxy).
    True skewness requires element angles.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, float]
        Statistics: min, max, mean, median, p5, p95, invalid_count, total_count.
    """
    element_tags = _get_2d_element_tags(entity_tag)
    if element_tags.size == 0:
        return _compute_statistics(np.array([]), validity_threshold=0.0)

    sicn = _get_element_qualities(element_tags, "minSICN")
    skewness_proxy = 1.0 - sicn

    return _compute_statistics(skewness_proxy, validity_threshold=0.0)


def compute_orthogonality(
    entity_tag: Optional[int] = None,
) -> Dict[str, float]:
    """Compute orthogonality deviation proxy.

    For triangles, orthogonality deviation ≈ (1 - minSICN) * 60°.
    True orthogonal quality requires face normal / cell-center vector angles.

    Parameters
    ----------
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, float]
        Statistics: min, max, mean, median, p5, p95, invalid_count, total_count.
    """
    element_tags = _get_2d_element_tags(entity_tag)
    if element_tags.size == 0:
        return _compute_statistics(np.array([]), validity_threshold=0.0)

    sicn = _get_element_qualities(element_tags, "minSICN")
    ortho_proxy = (1.0 - sicn) * 60.0  # degrees

    return _compute_statistics(ortho_proxy, validity_threshold=0.0)


def assess_quality(
    config: MeshConfiguration,
    metrics: Optional[List[str]] = None,
    entity_tag: Optional[int] = None,
) -> Dict[str, Dict[str, float]]:
    """Produce a comprehensive quality assessment report.

    Runs the selected quality metrics on the current mesh and returns
    a nested dictionary keyed by metric name, each containing the
    computed statistics.

    Parameters
    ----------
    config
        MeshConfiguration instance (used for reference values).
    metrics
        List of metric names to compute. Supported values:
        "minSICN", "minSJ", "gamma", "minDetJac", "angleShape",
        "minEdge", "maxEdge", "aspect_ratio", "skewness", "orthogonality".
        If None, all Gmsh-native metrics are computed.
    entity_tag
        Optional 2D entity tag to limit assessment.

    Returns
    -------
    Dict[str, Dict[str, float]]
        Nested dictionary with statistics for each metric.
        Each metric includes: min, max, mean, median, p5, p95,
        invalid_count, total_count.
        If a metric fails, it includes an "error" key.
    """
    if metrics is None:
        metrics = list(GMSH_QUALITY_METRICS.keys())

    # Map metric name to function
    metric_functions = {
        "minSICN": compute_minSICN,
        "minSJ": compute_minSJ,
        "gamma": compute_gamma,
        "minDetJac": compute_minDetJac,
        "angleShape": compute_angleShape,
        "minEdge": compute_minEdge,
        "maxEdge": compute_maxEdge,
        "aspect_ratio": compute_aspect_ratio,
        "skewness": compute_skewness,
        "orthogonality": compute_orthogonality,
    }

    report: Dict[str, Dict[str, float]] = {}

    for metric in metrics:
        if metric not in metric_functions:
            report[metric] = {"error": f"Unsupported metric: {metric}"}
            continue

        try:
            result = metric_functions[metric](entity_tag)
            report[metric] = result
        except Exception as e:
            report[metric] = {"error": str(e)}

    return report


def assess_quality_by_type(
    config: MeshConfiguration,
    metrics: Optional[List[str]] = None,
) -> Dict[str, Dict[str, Dict[str, float]]]:
    """Run quality assessment separately for triangles and quadrilaterals.

    Parameters
    ----------
    config
        MeshConfiguration instance.
    metrics
        List of metric names to compute. Supported values:
        "minSICN", "minSJ", "gamma", "minDetJac", "angleShape",
        "minEdge", "maxEdge", "aspect_ratio", "skewness", "orthogonality".
        If None, all Gmsh-native metrics are computed.

    Returns
    -------
    Dict[str, Dict[str, Dict[str, float]]]
        Nested dictionary keyed by element type ("triangles", "quads",
        "combined"), each mapping metric name to statistics dict.
    """
    elements_by_type = _get_2d_elements_by_type()

    type_keys = {
        ELEMENT_TYPE_TRIANGLE: "triangles",
        ELEMENT_TYPE_QUADRILATERAL: "quads",
    }

    result: Dict[str, Dict[str, Dict[str, float]]] = {
        "triangles": {},
        "quads": {},
        "combined": {},
    }

    # Map metric name to function (functions accept entity_tag)
    metric_functions = {
        "minSICN": compute_minSICN,
        "minSJ": compute_minSJ,
        "gamma": compute_gamma,
        "minDetJac": compute_minDetJac,
        "angleShape": compute_angleShape,
        "minEdge": compute_minEdge,
        "maxEdge": compute_maxEdge,
        "aspect_ratio": compute_aspect_ratio,
        "skewness": compute_skewness,
        "orthogonality": compute_orthogonality,
    }

    if metrics is None:
        metrics = list(GMSH_QUALITY_METRICS.keys())

    # Compute per-type: pass entity_tag=None and filter by type manually
    # since the metric functions don't filter by element type.
    for etype, type_name in type_keys.items():
        tags = elements_by_type.get(etype, np.array([], dtype=np.int64))
        if tags.size == 0:
            for metric in metrics:
                result[type_name][metric] = _compute_statistics(
                    np.array([], dtype=float), validity_threshold=0.0
                )
            continue

        for metric in metrics:
            if metric not in metric_functions:
                result[type_name][metric] = {"error": f"Unsupported metric: {metric}"}
                continue
            try:
                qualities = _get_element_qualities(tags, metric)
                result[type_name][metric] = _compute_statistics(qualities, validity_threshold=0.0)
            except Exception as e:
                result[type_name][metric] = {"error": str(e)}

    # Combined: all fluid elements
    all_tags: List[np.ndarray] = []
    for tags in elements_by_type.values():
        if tags.size > 0:
            all_tags.append(tags)
    if all_tags:
        combined_tags = np.concatenate(all_tags)
        for metric in metrics:
            if metric not in metric_functions:
                result["combined"][metric] = {"error": f"Unsupported metric: {metric}"}
                continue
            try:
                qualities = _get_element_qualities(combined_tags, metric)
                result["combined"][metric] = _compute_statistics(qualities, validity_threshold=0.0)
            except Exception as e:
                result["combined"][metric] = {"error": str(e)}
    else:
        for metric in metrics:
            result["combined"][metric] = _compute_statistics(
                np.array([], dtype=float), validity_threshold=0.0
            )

    return result


__all__ = [
    "GMSH_QUALITY_METRICS",
    "compute_minSICN",
    "compute_minSJ",
    "compute_gamma",
    "compute_minDetJac",
    "compute_angleShape",
    "compute_minEdge",
    "compute_maxEdge",
    "compute_aspect_ratio",
    "compute_skewness",
    "compute_orthogonality",
    "assess_quality",
    "assess_quality_by_type",
]