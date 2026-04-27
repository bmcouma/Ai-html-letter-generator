"""
Content Injector — Handles dynamic content insertion into generated HTML templates.

Abstract injection layer. LocalInjector runs by default.
ManusInjector wraps the Manus.im API as a drop-in replacement.
Swap backends without changing any other system component.
"""

import os
import re
import json
import requests
from abc import ABC, abstractmethod


# --- Abstract Base ---

class ContentInjector(ABC):
    """
    All injectors must implement this interface.
    Input: raw HTML with placeholders.
    Output: HTML with all placeholders replaced by real content.
    The structure, layout, and styling must remain completely unchanged.
    """

    @abstractmethod
    def inject(self, html: str, content: dict) -> str:
        raise NotImplementedError

    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError


# --- Local Injector (Default) ---

class LocalInjector(ContentInjector):
    """
    Fast, deterministic, zero-dependency injection.
    Replaces placeholder tokens with content dictionary values.
    Does not touch anything that is not a registered placeholder.
    """

    PLACEHOLDER_MAP = {
        "{{HERO_PHRASE}}":  "hero_phrase",
        "{{PARAGRAPH_1}}":  "paragraph_1",
        "{{PARAGRAPH_2}}":  "paragraph_2",
        "{{STEP_1_TITLE}}": "step_1_title",
        "{{STEP_1_TEXT}}":  "step_1_text",
        "{{STEP_2_TITLE}}": "step_2_title",
        "{{STEP_2_TEXT}}":  "step_2_text",
        "{{STEP_3_TITLE}}": "step_3_title",
        "{{STEP_3_TEXT}}":  "step_3_text",
        "{{CTA_LABEL}}":    "cta_label",
        "{{CTA_LINK}}":     "cta_link",
        "{{HIDDEN_CONTENT}}": "hidden_content",
    }

    def inject(self, html: str, content: dict) -> str:
        result = html
        for placeholder, key in self.PLACEHOLDER_MAP.items():
            value = content.get(key, "")
            if value:
                result = result.replace(placeholder, str(value))
        return result

    def name(self) -> str:
        return "LocalInjector"


# --- Manus Injector (Optional) ---

class ManusInjector(ContentInjector):
    """
    Wraps the Manus.im API for content injection.
    Sends the full HTML and content payload to Manus.
    Returns the Manus-processed HTML.

    IMPORTANT: Manus must be instructed explicitly NOT to modify layout,
    colors, structure, spacing, or design — only placeholder replacement.
    This is enforced via the system_instruction field in the payload.
    """

    MANUS_ENDPOINT = os.getenv("MANUS_API_ENDPOINT", "https://api.manus.im/v1/inject")
    MANUS_API_KEY = os.getenv("MANUS_API_KEY", "")

    SYSTEM_INSTRUCTION = (
        "You are a strict content injection agent. "
        "Your ONLY task is to replace placeholder tokens in the HTML with the provided content values. "
        "You must NOT modify any HTML structure, CSS styling, layout, spacing, colors, or class names. "
        "You must NOT add, remove, or reorder any HTML elements. "
        "Replace ONLY the exact placeholder tokens provided. Nothing else."
    )

    def inject(self, html: str, content: dict) -> str:
        if not self.MANUS_API_KEY:
            raise EnvironmentError(
                "MANUS_API_KEY is not set. Add it to your .env file or fall back to LocalInjector."
            )

        payload = {
            "system_instruction": self.SYSTEM_INSTRUCTION,
            "html": html,
            "content": content,
            "strict_mode": True,
            "preserve_structure": True,
        }

        headers = {
            "Authorization": f"Bearer {self.MANUS_API_KEY}",
            "Content-Type": "application/json",
        }

        try:
            response = requests.post(
                self.MANUS_ENDPOINT,
                headers=headers,
                json=payload,
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()

            if "html" not in data:
                raise ValueError(f"Manus API response missing 'html' key. Got: {list(data.keys())}")

            return data["html"]

        except requests.exceptions.Timeout:
            raise TimeoutError("Manus API request timed out after 30 seconds.")
        except requests.exceptions.HTTPError as e:
            raise ConnectionError(f"Manus API HTTP error: {e.response.status_code} — {e.response.text}")
        except Exception as e:
            raise RuntimeError(f"Manus injection failed: {e}")

    def name(self) -> str:
        return "ManusInjector"


# --- Injector Factory ---

def get_injector(backend: str = "local") -> ContentInjector:
    """
    Returns the appropriate injector based on backend preference.
    Defaults to LocalInjector for safety and reliability.
    """
    backends = {
        "local": LocalInjector,
        "manus": ManusInjector,
    }

    if backend not in backends:
        raise ValueError(f"Unknown injector backend: '{backend}'. Choose from: {list(backends.keys())}")

    return backends[backend]()


# --- Default Content (for testing / dry runs) ---

DEFAULT_CONTENT = {
    "hero_phrase": "Ihre Zukunft beginnt heute.",
    "paragraph_1": (
        "Wir freuen uns, Ihnen eine einzigartige Möglichkeit vorzustellen, "
        "die speziell auf Ihre Bedürfnisse zugeschnitten wurde. "
        "Unsere Lösung verbindet Erfahrung mit Innovation."
    ),
    "paragraph_2": (
        "Gemeinsam können wir Ihre Ziele erreichen und Ihre Erwartungen übertreffen. "
        "Vertrauen Sie auf unsere Expertise und lassen Sie uns den nächsten Schritt gemeinsam gehen."
    ),
    "step_1_title": "Erstkontakt & Analyse",
    "step_1_text": "Wir analysieren Ihre Situation sorgfältig und entwickeln ein klares Verständnis Ihrer Anforderungen.",
    "step_2_title": "Strategie & Planung",
    "step_2_text": "Auf Basis der Analyse erstellen wir einen maßgeschneiderten Aktionsplan für Ihren Erfolg.",
    "step_3_title": "Umsetzung & Ergebnis",
    "step_3_text": "Wir setzen den Plan professionell um und begleiten Sie bis zum gewünschten Ergebnis.",
    "cta_label": "Jetzt Gespräch vereinbaren",
    "cta_link": "#kontakt",
    "hidden_content": "",
}
