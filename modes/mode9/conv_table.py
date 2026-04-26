# conv_table.py
# -------------
# Unit conversion table for Mode 9 CONV subsystem (F8).
# Source: NIST Special Publication 811 (2008), as in Casio fx-580VN X.
#
# Structure:
#   CONV_GROUPS: list of (group_name, [
#       (label, func_name, from_unit, to_unit, factor_or_tuple), ...
#   ])
#
# func_name: inserted into buffer as postfix operator, e.g. "in->cm"
#            user writes: 10in->cm  →  evaluates as  10 * 2.54
#
# Conversion formula:
#   - float (a,b):  result = value * factor
#   - tuple (a, b): result = value * a + b  (temperature only)

CONV_GROUPS = [
    ("Length", [
        ("in  -> cm",  "in->cm",    "in",      "cm",     2.54),
        ("cm  -> in",  "cm->in",    "cm",      "in",     1 / 2.54),
        ("ft  -> m",   "ft->m",     "ft",      "m",      0.3048),
        ("m   -> ft",  "m->ft",     "m",       "ft",     1 / 0.3048),
        ("yd  -> m",   "yd->m",     "yd",      "m",      0.9144),
        ("m   -> yd",  "m->yd",     "m",       "yd",     1 / 0.9144),
        ("mile-> km",  "mile->km",  "mile",    "km",     1.609344),
        ("km  -> mile","km->mile",  "km",      "mile",   1 / 1.609344),
        ("nmi -> m",   "nmi->m",    "n mile",  "m",      1852.0),
        ("m   -> nmi", "m->nmi",    "m",       "n mile", 1 / 1852.0),
        ("pc  -> km",  "pc->km",    "pc",      "km",     3.085677581e13),
        ("km  -> pc",  "km->pc",    "km",      "pc",     1 / 3.085677581e13),
    ]),
    ("Area", [
        ("acre-> m2",  "acre->m2",  "acre",    "m2",     4046.8564224),
        ("m2  -> acre","m2->acre",  "m2",      "acre",   1 / 4046.8564224),
    ]),
    ("Volume", [
        ("galUS-> L",  "galUS->L",  "gal(US)", "L",      3.785411784),
        ("L -> galUS", "L->galUS",  "L",       "gal(US)", 1 / 3.785411784),
        ("galUK-> L",  "galUK->L",  "gal(UK)", "L",      4.54609),
        ("L -> galUK", "L->galUK",  "L",       "gal(UK)", 1 / 4.54609),
    ]),
    ("Velocity", [
        ("kmh -> ms",  "kmh->ms",   "km/h",    "m/s",    1 / 3.6),
        ("ms  -> kmh", "ms->kmh",   "m/s",     "km/h",   3.6),
    ]),
    ("Mass", [
        ("oz  -> g",   "oz->g",     "oz",      "g",      28.349523125),
        ("g   -> oz",  "g->oz",     "g",       "oz",     1 / 28.349523125),
        ("lb  -> kg",  "lb->kg",    "lb",      "kg",     0.45359237),
        ("kg  -> lb",  "kg->lb",    "kg",      "lb",     1 / 0.45359237),
    ]),
    ("Pressure", [
        ("atm  -> Pa",   "atm->Pa",   "atm",     "Pa",     101325.0),
        ("Pa   -> atm",  "Pa->atm",   "Pa",      "atm",    1 / 101325.0),
        ("mmHg -> Pa",   "mmHg->Pa",  "mmHg",    "Pa",     133.322387415),
        ("Pa  -> mmHg",  "Pa->mmHg",  "Pa",      "mmHg",   1 / 133.322387415),
        ("kgcm2->Pa",    "kgcm2->Pa", "kgf/cm2", "Pa",     98066.5),
        ("Pa->kgcm2",    "Pa->kgcm2", "Pa",      "kgf/cm2",1 / 98066.5),
        ("psi -> kPa",   "psi->kPa",  "lbf/in2", "kPa",   6.894757),
        ("kPa -> psi",   "kPa->psi",  "kPa",     "lbf/in2",1 / 6.894757),
    ]),
    ("Power", [
        ("hp  -> kW",    "hp->kW",    "hp",      "kW",     0.74569987158227022),
        ("kW  -> hp",    "kW->hp",    "kW",      "hp",     1 / 0.74569987158227022),
    ]),
    ("Energy", [
        ("kgm -> J",     "kgm->J",    "kgf·m",   "J",      9.80665),
        ("J   -> kgm",   "J->kgm",    "J",       "kgf·m",  1 / 9.80665),
        ("J   -> cal",   "J->cal",    "J",       "cal",    1 / 4.18580),
        ("cal -> J",     "cal->J",    "cal",     "J",      4.18580),
    ]),
    ("Temperature", [
        ("F   -> C",     "F->C",      "°F",      "°C",     (5/9, -160/9)),
        ("C   -> F",     "C->F",      "°C",      "°F",     (9/5,  32.0)),
    ]),
]


def convert(value: float, group_idx: int, conv_idx: int) -> float:
    """
    Apply a unit conversion.

    Args:
        value:     The number to convert.
        group_idx: 0-based index into CONV_GROUPS.
        conv_idx:  0-based index into the group's conversion list.

    Returns:
        Converted float value.

    Raises:
        ValueError: if indices are out of range.
    """
    if group_idx < 0 or group_idx >= len(CONV_GROUPS):
        raise ValueError(f"Invalid group index: {group_idx}")

    _, entries = CONV_GROUPS[group_idx]

    if conv_idx < 0 or conv_idx >= len(entries):
        raise ValueError(f"Invalid conversion index: {conv_idx}")

    _label, _func, _from, _to, factor = entries[conv_idx]

    return _apply_factor(value, factor)


# Flat lookup: func_name -> factor  (used by calc_eval)
CONV_FACTORS: dict = {
    entry[1]: entry[4]
    for _, entries in CONV_GROUPS
    for entry in entries
}


def convert_by_name(value: float, func_name: str) -> float:
    """
    Apply a unit conversion by func_name (e.g. "in->cm").
    Used by calc_eval when evaluating postfix CONV operators.

    Raises:
        ValueError: if func_name is unknown.
    """
    if func_name not in CONV_FACTORS:
        raise ValueError(f"Math ERROR: unknown conversion '{func_name}'")
    return _apply_factor(value, CONV_FACTORS[func_name])


def _apply_factor(value: float, factor) -> float:
    """Apply a conversion factor (float or affine tuple)."""
    if isinstance(factor, tuple):
        a, b = factor
        return value * a + b
    return value * factor
