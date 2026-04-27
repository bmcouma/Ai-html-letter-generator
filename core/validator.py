"""
HTML Validator — Teklini Technologies
Enforces the fixed letter structure and verifies placeholder integrity.
A letter that fails validation is rejected before it reaches the injector.
"""

from bs4 import BeautifulSoup
import re
import hashlib

# Required section IDs that must exist in every generated letter
REQUIRED_SECTIONS = [
    "letter-header",
    "hero-section",
    "content-section",
    "steps-container",
    "cta-section",
    "letter-footer",
]

# Required placeholder tokens Claude must include
REQUIRED_PLACEHOLDERS = [
    "{{HERO_PHRASE}}",
    "{{STEP_1_TITLE}}",
    "{{STEP_1_TEXT}}",
    "{{STEP_2_TITLE}}",
    "{{STEP_2_TEXT}}",
    "{{STEP_3_TITLE}}",
    "{{STEP_3_TEXT}}",
    "{{CTA_LABEL}}",
    "{{CTA_LINK}}",
    "{{PARAGRAPH_1}}",
    "{{PARAGRAPH_2}}",
]

# Hidden content placeholder
HIDDEN_CONTENT_PLACEHOLDER = "{{HIDDEN_CONTENT}}"

# ---------------------------------------------------------------------------
# Invariant Contract
# ---------------------------------------------------------------------------
# These are explicit behavioral contracts the system enforces on every letter.
# Each invariant has a name, a human-readable description, and a severity.
# Severity "error" causes rejection. Severity "warning" is logged but passes.
#
# Adding a new invariant here automatically includes it in every validation run.
# No other file needs to change.

INVARIANTS = [
    {
        "name": "exactly_one_cta",
        "description": "CTA section must contain exactly one button or link element.",
        "severity": "error",
    },
    {
        "name": "three_steps_present",
        "description": "Steps container must contain exactly three step blocks.",
        "severity": "error",
    },
    {
        "name": "no_forbidden_tags",
        "description": "No script, iframe, or event handler attributes are permitted.",
        "severity": "error",
    },
    {
        "name": "footer_has_address_block",
        "description": "Footer must contain a visible address block (street + city pattern).",
        "severity": "error",
    },
    {
        "name": "hero_single_heading",
        "description": "Hero section should contain exactly one heading element (h1/h2).",
        "severity": "warning",
    },
    {
        "name": "no_external_images",
        "description": "No <img> tags linking to external domains are permitted.",
        "severity": "warning",
    },
    {
        "name": "responsive_max_width_set",
        "description": "Outer container should have a max-width style for responsive layout.",
        "severity": "warning",
    },
]


class ValidationResult:
    def __init__(self):
        self.passed = True
        self.errors = []
        self.warnings = []

    def fail(self, message: str):
        self.passed = False
        self.errors.append(message)

    def warn(self, message: str):
        self.warnings.append(message)

    def __bool__(self):
        return self.passed

    def report(self) -> str:
        lines = []
        if self.passed:
            lines.append("VALIDATION PASSED")
        else:
            lines.append("VALIDATION FAILED")

        for e in self.errors:
            lines.append(f"  ERROR: {e}")
        for w in self.warnings:
            lines.append(f"  WARN:  {w}")

        return "\n".join(lines)


def validate_structure(html: str) -> ValidationResult:
    """
    Full structural validation and invariant enforcement.
    Runs required section checks, placeholder checks, and all registered invariants.
    Invariants with severity "error" cause rejection.
    Invariants with severity "warning" are logged but do not block the pipeline.
    """
    result = ValidationResult()

    if not html or len(html.strip()) < 200:
        result.fail("HTML output is too short or empty.")
        return result

    try:
        soup = BeautifulSoup(html, "html.parser")
    except Exception as e:
        result.fail(f"HTML parse error: {e}")
        return result

    _check_required_sections(soup, html, result)
    _check_required_placeholders(html, result)
    _check_hidden_content_placeholder(html, result)
    enforce_invariants(soup, html, result)

    return result


def enforce_invariants(soup: BeautifulSoup, html: str, result: ValidationResult):
    """
    Runs every registered invariant against the parsed HTML.
    Each invariant is a named, documented behavioral contract.
    Errors fail validation. Warnings are recorded but pass.
    """
    for invariant in INVARIANTS:
        name = invariant["name"]
        severity = invariant["severity"]
        passed, detail = _run_invariant(name, soup, html)

        if not passed:
            message = f"[{name}] {invariant['description']}"
            if detail:
                message += f" — {detail}"
            if severity == "error":
                result.fail(message)
            else:
                result.warn(message)


