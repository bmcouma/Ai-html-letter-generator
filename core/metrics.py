"""
Metrics Engine — Teklini Technologies
Aggregates batch generation outcomes into a structured, exportable report.

Metrics make the system measurable, not just functional.
A system that cannot report on its own behavior cannot be improved.

Output:
  outputs/batch_metrics_TIMESTAMP.json
"""

import json
from collections import Counter
from pathlib import Path
from datetime import datetime

from core.pipeline import PipelineState


OUTPUT_DIR = Path("outputs")


def compute_batch_metrics(results: list, batch_id: str = None) -> dict:
    """
    Computes aggregate metrics from a completed batch of LetterContext objects.
    Returns a structured dict suitable for JSON export and display.
    """
    total = len(results)
    if total == 0:
        return {"error": "No results to compute metrics from."}

    succeeded   = [r for r in results if r.succeeded]
    failed      = [r for r in results if not r.succeeded]
    duplicates  = [r for r in results if r.state == PipelineState.DUPLICATE]

    # Retry distribution
    retry_counts = [r.attempt for r in results]
    avg_retries  = round(sum(retry_counts) / total, 2)

    # Rejection reason frequency
    rejection_reasons = [
        r.rejection_reason for r in results
        if r.rejection_reason
    ]
    reason_freq = dict(Counter(rejection_reasons).most_common())

    # State distribution
    state_dist = dict(Counter(r.state.value for r in results))

    # Fingerprint collision rate
    collision_rate = round(len(duplicates) / total * 100, 1)

    # Design entropy score across succeeded letters
    entropy = compute_entropy_score([r for r in succeeded if r.design_config])

    metrics = {
        "batch_id":             batch_id or datetime.now().strftime("%Y%m%d_%H%M%S"),
        "generated_at":         datetime.now().isoformat(),
        "summary": {
            "total":            total,
            "success":          len(succeeded),
            "failed":           len(failed),
            "success_rate_pct": round(len(succeeded) / total * 100, 1),
        },
        "retry_behavior": {
            "avg_retries":          avg_retries,
            "max_retries_hit":      retry_counts.count(max(retry_counts)),
            "single_attempt_wins":  retry_counts.count(1),
            "distribution":         dict(Counter(retry_counts)),
        },
        "rejection_analysis": {
            "total_rejections":          len(rejection_reasons),
            "duplicate_rejections":      len(duplicates),
            "fingerprint_collision_pct": collision_rate,
            "reason_frequency":          reason_freq,
        },
        "state_distribution": state_dist,
        "design_entropy":      entropy,
    }

    return metrics


def compute_entropy_score(results: list) -> dict:
    """
    Scores design variation across a set of generated letters.
    Higher scores indicate more diverse outputs.
    Measured across palette, layout, font pair, step layout, and spacing.

    Returns a score from 0.0 to 1.0 per dimension, plus a composite.
    """
    if not results:
        return {"score": 0.0, "dimensions": {}, "note": "No succeeded results to score."}

    configs = [r.design_config for r in results if r.design_config]
    if not configs:
        return {"score": 0.0, "dimensions": {}, "note": "No design configs available."}

    n = len(configs)

    def diversity(values: list) -> float:
        """Ratio of unique values to total — 1.0 means all unique, 0.0 means all same."""
        return round(len(set(values)) / n, 3) if n > 0 else 0.0

    palettes    = [c["palette"]["name"] for c in configs]
    layouts     = [c["layout"] for c in configs]
    fonts       = [c["font"]["heading"] for c in configs]
    step_styles = [c["step_layout"] for c in configs]
    spacings    = [c["spacing"]["scale_name"] for c in configs]
    buttons     = [c["button_style"] for c in configs]

    dimensions = {
        "palette_diversity":     diversity(palettes),
        "layout_diversity":      diversity(layouts),
        "font_diversity":        diversity(fonts),
        "step_style_diversity":  diversity(step_styles),
        "spacing_diversity":     diversity(spacings),
        "button_diversity":      diversity(buttons),
    }

    composite = round(sum(dimensions.values()) / len(dimensions), 3)

    # Qualitative label
    if composite >= 0.85:
        label = "Excellent"
    elif composite >= 0.65:
        label = "Good"
    elif composite >= 0.40:
        label = "Moderate"
    else:
        label = "Low — consider increasing batch size or removing preferences"

    return {
        "composite_score":  composite,
        "label":            label,
        "dimensions":       dimensions,
        "letters_scored":   n,
    }


def export_metrics(metrics: dict) -> Path:
    """Writes metrics to a timestamped JSON file in the outputs directory."""
    OUTPUT_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = OUTPUT_DIR / f"batch_metrics_{ts}.json"
    path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return path


def print_metrics_summary(metrics: dict):
    """Prints a human-readable metrics summary to stdout."""
    s = metrics.get("summary", {})
    r = metrics.get("retry_behavior", {})
    rj = metrics.get("rejection_analysis", {})
    e = metrics.get("design_entropy", {})

    print("\n" + "=" * 64)
    print("BATCH METRICS")
    print("=" * 64)
    print(f"  Total:        {s.get('total', 0)}")
    print(f"  Success:      {s.get('success', 0)}  ({s.get('success_rate_pct', 0)}%)")
    print(f"  Failed:       {s.get('failed', 0)}")
    print(f"  Avg retries:  {r.get('avg_retries', 0)}")
    print(f"  Duplicates:   {rj.get('duplicate_rejections', 0)}  "
          f"({rj.get('fingerprint_collision_pct', 0)}% collision rate)")

    if rj.get("reason_frequency"):
        print("\n  Rejection reasons:")
        for reason, count in rj["reason_frequency"].items():
            short = reason[:72] + "..." if len(reason) > 75 else reason
            print(f"    {count}x  {short}")

    print(f"\n  Design entropy:  {e.get('composite_score', 0)} — {e.get('label', 'N/A')}")
    if e.get("dimensions"):
        for dim, score in e["dimensions"].items():
            bar = "█" * int(score * 10) + "░" * (10 - int(score * 10))
            print(f"    {dim:<28} {bar}  {score}")
    print("=" * 64)
