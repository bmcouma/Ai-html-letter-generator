"""
Generator — Orchestrates the full letter generation pipeline using an event-driven state machine.

Each letter runs through a fixed state graph:
  PENDING → GENERATING → GENERATED → VALIDATING → VALIDATED
                                   ↓                       ↓
                               REJECTED              FINGERPRINTING
                                                          ↓
                                              DUPLICATE / INJECTING
                                                          ↓
                                              REVALIDATING → FINALIZED
                                                          ↓
                                                      REJECTED

A LetterContext object carries all state and artifacts through the pipeline.
The audit log on each context is a complete, inspectable record of every decision.
"""

import json
import time
from pathlib import Path
from datetime import datetime

from core.pipeline import LetterContext, PipelineState
from utils.randomizer import build_design_config, config_summary
from utils.fingerprint import (
    load_fingerprints, save_fingerprints,
    is_unique, register_fingerprint,
)
from core.validator import validate_structure, validate_injection_integrity
from core.injector import get_injector, DEFAULT_CONTENT
from services.claude_service import generate_html

OUTPUT_DIR = Path("outputs")
AUDIT_LOG_PATH = OUTPUT_DIR / "audit_log.jsonl"


def run_pipeline(
    ctx: LetterContext,
    content: dict,
    injector_backend: str,
    fingerprint_store: dict,
    color_preference: str = None,
    layout_preference: str = None,
    spacing_preference: str = None,
    strict: bool = False,
    mode: str = "api",
) -> LetterContext:
    injector = get_injector(injector_backend)

    while ctx.attempt < ctx.max_attempts and not ctx.is_terminal:
        ctx.attempt += 1
        print(f"\n  Attempt {ctx.attempt}/{ctx.max_attempts} — {ctx.letter_id}")

        # GENERATING
        ctx.transition(PipelineState.GENERATING, f"Building design config (attempt {ctx.attempt})")
        design_cfg = build_design_config(
            color_preference=color_preference,
            layout_preference=layout_preference,
            spacing_preference=spacing_preference,
        )
        summary = config_summary(design_cfg)
        ctx.design_config = design_cfg
        ctx.config_summary = summary
        print(f"  Config: {summary}")
        if mode == "api":
            print("  Calling Claude API...")
        raw_html = generate_html(design_cfg, max_retries=ctx.max_attempts, mode=mode)

        if not raw_html:
            ctx.reject("Claude returned no valid HTML.")
            print(f"  Rejected. {'Retrying...' if ctx.can_retry else 'Max attempts reached.'}")
            continue

        ctx.raw_html = raw_html
        ctx.transition(PipelineState.GENERATED, f"HTML received ({len(raw_html):,} chars)")

        # VALIDATING
        ctx.transition(PipelineState.VALIDATING, "Pre-injection structure validation")
        validation = validate_structure(raw_html)

        if not validation:
            ctx.reject(f"Structure invalid: {'; '.join(validation.errors)}")
            print(f"  Rejected: {ctx.rejection_reason}")
            if ctx.can_retry:
                print("  Retrying with new design...")
            continue

        if validation.warnings:
            for w in validation.warnings:
                level = "STRICT FAIL" if strict else "Warning"
                print(f"  {level}: {w}")
            if strict and validation.warnings:
                ctx.reject(f"Strict mode: {len(validation.warnings)} warning(s) treated as errors.")
                if ctx.can_retry:
                    print("  Retrying with new design...")
                continue

        ctx.transition(PipelineState.VALIDATED, f"Structure valid — {len(validation.warnings)} warning(s)")

        # FINGERPRINTING
        ctx.transition(PipelineState.FINGERPRINTING, "Uniqueness check")
        unique, fp = is_unique(raw_html, fingerprint_store, ctx.letter_id)
        ctx.fingerprint = fp

        if not unique:
            ctx.state = PipelineState.DUPLICATE
            ctx.reject("Design too similar to a previously generated letter.")
            print(f"  Duplicate detected. {'Retrying...' if ctx.can_retry else 'Max attempts reached.'}")
            continue

        # INJECTING
        ctx.transition(PipelineState.INJECTING, f"Injecting content via {injector.name()}")
        try:
            injected_html = injector.inject(raw_html, content)
        except Exception as e:
            ctx.reject(f"Injection error ({injector.name()}): {e}")
            print(f"  Rejected: {ctx.rejection_reason}")
            if ctx.can_retry:
                print("  Retrying...")
            continue

        ctx.injected_html = injected_html

        # REVALIDATING
        ctx.transition(PipelineState.REVALIDATING, "Post-injection integrity check")
        post_validation = validate_injection_integrity(raw_html, injected_html)

        if not post_validation:
            print(f"  Post-injection integrity failed: {'; '.join(post_validation.errors)}")
            print("  Falling back to LocalInjector for safety...")
            from core.injector import LocalInjector
            injected_html = LocalInjector().inject(raw_html, content)
            post_validation = validate_injection_integrity(raw_html, injected_html)

            if not post_validation:
                ctx.reject(f"Post-injection integrity failed even with LocalInjector.")
                if ctx.can_retry:
                    print("  Retrying with new design...")
                continue

            ctx.injected_html = injected_html

        # FINALIZED
        OUTPUT_DIR.mkdir(exist_ok=True)
        output_path = OUTPUT_DIR / f"{ctx.letter_id}.html"
        output_path.write_text(ctx.injected_html, encoding="utf-8")

        fingerprint_store = register_fingerprint(fingerprint_store, ctx.letter_id, raw_html, summary)
        save_fingerprints(fingerprint_store)

        ctx.output_path = str(output_path)
        ctx.transition(PipelineState.FINALIZED, f"Saved to {output_path}")
        print(f"  Finalized: {output_path}")

    if not ctx.is_terminal:
        ctx.fail(f"Pipeline exhausted all {ctx.max_attempts} attempts without finalizing.")

    _append_audit_log(ctx)
    return ctx


