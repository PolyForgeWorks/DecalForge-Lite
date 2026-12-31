# SPDX-License-Identifier: GPL-3.0-or-later

"""6 core curved-surface procedural decals for DecalForge Lite v2.0."""

DECAL_PRESETS = {
    "HEX_BOLT": {
        "label": "Hex Socket Bolt",
        "category": "Fasteners",
        "description": "Recessed hexagonal socket bolt with beveled metallic rim",
        "scale": 0.14,
        "depth": 0.90,
        "color": (0.28, 0.30, 0.34, 1.0),
        "accent": (0.06, 0.07, 0.09, 1.0),
        "metallic": 0.88,
        "roughness": 0.30,
        "match_host": True,
    },
    "PHILLIPS_SCREW": {
        "label": "Countersunk Screw",
        "category": "Fasteners",
        "description": "Precision countersunk cross-slot industrial screw head",
        "scale": 0.12,
        "depth": 0.85,
        "color": (0.36, 0.38, 0.42, 1.0),
        "accent": (0.05, 0.06, 0.08, 1.0),
        "metallic": 0.90,
        "roughness": 0.26,
        "match_host": True,
    },
    "VENT_SLOTS": {
        "label": "Cooling Vent Slots",
        "category": "Panels",
        "description": "Recessed horizontal industrial cooling louvers / intake vents",
        "scale": 0.34,
        "depth": 0.95,
        "color": (0.22, 0.24, 0.28, 1.0),
        "accent": (0.025, 0.03, 0.04, 1.0),
        "metallic": 0.72,
        "roughness": 0.38,
        "match_host": True,
    },
    "PANEL_SEAM": {
        "label": "Armor Panel Seam",
        "category": "Panels",
        "description": "Crisp recessed armor plating groove with beveled edges",
        "scale": 0.42,
        "depth": 0.82,
        "color": (0.24, 0.26, 0.30, 1.0),
        "accent": (0.03, 0.035, 0.045, 1.0),
        "metallic": 0.65,
        "roughness": 0.40,
        "match_host": True,
    },
    "ACCESS_HATCH": {
        "label": "Maintenance Hatch",
        "category": "Panels",
        "description": "Beveled rectangular service panel with 4 corner fasteners",
        "scale": 0.38,
        "depth": 0.92,
        "color": (0.26, 0.29, 0.33, 1.0),
        "accent": (0.04, 0.05, 0.06, 1.0),
        "metallic": 0.75,
        "roughness": 0.36,
        "match_host": True,
    },
    "TECH_PORT": {
        "label": "Sci-Fi Power Socket",
        "category": "Sci-Fi",
        "description": "Circular recessed data/power port with concentric locking ring",
        "scale": 0.22,
        "depth": 0.92,
        "color": (0.22, 0.25, 0.30, 1.0),
        "accent": (0.04, 0.05, 0.07, 1.0),
        "metallic": 0.85,
        "roughness": 0.28,
        "match_host": True,
    },
}

PRESET_KEYS = list(DECAL_PRESETS.keys())

DECAL_ITEMS = [
    (k, f"{v['label']} ({v['category']})", v["description"])
    for k, v in DECAL_PRESETS.items()
]
