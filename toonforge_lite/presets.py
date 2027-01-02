# SPDX-License-Identifier: GPL-3.0-or-later

"""Free NPR presets included in ToonForge Lite v2.0 (Japanese Cel Anime & Ghibli Painterly)."""

PRESETS = {
    "CEL_ANIME": {
        "label": "Japanese Cel Anime",
        "description": "Crisp 3-band anime cel shading with hue-shifted cool-indigo shadows, light-color preservation & lit rim",
        "shadow_tint": (0.44, 0.34, 0.66, 1.0),
        "deep_shadow_tint": (0.18, 0.12, 0.38, 1.0),
        "highlight_tint": (1.0, 0.99, 0.94, 1.0),
        "light_color_tint": 0.68,
        "shadow_threshold": 0.44,
        "shadow_softness": 0.014,
        "deep_threshold": 0.16,
        "brush_strength": 0.0,
        "brush_scale": 6.0,
        "rim_strength": 0.85,
        "rim_width": 0.28,
        "rim_softness": 0.025,
        "rim_color": (1.0, 0.97, 0.85, 1.0),
        "spec_strength": 0.78,
        "spec_size": 0.18,
        "spec_softness": 0.015,
        "spec_color": (1.0, 0.99, 0.95, 1.0),
        "ao_strength": 0.35,
        "outline_color": (0.10, 0.05, 0.16, 1.0),
        "outline_thickness": 0.008,
    },
    "GHIBLI_PAINTERLY": {
        "label": "Ghibli Painterly",
        "description": "Warm sunlit gouache highlights, lush cool-teal shadows & smooth painterly brush breakup",
        "shadow_tint": (0.34, 0.50, 0.66, 1.0),
        "deep_shadow_tint": (0.16, 0.25, 0.44, 1.0),
        "highlight_tint": (1.0, 0.96, 0.82, 1.0),
        "light_color_tint": 0.82,
        "shadow_threshold": 0.44,
        "shadow_softness": 0.18,
        "deep_threshold": 0.16,
        "brush_strength": 0.16,
        "brush_scale": 4.2,
        "rim_strength": 0.58,
        "rim_width": 0.34,
        "rim_softness": 0.14,
        "rim_color": (1.0, 0.92, 0.66, 1.0),
        "spec_strength": 0.28,
        "spec_size": 0.24,
        "spec_softness": 0.14,
        "spec_color": (1.0, 0.96, 0.84, 1.0),
        "ao_strength": 0.42,
        "outline_color": (0.20, 0.13, 0.09, 1.0),
        "outline_thickness": 0.006,
    },
}

PRESET_ITEMS = [
    (key, data["label"], data["description"])
    for key, data in PRESETS.items()
]
