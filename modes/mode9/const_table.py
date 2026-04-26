# const_table.py
# --------------
# Scientific constants for Mode 9 CONST subsystem (Ctrl+7).
# Source: CODATA 2014, as built into Casio fx-580VN X.
#
# Structure:
#   CONST_GROUPS: list of (group_name, [(symbol, description, value), ...])
#
# 'symbol' is what gets inserted into the expression buffer.
# 'value'  is the float value used when evaluating the symbol.

CONST_GROUPS = [
    ("Universal", [
        ("h",      "Planck constant",                    6.626070040e-34),
        ("hbar",   "Planck constant / 2pi",              1.054571800e-34),
        ("c0",     "Speed of light in vacuum",           299792458.0),
        ("eps0",   "Electric constant",                  8.854187817e-12),
        ("mu0",    "Magnetic constant",                  1.2566370614e-6),
        ("Z0",     "Characteristic impedance of vacuum", 376.730313461),
        ("G",      "Newtonian gravitational constant",   6.67408e-11),
        ("lP",     "Planck length",                      1.616229e-35),
        ("tP",     "Planck time",                        5.39116e-44),
    ]),
    ("Electromagnetic", [
        ("muN",    "Nuclear magneton",                   5.050783699e-27),
        ("muB",    "Bohr magneton",                      9.274009994e-24),
        ("ec",     "Elementary charge",                  1.6021766208e-19),
        ("phi0",   "Magnetic flux quantum",              2.067833831e-15),
        ("G0",     "Conductance quantum",                7.7480917310e-5),
        ("KJ",     "Josephson constant",                 483597.8525e9),
        ("RK",     "Von Klitzing constant",              25812.8074555),
    ]),
    ("Atomic & Nuclear", [
        ("mp",     "Proton mass",                        1.672621898e-27),
        ("mn",     "Neutron mass",                       1.674927471e-27),
        ("me",     "Electron mass",                      9.10938356e-31),
        ("mmu",    "Muon mass",                          1.883531594e-28),
        ("a0",     "Bohr radius",                        0.52917721067e-10),
        ("alpha",  "Fine-structure constant",            7.2973525664e-3),
        ("re",     "Classical electron radius",          2.8179403227e-15),
        ("lamc",   "Compton wavelength",                 2.4263102367e-12),
        ("gammap", "Proton gyromagnetic ratio",          2.675221900e8),
        ("lamcp",  "Proton Compton wavelength",          1.32140985396e-15),
        ("lamcn",  "Neutron Compton wavelength",         1.31959090481e-15),
        ("Rinf",   "Rydberg constant",                   10973731.568508),
        ("mup",    "Proton magnetic moment",             1.4106067873e-26),
        ("mue",    "Electron magnetic moment",           -928.4764620e-26),
        ("mun",    "Neutron magnetic moment",            -0.96623650e-26),
        ("mumu",   "Muon magnetic moment",               -4.49044826e-26),
        ("mtau",   "Tau mass",                           3.16747e-27),
    ]),
    ("Physico-Chemical", [
        ("u",      "Atomic mass constant",               1.660539040e-27),
        ("F",      "Faraday constant",                   96485.33289),
        ("NA",     "Avogadro constant",                  6.022140857e23),
        ("k",      "Boltzmann constant",                 1.38064852e-23),
        ("Vm",     "Molar volume of ideal gas",          22.710947e-3),
        ("R",      "Molar gas constant",                 8.3144598),
        ("c1",     "First radiation constant",           3.741771790e-16),
        ("c2",     "Second radiation constant",          1.43877736e-2),
        ("sSB",    "Stefan-Boltzmann constant",          5.670367e-8),
    ]),
    ("Adopted Values", [
        ("gn",     "Standard gravity",                   9.80665),
        ("atm",    "Standard atmosphere",                101325.0),
        ("RK90",   "Von Klitzing constant (conv.)",      25812.807),
        ("KJ90",   "Josephson constant (conv.)",         483597.9e9),
    ]),
    ("Other", [
        ("t0",     "Celsius temperature",                273.15),
    ]),
]

# Flat lookup: symbol → value (used by calc_eval to resolve const names)
CONST_VALUES: dict[str, float] = {
    sym: val
    for _, entries in CONST_GROUPS
    for sym, _, val in entries
}
