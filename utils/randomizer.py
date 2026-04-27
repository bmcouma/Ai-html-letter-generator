"""
Design Randomizer — Teklini Technologies
Builds a controlled, unique design configuration for each letter generation.
Claude receives this config. It styles within it. It never invents structure.
"""

import random
import string
from config.design_presets import (
    COLOR_PALETTES, FONT_PAIRS, LAYOUT_STYLES, BUTTON_STYLES,
    SPACING_SCALES, STEP_LAYOUTS, HEADER_HEIGHTS,
    GERMAN_STREET_PREFIXES, GERMAN_CITIES,
    GERMAN_COMPANY_SUFFIXES, GERMAN_COMPANY_ROOTS, GERMAN_COMPANY_DESCRIPTORS,
)


def build_design_config(
    color_preference: str = None,
    layout_preference: str = None,
    spacing_preference: str = None,
) -> dict:
    """
    Builds a complete design configuration dictionary.
    Optional preferences constrain the randomness without eliminating variation.
    """
    palette = _pick_palette(color_preference)
    spacing_key = spacing_preference if spacing_preference in SPACING_SCALES else random.choice(list(SPACING_SCALES.keys()))
    font = random.choice(FONT_PAIRS)
    layout = layout_preference if layout_preference in LAYOUT_STYLES else random.choice(LAYOUT_STYLES)

    return {
        "palette": palette,
        "font": font,
        "layout": layout,
        "button_style": random.choice(BUTTON_STYLES),
        "spacing": {**SPACING_SCALES[spacing_key], "scale_name": spacing_key},
        "step_layout": random.choice(STEP_LAYOUTS),
        "header_height": random.choice(HEADER_HEIGHTS),
        "border_radius": random.choice(["0px", "4px", "8px", "12px", "20px"]),
        "shadow_intensity": random.choice(["none", "subtle", "medium", "pronounced"]),
        "decoration_style": random.choice(["plain", "geometric", "gradient-accent", "rule-lines", "dot-pattern"]),
        "german_address": _generate_german_address(),
        "company_info": _generate_company_info(),
    }


def _pick_palette(preference: str) -> dict:
    if preference:
        pref_lower = preference.lower()
        matched = [p for p in COLOR_PALETTES if pref_lower in p["name"].lower()]
        if matched:
            return random.choice(matched)
    return random.choice(COLOR_PALETTES)


def _generate_german_address() -> dict:
    street = random.choice(GERMAN_STREET_PREFIXES)
    house_number = random.randint(1, 180)
    postcode, city = random.choice(GERMAN_CITIES)

    return {
        "street": f"{street} {house_number}",
        "postcode": postcode,
        "city": city,
        "country": "Deutschland",
    }


def _generate_company_info() -> dict:
    root = random.choice(GERMAN_COMPANY_ROOTS)
    descriptor = random.choice(GERMAN_COMPANY_DESCRIPTORS)
    suffix = random.choice(GERMAN_COMPANY_SUFFIXES)
    company_name = f"{root} {descriptor} {suffix}"

    reg_number = "HRB " + "".join([str(random.randint(0, 9)) for _ in range(6)])
    tax_number = "DE" + "".join([str(random.randint(0, 9)) for _ in range(9)])

    return {
        "company_name": company_name,
        "registration": reg_number,
        "tax_id": tax_number,
        "founded": random.randint(1985, 2018),
    }


def config_summary(config: dict) -> str:
    """Returns a human-readable summary of a design config for logging."""
    p = config["palette"]
    f = config["font"]
    return (
        f"Palette: {p['name']} | Font: {f['heading']}/{f['body']} | "
        f"Layout: {config['layout']} | Steps: {config['step_layout']} | "
        f"Spacing: {config['spacing']['scale_name']} | Button: {config['button_style']}"
    )
