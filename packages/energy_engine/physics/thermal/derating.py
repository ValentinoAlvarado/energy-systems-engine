from __future__ import annotations

import math
from typing import Any


class DeratingCalculationError(ValueError):
    """Invalid OEM operating curve or environmental-envelope input."""


def _finite(name: str, value: Any) -> float:
    if isinstance(value, bool):
        raise DeratingCalculationError(f"{name} must be finite")
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise DeratingCalculationError(f"{name} must be finite") from exc
    if not math.isfinite(number):
        raise DeratingCalculationError(f"{name} must be finite")
    return number


def interpolate_oem_derating_curve(
    *,
    operating_value: float,
    curve_points: list[dict[str, float]],
    axis_name: str,
    factor_name: str = "available_output_factor",
    curve_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Piecewise-linear interpolation of a manufacturer-supplied derating curve.

    Extrapolation is forbidden. Factor values are supplied by the OEM and must
    be in [0, 1]. The factor is not inferred from temperature or altitude.
    """
    value = _finite("operating_value", operating_value)
    if not isinstance(curve_points, list) or len(curve_points) < 2:
        raise DeratingCalculationError("At least two OEM curve points are required")
    points: list[tuple[float, float]] = []
    for index, point in enumerate(curve_points):
        if not isinstance(point, dict) or axis_name not in point or factor_name not in point:
            raise DeratingCalculationError(f"curve_points[{index}] must contain {axis_name} and {factor_name}")
        axis = _finite(f"curve_points[{index}].{axis_name}", point[axis_name])
        factor = _finite(f"curve_points[{index}].{factor_name}", point[factor_name])
        if not 0.0 <= factor <= 1.0:
            raise DeratingCalculationError("OEM derating factors must be within [0, 1]")
        points.append((axis, factor))
    points.sort(key=lambda item: item[0])
    if any(right[0] <= left[0] for left, right in zip(points, points[1:])):
        raise DeratingCalculationError("OEM curve abscissas must be unique")
    if value < points[0][0] or value > points[-1][0]:
        return {
            "calculation_status": "HOLD",
            "release_status": "HOLD",
            "available_output_factor": None,
            "reason": "Operating point lies outside the supplied OEM curve; extrapolation is prohibited.",
            "curve_domain": [points[0][0], points[-1][0]],
            "axis_name": axis_name,
        }
    factor = None
    for left, right in zip(points, points[1:]):
        x0, y0 = left
        x1, y1 = right
        if x0 <= value <= x1:
            ratio = (value - x0) / (x1 - x0)
            factor = y0 + ratio * (y1 - y0)
            break
    if factor is None:
        factor = points[-1][1]
    evidence = curve_evidence if isinstance(curve_evidence, dict) else {}
    required = ("manufacturer", "mpn", "document", "revision", "page_or_curve_id", "source_url", "reviewed_by_engineering", "reviewer_id", "review_date")
    missing = [key for key in required if evidence.get(key) in (None, "")]
    if evidence.get("reviewed_by_engineering") is not True:
        missing.append("reviewed_by_engineering")
    return {
        "calculation_status": "PASS",
        "release_status": "PASS" if not missing else "HOLD",
        "available_output_factor": factor,
        "operating_value": value,
        "axis_name": axis_name,
        "curve_domain": [points[0][0], points[-1][0]],
        "missing_evidence": missing,
        "evidence": evidence,
        "interpolation": "piecewise linear between OEM points; no extrapolation",
    }


def check_environmental_limits(
    *,
    ambient_temperature_c: float,
    minimum_ambient_temperature_c: float | None,
    maximum_ambient_temperature_c: float | None,
    site_altitude_m: float,
    maximum_site_altitude_m: float | None,
    relative_humidity_pct: float,
    maximum_relative_humidity_pct: float | None,
    evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Check declared site conditions against exact equipment limits.

    Altitude/temperature derating interactions are not inferred here. If the
    OEM publishes a multivariate derating surface, evaluate it separately.
    """
    ambient = _finite("ambient_temperature_c", ambient_temperature_c)
    altitude = _finite("site_altitude_m", site_altitude_m)
    humidity = _finite("relative_humidity_pct", relative_humidity_pct)
    if altitude < 0 or not 0 <= humidity <= 100:
        raise DeratingCalculationError("Altitude or relative humidity is outside its physical domain")
    checks: list[dict[str, Any]] = []
    missing: list[str] = []
    for name, actual, lower, upper in (
        ("ambient_temperature", ambient, minimum_ambient_temperature_c, maximum_ambient_temperature_c),
        ("site_altitude", altitude, 0.0, maximum_site_altitude_m),
        ("relative_humidity", humidity, 0.0, maximum_relative_humidity_pct),
    ):
        if lower is None:
            missing.append(f"{name}_minimum")
        if upper is None:
            missing.append(f"{name}_maximum")
        if lower is not None and upper is not None:
            lower_value = _finite(f"{name}_minimum", lower)
            upper_value = _finite(f"{name}_maximum", upper)
            if lower_value > upper_value:
                raise DeratingCalculationError(f"{name} minimum exceeds maximum")
            checks.append({"parameter": name, "actual": actual, "minimum": lower_value, "maximum": upper_value, "status": "PASS" if lower_value <= actual <= upper_value else "FAIL"})
    evidence_record = evidence if isinstance(evidence, dict) else {}
    required = ("manufacturer", "mpn", "document", "revision", "page_or_table", "source_url", "reviewed_by_engineering", "reviewer_id", "review_date")
    missing_evidence = [key for key in required if evidence_record.get(key) in (None, "")]
    if evidence_record.get("reviewed_by_engineering") is not True:
        missing_evidence.append("reviewed_by_engineering")
    calc = "FAIL" if any(item["status"] == "FAIL" for item in checks) else "HOLD" if missing else "PASS"
    release = calc if calc in {"PASS", "FAIL"} and not missing_evidence else "HOLD"
    return {
        "calculation_status": calc,
        "release_status": release,
        "checks": checks,
        "missing_limits": missing,
        "missing_evidence": missing_evidence,
        "warning": "IP enclosure, solar radiation, condensation, corrosion, seismic loads and ventilation require separate project checks.",
    }


def interpolate_oem_derating_surface(
    *,
    operating_value_x: float,
    operating_value_y: float,
    surface_points: list[dict[str, float]],
    axis_x_name: str,
    axis_y_name: str,
    factor_name: str = "available_output_factor",
    surface_evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Bilinear interpolation of an OEM two-variable derating surface.

    The supplied points must form a complete rectangular grid. The engine will
    not interpolate an incomplete mesh or extrapolate beyond either axis.
    """
    x = _finite("operating_value_x", operating_value_x)
    y = _finite("operating_value_y", operating_value_y)
    if not isinstance(surface_points, list) or len(surface_points) < 4:
        raise DeratingCalculationError("At least four OEM points are required for a 2D surface")
    grid: dict[tuple[float, float], float] = {}
    xs: set[float] = set()
    ys: set[float] = set()
    for index, point in enumerate(surface_points):
        if not isinstance(point, dict) or any(name not in point for name in (axis_x_name, axis_y_name, factor_name)):
            raise DeratingCalculationError(
                f"surface_points[{index}] must contain {axis_x_name}, {axis_y_name} and {factor_name}"
            )
        px = _finite(f"surface_points[{index}].{axis_x_name}", point[axis_x_name])
        py = _finite(f"surface_points[{index}].{axis_y_name}", point[axis_y_name])
        factor = _finite(f"surface_points[{index}].{factor_name}", point[factor_name])
        if not 0.0 <= factor <= 1.0:
            raise DeratingCalculationError("OEM derating factors must be within [0, 1]")
        if (px, py) in grid:
            raise DeratingCalculationError("OEM derating surface contains duplicate coordinate pairs")
        grid[(px, py)] = factor
        xs.add(px)
        ys.add(py)
    x_values = sorted(xs)
    y_values = sorted(ys)
    if len(grid) != len(x_values) * len(y_values):
        raise DeratingCalculationError("OEM derating surface must contain a complete rectangular grid")
    if x < x_values[0] or x > x_values[-1] or y < y_values[0] or y > y_values[-1]:
        return {
            "calculation_status": "HOLD",
            "release_status": "HOLD",
            "available_output_factor": None,
            "reason": "Operating point lies outside the OEM surface; extrapolation is prohibited.",
            "axis_x_domain": [x_values[0], x_values[-1]],
            "axis_y_domain": [y_values[0], y_values[-1]],
        }

    def bracket(values: list[float], target: float) -> tuple[float, float]:
        for left, right in zip(values, values[1:]):
            if left <= target <= right:
                return left, right
        return values[-1], values[-1]

    x0, x1 = bracket(x_values, x)
    y0, y1 = bracket(y_values, y)
    if x0 == x1 and y0 == y1:
        factor = grid[(x0, y0)]
    elif x0 == x1:
        ratio_y = (y - y0) / (y1 - y0)
        factor = grid[(x0, y0)] + ratio_y * (grid[(x0, y1)] - grid[(x0, y0)])
    elif y0 == y1:
        ratio_x = (x - x0) / (x1 - x0)
        factor = grid[(x0, y0)] + ratio_x * (grid[(x1, y0)] - grid[(x0, y0)])
    else:
        ratio_x = (x - x0) / (x1 - x0)
        ratio_y = (y - y0) / (y1 - y0)
        f00 = grid[(x0, y0)]
        f10 = grid[(x1, y0)]
        f01 = grid[(x0, y1)]
        f11 = grid[(x1, y1)]
        factor = (
            f00 * (1 - ratio_x) * (1 - ratio_y)
            + f10 * ratio_x * (1 - ratio_y)
            + f01 * (1 - ratio_x) * ratio_y
            + f11 * ratio_x * ratio_y
        )

    evidence = surface_evidence if isinstance(surface_evidence, dict) else {}
    required = (
        "manufacturer", "mpn", "document", "revision", "page_or_curve_id",
        "source_url", "reviewed_by_engineering", "reviewer_id", "review_date",
    )
    missing = [key for key in required if evidence.get(key) in (None, "")]
    if evidence.get("reviewed_by_engineering") is not True and "reviewed_by_engineering" not in missing:
        missing.append("reviewed_by_engineering")
    return {
        "calculation_status": "PASS",
        "release_status": "PASS" if not missing else "HOLD",
        "available_output_factor": factor,
        "operating_value_x": x,
        "operating_value_y": y,
        "axis_x_name": axis_x_name,
        "axis_y_name": axis_y_name,
        "axis_x_domain": [x_values[0], x_values[-1]],
        "axis_y_domain": [y_values[0], y_values[-1]],
        "missing_evidence": missing,
        "interpolation": "bilinear on complete OEM rectangular grid; no extrapolation",
        "evidence": evidence,
    }
