"""
ConstrainGen — Constraint-Guided AI Document Generation Pipeline

Constraint-guided AI rendering system with structural integrity guarantees.
Claude API handles design. Content injection is handled by LocalInjector or Manus API.
Structure is locked, validated via invariant contracts, and fingerprinted per generation.

Usage:
    python main.py
    python main.py --count 5 --color "Ocean" --layout minimal-clean
    python main.py --count 3 --injector manus --strict --export-audit
    python main.py --mode mock --count 2 --spacing spacious --export-audit
"""

import argparse
import sys
import os
import json
from dotenv import load_dotenv
from core.generator import generate_batch
from core.injector import DEFAULT_CONTENT
from core.metrics import compute_batch_metrics, export_metrics, print_metrics_summary
from config.design_presets import COLOR_PALETTES, LAYOUT_STYLES, SPACING_SCALES

load_dotenv()


def validate_environment(mode: str = "api") -> None:
    """Validate required environment variables."""
    if mode == "mock":
        return

    missing = []
    if not os.getenv("ANTHROPIC_API_KEY"):
        missing.append("ANTHROPIC_API_KEY")
    if missing:
        print("\nMissing required environment variables:")
        for var in missing:
            print(f"  - {var}")
        print("\nAdd them to your .env file. See .env.example for reference.")
        sys.exit(1)


def print_banner():
    """Print the application banner."""
    print("""
==============================================================
                         ConstrainGen
 Constraint-Guided AI Document Generation Pipeline
==============================================================
""")


def get_count() -> int:
    """Get the number of letters to generate from user input."""
    while True:
        try:
            count = int(input("How many letters do you want to generate? [1-50]: ").strip())
            if 1 <= count <= 50:
                return count
            print("Please enter a number between 1 and 50.")
        except ValueError:
            print("Please enter a valid number.")


def get_injector() -> str:
    """Get the injector backend from user input."""
    print("\nInjector backend:")
    print("  1. local  — Fast, deterministic, built-in (default)")
    print("  2. manus  — Manus.im API (requires MANUS_API_KEY in .env)")
    backend_choice = input("Choose injector [1/2, default=1]: ").strip()
    return "manus" if backend_choice == "2" else "local"


def get_color_preference() -> str | None:
    """Get the color palette preference from user input."""
    print("\nAvailable color palette styles:")
    for i, p in enumerate(COLOR_PALETTES, 1):
        print(f"  {i}. {p['name']}")
    color_input = input("Enter a palette name or part of it (press Enter to randomize): ").strip()
    return color_input if color_input else None


def get_layout_preference() -> str | None:
    """Get the layout style preference from user input."""
    print("\nAvailable layout styles:")
    for style in LAYOUT_STYLES:
        print(f"  - {style}")
    layout_input = input("Enter a layout style (press Enter to randomize): ").strip()
    return layout_input if layout_input in LAYOUT_STYLES else None


def get_spacing_preference() -> str | None:
    """Get the spacing preference from user input."""
    print("\nSpacing options: compact | balanced | spacious")
    spacing_input = input("Choose spacing (press Enter to randomize): ").strip().lower()
    return spacing_input if spacing_input in SPACING_SCALES else None


def get_strict_mode() -> bool:
    """Get the strict mode setting from user input."""
    print("\nValidation mode:")
    print("  standard — Errors block. Warnings are logged.")
    print("  strict   — Errors AND warnings block.")
    strict_input = input("Mode [standard/strict, default=standard]: ").strip().lower()
    return strict_input == "strict"


def get_max_retries() -> int:
    """Get the max retries setting from user input."""
    max_retries_input = input("Max retries per letter [1-8, default=4]: ").strip()
    try:
        max_retries = int(max_retries_input)
        return max(1, min(8, max_retries))
    except ValueError:
        return 4


def get_export_audit() -> bool:
    """Get the export audit setting from user input."""
    return input("Export audit log as JSON? [y/N]: ").strip().lower() == "y"


def confirm_settings(settings: dict) -> None:
    """Display and confirm the settings."""
    print(f"\nConfiguration:")
    print(f"  Letters:     {settings['count']}")
    print(f"  Injector:    {settings['injector']}")
    print(f"  Color:       {settings.get('color_preference') or 'random'}")
    print(f"  Layout:      {settings.get('layout_preference') or 'random'}")
    print(f"  Spacing:     {settings.get('spacing_preference') or 'random'}")
    print(f"  Mode:        {settings.get('mode', 'api').upper()} ({'strict' if settings.get('strict') else 'standard'})")
    print(f"  Max retries: {settings.get('max_retries', 4)}")
    print(f"  Audit JSON:  {'yes' if settings.get('export_audit') else 'no'}")

    confirm = input("\nStart generation? [Y/n]: ").strip().lower()
    if confirm == "n":
        print("Cancelled.")
        sys.exit(0)


