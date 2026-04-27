"""
Design Presets for AI HTML Letter Generator
Teklini Technologies — github.com/bmcouma

Controls all variation parameters injected into Claude prompts.
Claude styles within these constraints. It never defines structure.
"""

COLOR_PALETTES = [
    {
        "name": "Midnight Corporate",
        "primary": "#0f172a",
        "secondary": "#1e293b",
        "accent": "#3b82f6",
        "highlight": "#60a5fa",
        "bg": "#f8fafc",
        "text": "#1e293b",
        "muted": "#64748b",
    },
    {
        "name": "Forest Executive",
        "primary": "#14532d",
        "secondary": "#166534",
        "accent": "#16a34a",
        "highlight": "#4ade80",
        "bg": "#f0fdf4",
        "text": "#15803d",
        "muted": "#6b7280",
    },
    {
        "name": "Slate Premium",
        "primary": "#1e1b4b",
        "secondary": "#312e81",
        "accent": "#6366f1",
        "highlight": "#a5b4fc",
        "bg": "#fafafa",
        "text": "#312e81",
        "muted": "#9ca3af",
    },
    {
        "name": "Crimson Authority",
        "primary": "#7f1d1d",
        "secondary": "#991b1b",
        "accent": "#dc2626",
        "highlight": "#fca5a5",
        "bg": "#fff7f7",
        "text": "#1c1917",
        "muted": "#78716c",
    },
    {
        "name": "Ocean Depth",
        "primary": "#0c4a6e",
        "secondary": "#075985",
        "accent": "#0284c7",
        "highlight": "#38bdf8",
        "bg": "#f0f9ff",
        "text": "#0c4a6e",
        "muted": "#64748b",
    },
    {
        "name": "Charcoal Minimal",
        "primary": "#18181b",
        "secondary": "#27272a",
        "accent": "#71717a",
        "highlight": "#d4d4d8",
        "bg": "#ffffff",
        "text": "#18181b",
        "muted": "#a1a1aa",
    },
    {
        "name": "Amber Business",
        "primary": "#78350f",
        "secondary": "#92400e",
        "accent": "#d97706",
        "highlight": "#fcd34d",
        "bg": "#fffbeb",
        "text": "#1c1917",
        "muted": "#78716c",
    },
    {
        "name": "Teal Modern",
        "primary": "#134e4a",
        "secondary": "#115e59",
        "accent": "#0d9488",
        "highlight": "#5eead4",
        "bg": "#f0fdfa",
        "text": "#134e4a",
        "muted": "#6b7280",
    },
]

FONT_PAIRS = [
    {"heading": "Playfair Display", "body": "Source Sans Pro", "style": "editorial"},
    {"heading": "Montserrat", "body": "Open Sans", "style": "modern-corporate"},
    {"heading": "Merriweather", "body": "Lato", "style": "classic-professional"},
    {"heading": "Raleway", "body": "Nunito", "style": "clean-contemporary"},
    {"heading": "Libre Baskerville", "body": "Roboto", "style": "authoritative"},
    {"heading": "Josefin Sans", "body": "PT Sans", "style": "minimal-geometric"},
    {"heading": "Cormorant Garamond", "body": "Poppins", "style": "luxury-editorial"},
    {"heading": "DM Serif Display", "body": "DM Sans", "style": "refined-modern"},
]

LAYOUT_STYLES = [
    "centered-card",       # Letter floats on bg as a centered card
    "full-bleed",          # Sections stretch edge to edge
    "left-accented",       # Colored left border accent throughout
    "boxed-sections",      # Each section is its own card/box
    "minimal-clean",       # Maximum whitespace, minimal decoration
    "layered-depth",       # Subtle shadows and depth between sections
]

BUTTON_STYLES = [
    "pill-solid",          # Fully rounded, solid fill
    "sharp-solid",         # Square corners, bold fill
    "outline-bold",        # Transparent with strong border
    "gradient-primary",    # Left-to-right gradient using palette
    "shadow-lifted",       # Solid fill with elevated shadow
    "underline-link",      # Text-style button with underline
]

SPACING_SCALES = {
    "compact":   {"section_padding": "32px 40px", "element_gap": "16px", "line_height": "1.5"},
    "balanced":  {"section_padding": "48px 56px", "element_gap": "24px", "line_height": "1.65"},
    "spacious":  {"section_padding": "72px 80px", "element_gap": "36px", "line_height": "1.8"},
}

STEP_LAYOUTS = [
    "numbered-cards",      # Three cards with large numbers
    "icon-row",            # Horizontal row with icons and labels
    "timeline-vertical",   # Vertical numbered timeline
    "highlighted-blocks",  # Colored block backgrounds per step
    "bordered-list",       # Left-bordered stacked list
    "split-grid",          # 3-column responsive grid
]

HEADER_HEIGHTS = ["compact", "standard", "tall"]

GERMAN_STREET_PREFIXES = [
    "Hauptstraße", "Bahnhofstraße", "Gartenweg", "Kirchgasse",
    "Lindenallee", "Rosenweg", "Bergstraße", "Marktplatz",
    "Schillerstraße", "Goetheweg", "Friedrichstraße", "Mozartstraße",
    "Kantstraße", "Bismarckstraße", "Wilhelmstraße", "Beethovenstraße",
]

GERMAN_CITIES = [
    ("10115", "Berlin"), ("20095", "Hamburg"), ("80331", "München"),
    ("50667", "Köln"), ("60311", "Frankfurt am Main"), ("70173", "Stuttgart"),
    ("40213", "Düsseldorf"), ("28195", "Bremen"), ("30159", "Hannover"),
    ("04109", "Leipzig"), ("01067", "Dresden"), ("90402", "Nürnberg"),
    ("44135", "Dortmund"), ("45127", "Essen"), ("48143", "Münster"),
]

GERMAN_COMPANY_SUFFIXES = [
    "GmbH", "AG", "GmbH & Co. KG", "Verwaltungs GmbH",
    "Beteiligungs GmbH", "Handels GmbH", "Dienstleistungs GmbH",
]

GERMAN_COMPANY_ROOTS = [
    "Hoffmann", "Becker", "Schäfer", "Fischer", "Müller",
    "Steinberg", "Waldmann", "Brandt", "Hartmann", "Richter",
    "Krause", "Lange", "Werner", "Gruber", "Schneider",
]

GERMAN_COMPANY_DESCRIPTORS = [
    "International", "Consulting", "Solutions", "Partners",
    "Capital", "Ventures", "Holdings", "Management", "Services",
]
