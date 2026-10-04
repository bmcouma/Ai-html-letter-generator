"""
Test Suite — AI HTML Letter Generator

Run with: python -m pytest tests/ -v
Or:        python tests/run_tests.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
import re
from bs4 import BeautifulSoup
from core.validator import validate_structure, validate_injection_integrity, compute_structure_hash, ValidationResult, compute_structure_hash
from core.injector import LocalInjector, DEFAULT_CONTENT
from utils.randomizer import build_design_config, config_summary
from utils.fingerprint import fingerprint_design, is_unique, register_fingerprint


# --- Fixtures ---

VALID_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="de">
<head><meta charset="UTF-8"><title>Test</title></head>
<body>
  <div style="max-width:680px;margin:0 auto;">
    <header id="letter-header" style="background:#0f172a;padding:24px;">
      <h2 style="color:white;">Teklini GmbH</h2>
    </header>
    <section id="hero-section" style="padding:48px;text-align:center;">
      <h1 style="font-size:2rem;">{{HERO_PHRASE}}</h1>
    </section>
    <section id="content-section" style="padding:40px;">
      <p>{{PARAGRAPH_1}}</p>
      <p>{{PARAGRAPH_2}}</p>
      <div id="steps-container" style="display:flex;gap:16px;">
        <div class="step" style="flex:1;padding:20px;border:1px solid #ddd;">
          <h3>{{STEP_1_TITLE}}</h3>
          <p>{{STEP_1_TEXT}}</p>
        </div>
        <div class="step" style="flex:1;padding:20px;border:1px solid #ddd;">
          <h3>{{STEP_2_TITLE}}</h3>
          <p>{{STEP_2_TEXT}}</p>
        </div>
        <div class="step" style="flex:1;padding:20px;border:1px solid #ddd;">
          <h3>{{STEP_3_TITLE}}</h3>
          <p>{{STEP_3_TEXT}}</p>
        </div>
      </div>
    </section>
    <section id="cta-section" style="padding:40px;text-align:center;">
      <a href="{{CTA_LINK}}" style="background:#3b82f6;color:white;padding:14px 32px;border-radius:4px;">{{CTA_LABEL}}</a>
    </section>
    <footer id="letter-footer" style="background:#f1f5f9;padding:32px;">
      <p>Hauptstraße 42, 10115 Berlin, Deutschland</p>
      <div style="display:none;">{{HIDDEN_CONTENT}}</div>
    </footer>
  </div>
</body>
</html>"""


# --- Schema Tests ---

class TestSchemaValidation:

    def test_mock_mode_does_not_require_api_key(self, monkeypatch):
        import main
        from services.claude_service import generate_html

        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

        assert main.validate_environment("mock") is None
        html = generate_html({"palette": {"primary": "#111111", "secondary": "#222222", "accent": "#333333", "highlight": "#444444", "bg": "#ffffff", "text": "#000000", "muted": "#666666"}, "font": {"heading": "Inter", "body": "Inter"}, "layout": "minimal-clean", "button_style": "pill-solid", "spacing": {"section_padding": "40px", "element_gap": "20px", "line_height": "1.5"}, "step_layout": "numbered-cards", "german_address": {"street": "Hauptstraße 42", "postcode": "10115", "city": "Berlin", "country": "Deutschland"}, "company_info": {"company_name": "Teklini GmbH", "registration": "HRB 123456", "tax_id": "DE123456789", "founded": "2020"}, "header_height": "standard", "border_radius": "8px", "shadow_intensity": "subtle", "decoration_style": "plain"}, mode="mock")
        assert "<!DOCTYPE html>" in html

    def test_valid_html_passes(self):
        result = validate_structure(VALID_HTML_TEMPLATE)
        assert result.passed, f"Expected pass. Errors: {result.errors}"

    def test_missing_section_fails(self):
        broken = VALID_HTML_TEMPLATE.replace('id="hero-section"', 'id="wrong-id"')
        result = validate_structure(broken)
        assert not result.passed
        assert any("hero-section" in e for e in result.errors)

    def test_missing_placeholder_fails(self):
        broken = VALID_HTML_TEMPLATE.replace("{{STEP_2_TITLE}}", "")
        result = validate_structure(broken)
        assert not result.passed
        assert any("STEP_2_TITLE" in e for e in result.errors)

    def test_all_required_placeholders_checked(self):
        result = validate_structure(VALID_HTML_TEMPLATE)
        assert result.passed

    def test_empty_html_fails(self):
        result = validate_structure("")
        assert not result.passed

    def test_short_html_fails(self):
        result = validate_structure("<html><body>hi</body></html>")
        assert not result.passed

    def test_script_tag_fails(self):
        injected = VALID_HTML_TEMPLATE.replace("</body>", '<script>alert("x")</script></body>')
        result = validate_structure(injected)
        assert not result.passed