def _append_audit_log(ctx: LetterContext):
    AUDIT_LOG_PATH.parent.mkdir(exist_ok=True)
    with open(AUDIT_LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(ctx.audit_dict()) + "\n")


def generate_letter(
    letter_index: int,
    content: dict = None,
    injector_backend: str = "local",
    color_preference: str = None,
    layout_preference: str = None,
    spacing_preference: str = None,
    fingerprint_store: dict = None,
    strict: bool = False,
    max_retries: int = 4,
    mode: str = "api",
) -> LetterContext:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    letter_id = f"letter_{letter_index:03d}_{timestamp}"

    ctx = LetterContext(letter_id=letter_id, letter_index=letter_index)
    ctx.max_attempts = max_retries
    ctx.transition(PipelineState.PENDING, "Letter queued")

    if content is None:
        content = DEFAULT_CONTENT
    if fingerprint_store is None:
        fingerprint_store = load_fingerprints()

    return run_pipeline(
        ctx=ctx,
        content=content,
        injector_backend=injector_backend,
        fingerprint_store=fingerprint_store,
        color_preference=color_preference,
        layout_preference=layout_preference,
        spacing_preference=spacing_preference,
        strict=strict,
        mode=mode,
    )


def generate_batch(
    count: int,
    content: dict = None,
    injector_backend: str = "local",
    color_preference: str = None,
    layout_preference: str = None,
    spacing_preference: str = None,
    strict: bool = False,
    max_retries: int = 4,
    mode: str = "api",
) -> list:
    print(f"\nStarting batch — {count} letter(s)")
    print(f"Injector: {injector_backend.upper()} | "
          f"Color: {color_preference or 'random'} | "
          f"Layout: {layout_preference or 'random'} | "
          f"Mode: {mode.upper()} ({'STRICT' if strict else 'standard'}) | "
          f"Max retries: {max_retries}")
    print("=" * 64)

    fingerprint_store = load_fingerprints()
    results = []

    for i in range(1, count + 1):
        print(f"\n[Letter {i}/{count}]")
        ctx = generate_letter(
            letter_index=i,
            content=content,
            injector_backend=injector_backend,
            color_preference=color_preference,
            layout_preference=layout_preference,
            spacing_preference=spacing_preference,
            fingerprint_store=fingerprint_store,
            strict=strict,
            max_retries=max_retries,
            mode=mode,
        )
        results.append(ctx)

        if ctx.succeeded:
            fingerprint_store = load_fingerprints()

        if i < count:
            time.sleep(1.5)

    _print_batch_summary(results)
    return results


def _print_batch_summary(results: list):
    from core.metrics import compute_batch_metrics, export_metrics, print_metrics_summary

    print("\n" + "=" * 64)
    print("BATCH COMPLETE")
    print("=" * 64)

    succeeded = [r for r in results if r.succeeded]
    failed    = [r for r in results if not r.succeeded]

    print(f"Success: {len(succeeded)} / {len(results)}")

    if succeeded:
        print("\nGenerated letters:")
        for r in succeeded:
            print(f"  {r.output_path}")

    if failed:
        print(f"\nFailed ({len(failed)}):")
        for r in failed:
            reason = r.rejection_reason or r.error or "Unknown"
            print(f"  {r.letter_id} [{r.state.value}]: {reason}")
            if len(r.audit_log) > 2:
                r.print_audit()

    print(f"\nAudit log: {AUDIT_LOG_PATH}")

    # Compute, display, and export metrics
    metrics = compute_batch_metrics(results)
    print_metrics_summary(metrics)
    metrics_path = export_metrics(metrics)
    print(f"Metrics:   {metrics_path}")
