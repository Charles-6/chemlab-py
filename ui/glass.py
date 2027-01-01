"""Glassware silhouettes and their liquid fills.

Every piece is a ``QPainterPath`` built from arcs, quadratics and lines, so the
outline is smooth at any zoom level.  Liquids are the same path intersected with
a rectangle at the fill height, which gives a correct meniscus and a correct
profile for tapered and round vessels.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPainterPath

# type id -> builder


def _beaker(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(4, 2)
    path.lineTo(w - 4, 2)
    path.lineTo(w - 4, h - 9)
    path.quadTo(w - 4, h - 3, w - 10, h - 3)
    path.lineTo(10, h - 3)
    path.quadTo(4, h - 3, 4, h - 9)
    path.closeSubpath()
    # spout
    path.moveTo(4, 2)
    path.lineTo(0, 2)
    path.lineTo(4, 9)
    return path


def _erlenmeyer(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    shoulder = h * 0.34
    path.moveTo(w * 0.35, 3)
    path.lineTo(w * 0.65, 3)
    path.lineTo(w * 0.65, shoulder)
    path.lineTo(w - 4, h - 10)
    path.quadTo(w - 4, h - 3, w - 11, h - 3)
    path.lineTo(11, h - 3)
    path.quadTo(4, h - 3, 4, h - 10)
    path.lineTo(w * 0.35, shoulder)
    path.closeSubpath()
    return path


def _round_flask(w: float, h: float) -> QPainterPath:
    body = QPainterPath()
    radius = min(w * 0.46, h * 0.37)
    cy = h - radius - 3
    body.addEllipse(QPointF(w / 2, cy), radius, radius)
    neck = QPainterPath()
    neck.addRoundedRect(QRectF(w / 2 - w * 0.09, 0, w * 0.18, cy - radius * 0.5), 2, 2)
    return body.united(neck.simplified())


def _test_tube(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    inner = w - 6
    path.moveTo(3, 2)
    path.lineTo(w - 3, 2)
    path.lineTo(w - 3, h - inner / 2 - 2)
    path.arcTo(QRectF(3, h - inner - 2, inner, inner), 0, -180)
    path.closeSubpath()
    return path


def _cylinder(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    left, right = w * 0.27, w * 0.73
    bottom = h - 8
    path.moveTo(left, 6)
    path.lineTo(right, 6)
    path.lineTo(right, bottom - 4)
    path.quadTo(right, bottom, right - 4, bottom)
    path.lineTo(left + 4, bottom)
    path.quadTo(left, bottom, left, bottom - 4)
    path.closeSubpath()
    foot = QPainterPath()
    foot.addRoundedRect(QRectF(w * 0.08, bottom, w * 0.84, 6), 3, 3)
    return path.united(foot)


def _volumetric(w: float, h: float) -> QPainterPath:
    body = QPainterPath()
    radius = w * 0.36
    cy = h - radius - 3
    body.addEllipse(QPointF(w / 2, cy), radius, radius)
    neck = QPainterPath()
    neck.addRoundedRect(QRectF(w / 2 - w * 0.07, 2, w * 0.14, h * 0.34), 2, 2)
    cone = QPainterPath()
    cone.moveTo(w / 2 - w * 0.07, h * 0.32)
    cone.lineTo(w / 2 + w * 0.07, h * 0.32)
    cone.lineTo(w / 2 + radius * 0.8, cy)
    cone.lineTo(w / 2 - radius * 0.8, cy)
    cone.closeSubpath()
    return body.united(neck).united(cone).simplified()


def _burette(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(w * 0.36, 4)
    path.lineTo(w * 0.64, 4)
    path.lineTo(w * 0.64, h - 18)
    path.lineTo(w * 0.52, h - 4)
    path.lineTo(w * 0.5, h)
    path.lineTo(w * 0.48, h - 4)
    path.lineTo(w * 0.36, h - 18)
    path.closeSubpath()
    return path


def _pipette(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(w * 0.36, 4)
    path.lineTo(w * 0.64, 4)
    path.lineTo(w * 0.64, h - 30)
    path.lineTo(w * 0.53, h - 6)
    path.lineTo(w * 0.5, h)
    path.lineTo(w * 0.47, h - 6)
    path.lineTo(w * 0.36, h - 30)
    path.closeSubpath()
    return path


def _dewar(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(QRectF(3, 4, w - 6, h - 8), 10, 10)
    inner = QPainterPath()
    inner.addRoundedRect(QRectF(10, 12, w - 20, h - 24), 7, 7)
    return path.united(inner).simplified()


def _condenser(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(QRectF(w * 0.30, 4, w * 0.40, h - 10), 6, 6)
    return path


def _grinder(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    top = h * 0.30
    path.moveTo(3, top)
    path.cubicTo(3, h + 4, w - 3, h + 4, w - 3, top)
    path.closeSubpath()
    return path


def _sep_funnel(w: float, h: float) -> QPainterPath:
    """Pear-shaped body with a stopcock stem and a delivery tip."""
    body = QPainterPath()
    body.moveTo(w * 0.5, h * 0.10)
    body.cubicTo(w * 0.96, h * 0.15, w * 0.94, h * 0.48, w * 0.5, h * 0.58)
    body.cubicTo(w * 0.06, h * 0.48, w * 0.04, h * 0.15, w * 0.5, h * 0.10)
    stem = QPainterPath()
    stem.addRect(w * 0.43, h * 0.55, w * 0.14, h * 0.28)
    tip = QPainterPath()
    tip.moveTo(w * 0.40, h * 0.82)
    tip.lineTo(w * 0.60, h * 0.82)
    tip.lineTo(w * 0.53, h * 0.98)
    tip.lineTo(w * 0.47, h * 0.98)
    tip.closeSubpath()
    return body.united(stem).united(tip).simplified()


def _distillation_head(w: float, h: float) -> QPainterPath:
    tube = QPainterPath()
    tube.addRoundedRect(QRectF(w * 0.37, 2, w * 0.26, h - 4), 5, 5)
    return tube



# ---------------------------------------------------------------- v6 families
def _bottle(w: float, h: float) -> QPainterPath:
    shoulder = h * 0.26
    neck_w = w * 0.30
    body = QPainterPath()
    body.addRoundedRect(
        QRectF(4, shoulder, w - 8, h - shoulder - 3),
        min(10.0, w * 0.12), min(10.0, w * 0.12),
    )
    neck = QPainterPath()
    neck.addRect(QRectF(w / 2 - neck_w / 2, 0, neck_w, shoulder + 6))
    cap = QPainterPath()
    cap.addRoundedRect(QRectF(w / 2 - neck_w / 2 - 2, 0, neck_w + 4, h * 0.055 + 2), 2, 2)
    return body.united(neck).united(cap).simplified()


def _dish(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(3, h * 0.16)
    path.lineTo(w - 3, h * 0.16)
    path.cubicTo(w - 3, h * 1.05, 3, h * 1.05, 3, h * 0.16)
    path.closeSubpath()
    return path


def _funnel(w: float, h: float) -> QPainterPath:
    cone = QPainterPath()
    cone.moveTo(3, 3)
    cone.lineTo(w - 3, 3)
    cone.lineTo(w * 0.56, h * 0.60)
    cone.lineTo(w * 0.44, h * 0.60)
    cone.closeSubpath()
    stem = QPainterPath()
    stem.addRect(QRectF(w * 0.44, h * 0.60, w * 0.12, h * 0.37))
    return cone.united(stem).simplified()


def _jar(w: float, h: float) -> QPainterPath:
    body = QPainterPath()
    body.addRoundedRect(QRectF(5, h * 0.12, w - 10, h * 0.85), 10, 10)
    lid = QPainterPath()
    lid.addRoundedRect(QRectF(3, 2, w - 6, h * 0.12 + 2), 4, 4)
    return body.united(lid).simplified()


def _tube(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(w * 0.28, 2)
    path.lineTo(w * 0.72, 2)
    path.lineTo(w * 0.72, h - 8)
    path.quadTo(w * 0.72, h - 2, w * 0.5, h - 2)
    path.quadTo(w * 0.28, h - 2, w * 0.28, h - 8)
    path.closeSubpath()
    return path


def _cuvette(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(QRectF(6, 4, w - 12, h - 8), 3, 3)
    return path


def _boat(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(w * 0.12, 3)
    path.lineTo(w * 0.88, 3)
    path.lineTo(w * 0.96, h - 4)
    path.lineTo(w * 0.04, h - 4)
    path.closeSubpath()
    return path


def _pear(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(w * 0.40, 0)
    path.lineTo(w * 0.60, 0)
    path.lineTo(w * 0.60, h * 0.20)
    path.cubicTo(w * 0.98, h * 0.34, w * 0.98, h * 0.94, w * 0.5, h * 0.98)
    path.cubicTo(w * 0.02, h * 0.94, w * 0.02, h * 0.34, w * 0.40, h * 0.20)
    path.closeSubpath()
    return path


def _two_neck(w: float, h: float) -> QPainterPath:
    return _round_flask(w, h)


def _syringe(w: float, h: float) -> QPainterPath:
    barrel = QPainterPath()
    barrel.addRoundedRect(QRectF(w * 0.20, h * 0.16, w * 0.64, h * 0.68), 4, 4)
    nozzle = QPainterPath()
    nozzle.addRect(QRectF(w * 0.84, h * 0.42, w * 0.14, h * 0.16))
    rod = QPainterPath()
    rod.addRect(QRectF(0, h * 0.44, w * 0.20, h * 0.12))
    flange = QPainterPath()
    flange.addRect(QRectF(w * 0.17, h * 0.08, w * 0.03, h * 0.84))
    return barrel.united(nozzle).united(rod).united(flange).simplified()


def _adapter(w: float, h: float) -> QPainterPath:
    body = _tube(w, h)
    bulb = QPainterPath()
    bulb.addEllipse(QPointF(w * 0.5, h * 0.34), w * 0.30, h * 0.16)
    return body.united(bulb).simplified()


def _u_tube(w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.moveTo(w * 0.22, 0)
    path.lineTo(w * 0.22, h * 0.58)
    path.cubicTo(w * 0.22, h * 0.94, w * 0.78, h * 0.94, w * 0.78, h * 0.58)
    path.lineTo(w * 0.78, 0)
    path.lineTo(w * 0.64, 0)
    path.lineTo(w * 0.64, h * 0.55)
    path.cubicTo(w * 0.64, h * 0.74, w * 0.36, h * 0.74, w * 0.36, h * 0.55)
    path.lineTo(w * 0.36, 0)
    path.closeSubpath()
    return path


def _column(w: float, h: float) -> QPainterPath:
    tube = _tube(w, h * 0.86)
    tip = QPainterPath()
    tip.addRect(QRectF(w * 0.45, h * 0.86, w * 0.10, h * 0.12))
    stop = QPainterPath()
    stop.addEllipse(QPointF(w * 0.5, h * 0.83), w * 0.18, w * 0.18)
    return tube.united(tip).united(stop).simplified()


BUILDERS = {
    "beaker_250": _beaker,
    "erlenmeyer_250": _erlenmeyer,
    "round_flask": _round_flask,
    "test_tube": _test_tube,
    "grad_cylinder": _cylinder,
    "volumetric_flask": _volumetric,
    "burette": _burette,
    "pipette": _pipette,
    "dewar_flask": _dewar,
    "condenser": _condenser,
    "grinder": _grinder,
    "sep_funnel": _sep_funnel,
    "distillation_head": _distillation_head,
    "petri_dish": _dish, "evap_dish": _dish, "watch_glass": _dish,
    "crystallizing_dish": _dish, "crucible": _dish, "crucible_lid": _dish,
    "ceramic_boat": _boat,
    "filter_funnel": _funnel, "buchner_funnel": _funnel, "thistle_funnel": _funnel,
    "reagent_bottle": _bottle, "weigh_bottle": _bottle, "dropping_bottle": _bottle,
    "gas_washing": _bottle, "gas_bubbler": _bottle, "glass_aspirator": _bottle,
    "pycnometer": _bottle, "ampoule": _bottle, "soxhlet": _bottle,
    "kipp_apparatus": _bottle, "nessler_cylinder": _tube,
    "desiccator": _jar, "bell_jar": _jar, "chromatography_jar": _jar,
    "boiling_tube": _tube, "eudiometer": _tube, "cuvette": _cuvette,
    "chrom_column": _column,
    "drying_tube": _u_tube, "fermentation_lock": _u_tube,
    "florence_flask": _round_flask, "pear_flask": _pear, "two_neck_flask": _two_neck,
    "glass_retort": _round_flask, "dean_stark": _round_flask,
    "gas_syringe": _syringe,
    "stopcock_adapter": _adapter, "vacuum_adapter": _adapter,
    "thermometer_adapter": _adapter, "glass_adapter": _adapter,
    "allihn_condenser": _condenser, "graham_condenser": _condenser,
    "vol_pipette": _pipette, "grad_pipette": _pipette, "pasteur_pipette": _pipette,
    "addition_funnel": _sep_funnel,
}

_CACHE: dict[tuple[str, int, int], QPainterPath] = {}


def glass_path(type_id: str, width: float, height: float) -> QPainterPath:
    key = (type_id, int(width), int(height))
    cached = _CACHE.get(key)
    if cached is not None:
        return cached
    builder = BUILDERS.get(type_id)
    if builder is None:
        path = QPainterPath()
        path.addRoundedRect(QRectF(2, 2, width - 4, height - 4), 6, 6)
    else:
        path = builder(float(width), float(height))
    _CACHE[key] = path
    return path


def liquid_path(type_id: str, width: float, height: float, fill_ratio: float) -> QPainterPath:
    """The part of the glass below the fill line."""
    if fill_ratio <= 0:
        return QPainterPath()
    ratio = max(0.0, min(0.99, fill_ratio))
    # the bottom 6 px of the bounding box is shadow/foot; keep the liquid inside
    usable_top = 4.0
    usable_bottom = height - 3.0
    surface = usable_bottom - (usable_bottom - usable_top) * ratio
    cut = QPainterPath()
    cut.addRect(QRectF(-2, surface, width + 4, height - surface + 2))
    return glass_path(type_id, width, height).intersected(cut)


def surface_height(height: float, fill_ratio: float) -> float:
    ratio = max(0.0, min(0.99, fill_ratio))
    return (height - 3.0) - (height - 7.0) * ratio


def port_point(type_id: str, name: str, x: float, y: float, width: float, height: float) -> QPointF:
    from chemcore.apparatus import port_anchor

    fx, fy = port_anchor(type_id, name)
    return QPointF(x + fx * width, y + fy * height)