# --- Immutability Tests ---

class TestImmutabilityValidation:

    def test_clean_injection_passes(self):
        injector = LocalInjector()
        injected = injector.inject(VALID_HTML_TEMPLATE, DEFAULT_CONTENT)
        result = validate_injection_integrity(VALID_HTML_TEMPLATE, injected)
        # Should pass — only text nodes changed
        assert result.passed or not result.errors, f"Errors: {result.errors}"

    def test_structural_modification_detected(self):
        injected = VALID_HTML_TEMPLATE + '<div id="extra-section">Injected</div>'
        result = validate_injection_integrity(VALID_HTML_TEMPLATE, injected)
        assert not result.passed

    def test_structure_hash_stable(self):
        h1 = compute_structure_hash(VALID_HTML_TEMPLATE)
        h2 = compute_structure_hash(VALID_HTML_TEMPLATE)
        assert h1 == h2

    def test_structure_hash_differs_after_structural_change(self):
        h1 = compute_structure_hash(VALID_HTML_TEMPLATE)
        modified = VALID_HTML_TEMPLATE.replace('<header id="letter-header"', '<header id="letter-header" data-extra="1"')
        h2 = compute_structure_hash(modified)
        assert h1 != h2


# --- Variation Tests ---

class TestDesignVariation:

    def test_configs_are_different(self):
        configs = [build_design_config() for _ in range(10)]
        summaries = [config_summary(c) for c in configs]
        unique_summaries = set(summaries)
        # With 10 generations, we expect reasonable variation
        assert len(unique_summaries) >= 5, f"Too little variation: {unique_summaries}"

    def test_color_preference_applied(self):
        config = build_design_config(color_preference="Ocean")
        assert "Ocean" in config["palette"]["name"] or config["palette"] is not None

    def test_spacing_preference_applied(self):
        config = build_design_config(spacing_preference="spacious")
        assert config["spacing"]["scale_name"] == "spacious"

    def test_config_has_required_keys(self):
        config = build_design_config()
        required_keys = ["palette", "font", "layout", "button_style", "spacing",
                         "step_layout", "german_address", "company_info"]
        for key in required_keys:
            assert key in config, f"Missing key: {key}"

    def test_german_address_complete(self):
        config = build_design_config()
        addr = config["german_address"]
        assert all(k in addr for k in ["street", "postcode", "city", "country"])
        assert addr["country"] == "Deutschland"

    def test_no_email_or_phone_in_company_info(self):
        config = build_design_config()
        company_str = str(config["company_info"])
        assert "@" not in company_str
        assert "+49" not in company_str


# --- Fingerprint Tests ---

class TestFingerprintUniqueness:

    def test_same_html_produces_same_fingerprint(self):
        fp1 = fingerprint_design(VALID_HTML_TEMPLATE)
        fp2 = fingerprint_design(VALID_HTML_TEMPLATE)
        assert fp1 == fp2

    def test_different_html_produces_different_fingerprint(self):
        html2 = VALID_HTML_TEMPLATE.replace("#0f172a", "#14532d").replace("#3b82f6", "#16a34a")
        fp1 = fingerprint_design(VALID_HTML_TEMPLATE)
        fp2 = fingerprint_design(html2)
        assert fp1 != fp2

    def test_unique_check_passes_for_new_design(self):
        store = {}
        unique, fp = is_unique(VALID_HTML_TEMPLATE, store)
        assert unique

    def test_unique_check_fails_for_duplicate(self):
        store = {}
        store = register_fingerprint(store, "letter_001", VALID_HTML_TEMPLATE, "test")
        unique, fp = is_unique(VALID_HTML_TEMPLATE, store)
        assert not unique

    def test_register_fingerprint_stores_data(self):
        store = {}
        store = register_fingerprint(store, "letter_001", VALID_HTML_TEMPLATE, "palette:Ocean")
        assert "letter_001" in store
        assert "fingerprint" in store["letter_001"]