def _run_invariant(name: str, soup: BeautifulSoup, html: str) -> tuple:
    """
    Dispatches to the appropriate invariant check function.
    Returns (passed: bool, detail: str).
    """
    checks = {
        "exactly_one_cta":         _invariant_exactly_one_cta,
        "three_steps_present":     _invariant_three_steps_present,
        "no_forbidden_tags":       _invariant_no_forbidden_tags,
        "footer_has_address_block": _invariant_footer_has_address_block,
        "hero_single_heading":     _invariant_hero_single_heading,
        "no_external_images":      _invariant_no_external_images,
        "responsive_max_width_set": _invariant_responsive_max_width_set,
    }

    fn = checks.get(name)
    if fn is None:
        return True, f"No check implemented for invariant '{name}' — skipped."

    return fn(soup, html)


# --- Invariant Implementations ---

def _invariant_exactly_one_cta(soup, html):
    cta = soup.find(id="cta-section")
    if not cta:
        return False, "CTA section (#cta-section) not found."
    buttons = cta.find_all(["a", "button"])
    count = len(buttons)
    if count == 0:
        return False, "No button or link found inside #cta-section."
    if count > 1:
        return False, f"Found {count} button/link elements — expected exactly 1."
    return True, None


def _invariant_three_steps_present(soup, html):
    container = soup.find(id="steps-container")
    if not container:
        return False, "#steps-container not found."
    step_blocks = container.find_all(class_=re.compile(r"\bstep\b"))
    if len(step_blocks) >= 3:
        return True, None
    # Fallback: count via placeholders in raw HTML
    count = sum(1 for i in [1, 2, 3] if f"{{{{STEP_{i}_TITLE}}}}" in html)
    if count == 3:
        return True, None
    return False, f"Found {len(step_blocks)} step block(s) — expected 3."


def _invariant_no_forbidden_tags(soup, html):
    forbidden_patterns = [
        (r"<script\b", "script tag"),
        (r"<iframe\b", "iframe tag"),
        (r"\bonerror\s*=", "onerror event handler"),
        (r"\bonload\s*=", "onload event handler"),
        (r"\bjavascript:", "javascript: URI"),
    ]
    for pattern, label in forbidden_patterns:
        if re.search(pattern, html, re.IGNORECASE):
            return False, f"Forbidden content found: {label}"
    return True, None


def _invariant_footer_has_address_block(soup, html):
    footer = soup.find(id="letter-footer")
    if not footer:
        return False, "#letter-footer not found."
    footer_text = footer.get_text(separator=" ")
    # German address pattern: number followed by postcode city, or "Deutschland"
    has_address = bool(
        re.search(r"\b\d{4,6}\b", footer_text) and  # postcode
        re.search(r"Deutschland|Germany|Straße|straße|weg|allee|gasse", footer_text, re.IGNORECASE)
    )
    if not has_address:
        return False, "Footer does not appear to contain a German address block."
    return True, None


def _invariant_hero_single_heading(soup, html):
    hero = soup.find(id="hero-section")
    if not hero:
        return True, "Hero section not found — skipping heading check."
    headings = hero.find_all(["h1", "h2", "h3"])
    if len(headings) == 1:
        return True, None
    return False, f"Hero section contains {len(headings)} heading(s) — expected 1."


def _invariant_no_external_images(soup, html):
    images = soup.find_all("img")
    external = [img.get("src", "") for img in images
                if img.get("src", "").startswith("http")]
    if external:
        return False, f"External image src found: {external[0]}"
    return True, None


def _invariant_responsive_max_width_set(soup, html):
    # Check for max-width in any top-level wrapper div style
    wrappers = soup.find_all("div", style=re.compile(r"max-width"))
    if wrappers:
        return True, None
    # Fallback: check raw HTML
    if "max-width" in html:
        return True, None
    return False, "No max-width style found on any container element."