def interactive_mode() -> dict:
    """Run interactive mode to gather user settings."""
    print("No arguments provided. Running in interactive mode.\n")

    settings = {
        "count": get_count(),
        "injector": get_injector(),
        "color_preference": get_color_preference(),
        "layout_preference": get_layout_preference(),
        "spacing_preference": get_spacing_preference(),
        "strict": get_strict_mode(),
        "max_retries": get_max_retries(),
        "export_audit": get_export_audit(),
    }

    confirm_settings(settings)
    return settings


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="ConstrainGen: Constraint-Guided AI Document Generation Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py
  python main.py --count 5
  python main.py --count 10 --color "Ocean" --layout minimal-clean --spacing spacious
  python main.py --count 3 --injector manus --strict --export-audit
    python main.py --mode mock --count 2 --export-audit
        """,
    )

    parser.add_argument("--count", type=int,
                        help="Number of letters to generate (1-50)")
    parser.add_argument("--injector", choices=["local", "manus"], default="local",
                        help="Content injection backend (default: local)")
    parser.add_argument("--color", type=str, default=None,
                        help="Color palette preference (partial name match)")
    parser.add_argument("--layout", type=str, choices=LAYOUT_STYLES, default=None,
                        help="Layout style preference")
    parser.add_argument("--spacing", type=str, choices=list(SPACING_SCALES.keys()), default=None,
                        help="Spacing scale: compact | balanced | spacious")
    parser.add_argument("--strict", action="store_true",
                        help="Strict mode: warnings also cause rejection (default: warnings pass)")
    parser.add_argument("--mode", choices=["api", "mock"], default="api",
                        help="Generation mode: api (uses Claude) or mock (local templates, default: api)")
    parser.add_argument("--export-audit", action="store_true",
                        help="Export full audit log as structured JSON after batch completes")
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate environment and config without generating")

    return parser.parse_args()


def export_audit_json(results: list):
    """Exports the full per-letter audit trail as a structured JSON file."""
    from pathlib import Path
    from datetime import datetime

    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = output_dir / f"audit_full_{ts}.json"

    data = {
        "exported_at": datetime.now().isoformat(),
        "letter_count": len(results),
        "letters": [r.audit_dict() for r in results],
    }

    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Audit JSON: {path}")


def get_settings(args: argparse.Namespace) -> dict:
    """Get settings from command-line arguments or interactive mode."""
    if args.count:
        return {
            "count": args.count,
            "injector": args.injector,
            "color_preference": args.color,
            "layout_preference": args.layout,
            "spacing_preference": args.spacing,
            "strict": args.strict,
            "max_retries": max(1, min(8, getattr(args, 'max_retries', 4))),
            "export_audit": getattr(args, 'export_audit', False),
            "mode": getattr(args, 'mode', 'api'),
        }
    else:
        settings = interactive_mode()
        settings["mode"] = "api"  # Default for interactive mode
        return settings


def main():
    """Main entry point."""
    print_banner()

    args = parse_args()
    validate_environment(args.mode)

    if args.dry_run:
        settings = get_settings(args)
        print("\nDry run complete. Environment and settings are valid.")
        print(f"Settings: {json.dumps({k: v for k, v in settings.items()}, indent=2)}")
        sys.exit(0)

    settings = get_settings(args)

    # Generate the batch
    results = generate_batch(
        count=settings["count"],
        content=DEFAULT_CONTENT,
        injector_backend=settings["injector"],
        color_preference=settings["color_preference"],
        layout_preference=settings["layout_preference"],
        spacing_preference=settings.get("spacing_preference"),
        strict=settings.get("strict", False),
        max_retries=settings.get("max_retries", 4),
        mode=settings.get("mode", "api"),
    )

    if settings.get("export_audit"):
        export_audit_json(results)

    succeeded = sum(1 for r in results if r.succeeded)
    print(f"\nDone. {succeeded}/{len(results)} letters generated in ./outputs/")


if __name__ == "__main__":
    main()