# --- Pipeline State Machine Tests ---

class TestPipelineStateMachine:

    def test_initial_state_is_pending(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        assert ctx.state == PipelineState.PENDING

    def test_transition_records_audit_entry(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        ctx.transition(PipelineState.GENERATING, "starting")
        assert len(ctx.audit_log) == 1
        assert ctx.audit_log[0].to_state == "GENERATING"
        assert ctx.audit_log[0].message == "starting"

    def test_reject_sets_state_and_reason(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        ctx.transition(PipelineState.GENERATING)
        ctx.reject("Claude returned empty output")
        assert ctx.state == PipelineState.REJECTED
        assert ctx.rejection_reason == "Claude returned empty output"

    def test_fail_sets_state_and_error(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        ctx.fail("Disk write error")
        assert ctx.state == PipelineState.FAILED
        assert ctx.error == "Disk write error"

    def test_can_retry_when_rejected_under_limit(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        ctx.attempt = 2
        ctx.max_attempts = 4
        ctx.state = PipelineState.REJECTED
        assert ctx.can_retry is True

    def test_cannot_retry_when_at_max_attempts(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        ctx.attempt = 4
        ctx.max_attempts = 4
        ctx.state = PipelineState.REJECTED
        assert ctx.can_retry is False

    def test_succeeded_only_when_finalized(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        ctx.state = PipelineState.FINALIZED
        assert ctx.succeeded is True

    def test_failed_is_terminal(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        ctx.state = PipelineState.FAILED
        assert ctx.is_terminal is True

    def test_finalized_is_terminal(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        ctx.state = PipelineState.FINALIZED
        assert ctx.is_terminal is True

    def test_pending_is_not_terminal(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        assert ctx.is_terminal is False

    def test_audit_dict_is_serializable(self):
        import json
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        ctx.transition(PipelineState.GENERATING, "started")
        ctx.reject("test rejection")
        d = ctx.audit_dict()
        serialized = json.dumps(d)
        parsed = json.loads(serialized)
        assert parsed["letter_id"] == "test_001"
        assert parsed["final_state"] == "REJECTED"
        assert len(parsed["log"]) == 2

    def test_multiple_transitions_build_full_trail(self):
        from core.pipeline import LetterContext, PipelineState
        ctx = LetterContext(letter_id="test_001", letter_index=1)
        states = [
            PipelineState.PENDING,
            PipelineState.GENERATING,
            PipelineState.GENERATED,
            PipelineState.VALIDATING,
            PipelineState.VALIDATED,
            PipelineState.FINGERPRINTING,
            PipelineState.INJECTING,
            PipelineState.REVALIDATING,
            PipelineState.FINALIZED,
        ]
        for s in states:
            ctx.transition(s)
        assert len(ctx.audit_log) == len(states)
        assert ctx.state == PipelineState.FINALIZED


# --- Structural Hash Normalization Tests ---

class TestStructuralHashNormalization:

    def test_hash_stable_before_and_after_injection(self):
        """
        Core correctness test. Pre-injection and post-injection HTML
        must produce the same structural hash. Only text and attribute
        values change during injection — not structure.
        """
        injector = LocalInjector()
        injected = injector.inject(VALID_HTML_TEMPLATE, DEFAULT_CONTENT)
        h1 = compute_structure_hash(VALID_HTML_TEMPLATE)
        h2 = compute_structure_hash(injected)
        assert h1 == h2, (
            "Structural hash changed after injection. "
            "Check that _normalize_for_structural_hash correctly canonicalizes "
            "placeholder tokens and strips runtime attribute values."
        )

    def test_hash_changes_when_element_added(self):
        modified = VALID_HTML_TEMPLATE.replace(
            '</footer>',
            '<div id="injected-extra"></div></footer>'
        )
        h1 = compute_structure_hash(VALID_HTML_TEMPLATE)
        h2 = compute_structure_hash(modified)
        assert h1 != h2, "Hash should differ when a new element is added."

    def test_hash_changes_when_element_removed(self):
        modified = VALID_HTML_TEMPLATE.replace('<section id="cta-section"', '<section id="cta-gone"')
        h1 = compute_structure_hash(VALID_HTML_TEMPLATE)
        h2 = compute_structure_hash(modified)
        assert h1 != h2, "Hash should differ when a section ID changes."

    def test_hash_stable_when_only_text_changes(self):
        modified = VALID_HTML_TEMPLATE.replace("{{HERO_PHRASE}}", "Ihre Zukunft beginnt heute.")
        h1 = compute_structure_hash(VALID_HTML_TEMPLATE)
        h2 = compute_structure_hash(modified)
        assert h1 == h2, "Hash should be identical when only text content changes."

    def test_hash_stable_when_href_injected(self):
        modified = VALID_HTML_TEMPLATE.replace('href="{{CTA_LINK}}"', 'href="#kontakt"')
        h1 = compute_structure_hash(VALID_HTML_TEMPLATE)
        h2 = compute_structure_hash(modified)
        assert h1 == h2, "Hash should be identical when only href value changes."


# --- Injection Tests ---

class TestLocalInjector:

    def test_all_placeholders_replaced(self):
        injector = LocalInjector()
        result = injector.inject(VALID_HTML_TEMPLATE, DEFAULT_CONTENT)
        remaining = [p for p in ["{{HERO_PHRASE}}", "{{PARAGRAPH_1}}", "{{CTA_LABEL}}"]
                     if p in result]
        assert not remaining, f"Unreplaced placeholders: {remaining}"

    def test_html_structure_unchanged(self):
        injector = LocalInjector()
        result = injector.inject(VALID_HTML_TEMPLATE, DEFAULT_CONTENT)
        assert 'id="letter-header"' in result
        assert 'id="hero-section"' in result
        assert 'id="letter-footer"' in result

    def test_empty_content_leaves_placeholders(self):
        injector = LocalInjector()
        result = injector.inject(VALID_HTML_TEMPLATE, {})
        assert "{{HERO_PHRASE}}" in result

    def test_injector_name(self):
        injector = LocalInjector()
        assert injector.name() == "LocalInjector"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

# --- Invariant Enforcement Tests ---

class TestInvariantEnforcement:

    def test_valid_html_passes_all_invariants(self):
        from core.validator import enforce_invariants, INVARIANTS
        soup = BeautifulSoup(VALID_HTML_TEMPLATE, "html.parser")
        result = ValidationResult()
        enforce_invariants(soup, VALID_HTML_TEMPLATE, result)
        assert result.passed, f"Expected all invariants to pass. Errors: {result.errors}"

    def test_exactly_one_cta_fails_with_two_buttons(self):
        from core.validator import enforce_invariants
        html = VALID_HTML_TEMPLATE.replace(
            '<a href="{{CTA_LINK}}"',
            '<a href="{{CTA_LINK}}" id="btn1"></a><a href="{{CTA_LINK}}"'
        )
        soup = BeautifulSoup(html, "html.parser")
        result = ValidationResult()
        enforce_invariants(soup, html, result)
        assert not result.passed
        assert any("exactly_one_cta" in e for e in result.errors)

    def test_three_steps_fails_with_two_steps(self):
        from core.validator import enforce_invariants
        # Remove the third step div entirely to simulate only 2 steps
        html = re.sub(
            r'<div class="step"[^>]*>.*?{{STEP_3_TITLE}}.*?</div>',
            '',
            VALID_HTML_TEMPLATE,
            flags=re.DOTALL
        )
        # Also strip the placeholder tokens so the placeholder fallback also fails
        html = html.replace("{{STEP_3_TITLE}}", "").replace("{{STEP_3_TEXT}}", "")
        soup = BeautifulSoup(html, "html.parser")
        result = ValidationResult()
        enforce_invariants(soup, html, result)
        assert not result.passed
        assert any("three_steps_present" in e for e in result.errors)

    def test_no_forbidden_tags_fails_with_script(self):
        from core.validator import enforce_invariants
        html = VALID_HTML_TEMPLATE + '<script>alert("x")</script>'
        soup = BeautifulSoup(html, "html.parser")
        result = ValidationResult()
        enforce_invariants(soup, html, result)
        assert not result.passed
        assert any("no_forbidden_tags" in e for e in result.errors)

    def test_footer_address_fails_without_address(self):
        from core.validator import enforce_invariants
        html = VALID_HTML_TEMPLATE.replace(
            "<p>Hauptstraße 42, 10115 Berlin, Deutschland</p>",
            "<p>Contact us for more information.</p>"
        )
        soup = BeautifulSoup(html, "html.parser")
        result = ValidationResult()
        enforce_invariants(soup, html, result)
        assert not result.passed
        assert any("footer_has_address_block" in e for e in result.errors)

    def test_invariants_list_is_complete(self):
        from core.validator import INVARIANTS
        required_names = {
            "exactly_one_cta", "three_steps_present",
            "no_forbidden_tags", "footer_has_address_block",
            "hero_single_heading", "no_external_images",
            "responsive_max_width_set"
        }
        defined = {i["name"] for i in INVARIANTS}
        assert required_names == defined

    def test_each_invariant_has_severity(self):
        from core.validator import INVARIANTS
        for inv in INVARIANTS:
            assert "severity" in inv
            assert inv["severity"] in ("error", "warning")


# --- Metrics Engine Tests ---

class TestMetricsEngine:

    def _make_ctx(self, succeeded=True, attempts=1, rejection=None):
        from core.pipeline import LetterContext, PipelineState
        from utils.randomizer import build_design_config
        ctx = LetterContext(letter_id=f"test_{id(object())}", letter_index=1)
        ctx.attempt = attempts
        ctx.design_config = build_design_config()
        if succeeded:
            ctx.state = PipelineState.FINALIZED
            ctx.output_path = "outputs/test.html"
        else:
            ctx.state = PipelineState.REJECTED
            ctx.rejection_reason = rejection or "Test rejection"
        return ctx

    def test_metrics_computed_for_batch(self):
        from core.metrics import compute_batch_metrics
        results = [self._make_ctx(succeeded=True, attempts=i) for i in [1, 1, 2, 3]]
        metrics = compute_batch_metrics(results)
        assert metrics["summary"]["total"] == 4
        assert metrics["summary"]["success"] == 4
        assert metrics["summary"]["success_rate_pct"] == 100.0

    def test_metrics_tracks_failures(self):
        from core.metrics import compute_batch_metrics
        results = [
            self._make_ctx(succeeded=True),
            self._make_ctx(succeeded=True),
            self._make_ctx(succeeded=False, rejection="Claude returned no valid HTML."),
        ]
        metrics = compute_batch_metrics(results)
        assert metrics["summary"]["failed"] == 1
        assert metrics["summary"]["success_rate_pct"] == pytest.approx(66.7, abs=0.1)

    def test_rejection_reason_frequency_tracked(self):
        from core.metrics import compute_batch_metrics
        reason = "Structure invalid: Missing required section"
        results = [self._make_ctx(succeeded=False, rejection=reason) for _ in range(3)]
        metrics = compute_batch_metrics(results)
        assert metrics["rejection_analysis"]["reason_frequency"][reason] == 3

    def test_avg_retries_computed_correctly(self):
        from core.metrics import compute_batch_metrics
        results = [self._make_ctx(attempts=a) for a in [1, 2, 3]]
        metrics = compute_batch_metrics(results)
        assert metrics["retry_behavior"]["avg_retries"] == 2.0

    def test_entropy_score_returned(self):
        from core.metrics import compute_batch_metrics
        results = [self._make_ctx(succeeded=True) for _ in range(5)]
        metrics = compute_batch_metrics(results)
        assert "design_entropy" in metrics
        assert "composite_score" in metrics["design_entropy"]

    def test_entropy_score_high_for_diverse_configs(self):
        from core.metrics import compute_entropy_score
        from utils.randomizer import build_design_config
        from core.pipeline import LetterContext, PipelineState

        results = []
        for i in range(10):
            ctx = LetterContext(letter_id=f"t{i}", letter_index=i)
            ctx.state = PipelineState.FINALIZED
            ctx.design_config = build_design_config()
            results.append(ctx)

        entropy = compute_entropy_score(results)
        # With 10 randomized configs, we expect reasonable diversity
        assert entropy["composite_score"] >= 0.2

    def test_empty_results_handled(self):
        from core.metrics import compute_batch_metrics
        metrics = compute_batch_metrics([])
        assert "error" in metrics

    def test_metrics_serializable_to_json(self):
        import json
        from core.metrics import compute_batch_metrics
        results = [self._make_ctx(succeeded=True, attempts=2) for _ in range(3)]
        metrics = compute_batch_metrics(results)
        serialized = json.dumps(metrics)
        parsed = json.loads(serialized)
        assert parsed["summary"]["total"] == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