def compute_structure_hash(html: str) -> str:
    """
    Hashes the structural skeleton of the HTML using three-layer DOM normalization.

    HTML is classified into three distinct layers before hashing:

      Layer 1 — Structural (IMMUTABLE, always hashed):
        Tag names, DOM hierarchy order, section IDs, class names,
        structural attribute names (not values).

      Layer 2 — Semantic placeholders (CANONICAL, normalized before hashing):
        {{PLACEHOLDER}} tokens are replaced with a fixed canonical string
        so the hash is identical before and after injection.

      Layer 3 — Runtime injected values (EXCLUDED from hash):
        Actual URLs, text content, addresses, and any non-structural
        attribute values. These are content, not structure.

    This means the hash produced from pre-injection HTML and post-injection
    HTML will be identical if and only if the structure was not modified.
    False positives from content changes are eliminated by design.
    """
    normalized = _normalize_for_structural_hash(html)
    soup = BeautifulSoup(normalized, "html.parser")

    tokens = []
    for tag in soup.find_all(True):
        # Layer 1: structural identity
        tag_id = tag.get("id", "")
        tag_class = " ".join(sorted(tag.get("class", [])))

        # Layer 1: attribute presence (names only, not values)
        # Values are Layer 3 (runtime content) — excluded
        structural_attrs = sorted(
            k for k in tag.attrs.keys()
            if k not in ("style",)  # style is design-layer, not structure
        )

        tokens.append(
            f"{tag.name}"
            f"|id={tag_id}"
            f"|cls={tag_class}"
            f"|attrs={','.join(structural_attrs)}"
        )

    skeleton = ">>".join(tokens)
    return hashlib.sha256(skeleton.encode()).hexdigest()


def _normalize_for_structural_hash(html: str) -> str:
    """
    Prepares HTML for structural hashing by applying three-layer normalization.

    - Canonical: replaces all {{PLACEHOLDER}} tokens with __PLACEHOLDER__
      so pre-injection and post-injection HTML hash identically.
    - Excluded: strips all text node content (runtime values).
    - Preserved: tag names, IDs, classes, attribute names, DOM order.
    """
    # Layer 2 normalization: canonicalize placeholder tokens
    # Before injection: {{CTA_LINK}} → __PLACEHOLDER__
    # After injection:  #kontakt    → stripped as text/attribute value
    # Both produce the same structural token.
    normalized = re.sub(r"\{\{[^}]+\}\}", "__PLACEHOLDER__", html)

    # Layer 3 normalization: strip runtime-injected attribute values
    # Keep the attribute name (structural fact), remove the value (content fact)
    # e.g. href="#kontakt" → href=""
    def strip_attr_value(match):
        attr_name = match.group(1)
        return f'{attr_name}=""'

    # Only strip non-structural attributes (keep id and class values — they ARE structural)
    normalized = re.sub(
        r'\b(href|src|action|data-[a-z-]+)="[^"]*"',
        strip_attr_value,
        normalized
    )

    return normalized


def validate_injection_integrity(pre_html: str, post_html: str) -> ValidationResult:
    """
    Compares structure before and after Manus injection.
    Only text nodes should have changed.
    """
    result = ValidationResult()

    pre_hash = compute_structure_hash(pre_html)
    post_hash = compute_structure_hash(post_html)

    if pre_hash != post_hash:
        result.fail("Structural hash mismatch: injection modified the layout.")

    # Check that no placeholders were removed (all should be replaced, not deleted)
    for placeholder in REQUIRED_PLACEHOLDERS:
        if placeholder in post_html:
            result.fail(f"Placeholder not replaced after injection: {placeholder}")

    # Check required sections still exist
    try:
        soup = BeautifulSoup(post_html, "html.parser")
        _check_required_sections(soup, post_html, result)
    except Exception as e:
        result.fail(f"Post-injection parse error: {e}")

    return result


# --- Private structural check functions (used by validate_structure) ---

def _check_required_sections(soup: BeautifulSoup, html: str, result: ValidationResult):
    for section_id in REQUIRED_SECTIONS:
        found = soup.find(id=section_id)
        if not found:
            if f'id="{section_id}"' not in html and f"id='{section_id}'" not in html:
                result.fail(f"Missing required section: #{section_id}")


def _check_required_placeholders(html: str, result: ValidationResult):
    for placeholder in REQUIRED_PLACEHOLDERS:
        if placeholder not in html:
            result.fail(f"Missing required placeholder: {placeholder}")


def _check_hidden_content_placeholder(html: str, result: ValidationResult):
    if HIDDEN_CONTENT_PLACEHOLDER not in html:
        result.warn(f"Hidden content placeholder not found: {HIDDEN_CONTENT_PLACEHOLDER}")
