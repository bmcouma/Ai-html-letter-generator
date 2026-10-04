# ConstrainGen

## Constraint-Guided AI Document Generation Pipeline

Generative AI creates visual variation; deterministic application logic controls structure, validation, uniqueness checks, content injection, final acceptance, and traceability. ConstrainGen is a focused Python pipeline, not simply a wrapper around a language-model API.

The GitHub repository is [bmcouma/ConstrainGen](https://github.com/bmcouma/ConstrainGen). The Python package and local output paths retain `ai-html-letter-generator` to avoid unnecessary import and runtime churn.

Built by [Bravin Ouma](https://github.com/bmcouma).

## At A Glance

- **AI orchestration:** send a constrained HTML contract and design configuration to Claude, or use the local mock generator.
- **Deterministic validation:** check required section IDs and placeholders plus HTML safety and document invariants before acceptance.
- **Stateful execution:** track each document through generation, validation, fingerprinting, injection, and finalization, with bounded retries.
- **Uniqueness checks:** compare normalized design fingerprints and style tokens with previously registered outputs.
- **Traceability and evaluation:** record state transitions and export batch metrics.
- **Automated tests:** exercise validation, injection integrity, fingerprinting, state transitions, and metrics.

## Why This Is Different

### AI generates

- Visual styling, layout variation, and presentation choices within a supplied design configuration.

### Deterministic code controls

- Required section IDs and placeholder presence.
- Defined safety patterns, including script/iframe tags, selected event handlers, and `javascript:` URLs.
- CTA and three-step invariants, plus warning-level checks for heading count, external images, and responsive width.
- Uniqueness checks, content injection, final structural integrity, retries, acceptance, and audit records.

The validator enforces these defined contracts; it is not a general HTML allowlist or a guarantee of identical rendering across browsers and email clients.

## Key Engineering Decisions

- **Contract-first generation:** give the model a fixed section skeleton and required placeholders.
- **Treat model output as untrusted:** require deterministic checks before using generated HTML.
- **Validate around injection:** check the generated structure, then verify injection has not changed that structure.
- **Keep mock generation local:** exercise the pipeline without API availability or credentials.
- **Fingerprint before acceptance:** compare generated design signatures and reject detected repeats; this reduces, but cannot eliminate, duplicates.
- **Track explicit state:** record each document's transitions and retry attempts.
- **Measure batch behavior:** export outcomes, rejection reasons, retry behavior, and design diversity.

## Architecture

```mermaid
flowchart TD
     A[CLI and configuration] --> B[Design configuration]
     B --> C[Claude API or local mock generation]
     C --> D[Structural and invariant validation]
     D -->|valid| E[Fingerprint and uniqueness check]
     D -->|rejected| R{Attempts remain?}
     E -->|unique| F[Content injection]
     E -->|duplicate| R
     F --> G[Post-injection integrity validation]
     G -->|valid| H[Write HTML output]
     G -->|invalid| I[Retry injection with LocalInjector]
     I -->|valid| H
     I -->|invalid| R
     H --> J[Append audit trail]
     H --> K[Export batch metrics]
     R -->|yes| B
     R -->|no| L[Mark document failed]
     L --> J
```

The generation loop defaults to four pipeline attempts per document. API calls have their own retry loop; repeated validation, uniqueness, or injection rejection returns to design generation while attempts remain. If an alternative injector fails the integrity check, the pipeline retries injection locally before rejecting that attempt.

---

## Pipeline State Graph

Each letter moves through a fixed state machine. Every transition is logged with a timestamp, the previous state, the new state, and a reason message.

```
PENDING
  └→ GENERATING
       ├→ REJECTED (no HTML returned)  ─┐
       └→ GENERATED                     │ retry
            └→ VALIDATING               │
                 ├→ REJECTED            ┘
                 └→ VALIDATED
                      └→ FINGERPRINTING
                           ├→ DUPLICATE ─┐
                           └→ INJECTING  │ retry
                                └→ REVALIDATING
                                     ├→ REJECTED ─┐
                                     └→ FINALIZED  │ retry
                                                   │
FAILED (system error, exhausted retries) ──────────┘
```

States are defined in `core/pipeline.py`. The `LetterContext` object carries the complete audit trail from `PENDING` to `FINALIZED` or `FAILED`.

---

## Known Failure Examples

These are real behaviors the system was designed to handle. They are documented here because understanding failure modes is how you build reliable systems.

**Failure: Claude returns markdown instead of raw HTML**
Claude occasionally wraps output in ` ```html ``` ` fences. The service layer strips these automatically before validation. If stripping still does not produce valid HTML, the letter is rejected and retried.

**Failure: Structural hash mismatch after injection**
This was a real bug during development. The original hash function included attribute values in the structural signature. When the injector replaced `href="{{CTA_LINK}}"` with a real URL, the hash changed — even though the structure had not. The fix was three-layer DOM normalization: placeholder tokens are canonicalized, runtime attribute values are excluded, only structural identifiers are hashed. The `TestStructuralHashNormalization` test class documents this exact case.

**Failure: Repeated design fingerprint**
The fingerprinter checks exact SHA-256 matches and style-token similarity against previously registered outputs. A detected repeat is rejected and retried with a new design configuration. This reduces repetition but does not guarantee globally unique designs.

**Failure: Manus modifying layout**
If Manus is used as the injection backend and it modifies HTML structure (not just text), the post-injection integrity validator catches it via structural hash comparison and automatically retries with `LocalInjector` as a fallback. If `LocalInjector` also fails the integrity check, the letter is rejected. This has never occurred with `LocalInjector` because its injection logic is deterministic and constrained to registered placeholders only.

**Failure: Attempts exhausted**
If a letter continues to fail validation, fingerprinting, or injection after the configured pipeline attempts (four by default), it transitions to `FAILED`. The batch continues, and the final state trail is appended to `outputs/audit_log.jsonl`. An HTML output is written only after final integrity validation passes.

---

## Fixed Letter Structure

The prompt requests these IDs in this order. The validator checks for required IDs and placeholders and rejects invalid outputs; design uniqueness is checked separately and is not guaranteed.

| Section ID | Contents |
|-----------|---------|
| `#letter-header` | Clean, elegant, branded. Not oversized. |
| `#hero-section` | One short phrase (`{{HERO_PHRASE}}`). Visually dominant. |
| `#content-section` | `{{PARAGRAPH_1}}`, `{{PARAGRAPH_2}}`, and `#steps-container` |
| `#steps-container` | Three steps: titles, text, and step styling per design config |
| `#cta-section` | One button: `{{CTA_LABEL}}` linking to `{{CTA_LINK}}` |
| `#letter-footer` | Generated German address and company fields. |

---

## Quick Start

```bash
git clone https://github.com/bmcouma/ConstrainGen.git
cd ConstrainGen
python -m venv .venv
```

Activate the environment (`.venv\Scripts\Activate.ps1` in PowerShell, or `source .venv/bin/activate` on macOS/Linux), then install the project's dependencies:

```bash
python -m pip install -r requirements.txt
```

### Mock Mode

No API credentials are required:

```bash
python main.py --mode mock --count 2
```

### API Mode

Set `ANTHROPIC_API_KEY` in the environment, or copy `.env.example` to `.env` and add your key. Then run:

```bash
python main.py --count 2
```

API mode is the CLI default. Mock mode must be selected with `--mode mock`.

---

## Outputs

Generated HTML is written to `outputs/letter_NNN_TIMESTAMP.html`. The pipeline appends per-document state histories to `outputs/audit_log.jsonl`, persists the fingerprint store at `outputs/.fingerprints.json`, and exports batch metrics as `outputs/batch_metrics_TIMESTAMP.json`. These are runtime artifacts; generated HTML and new metrics reports are ignored rather than committed as large batches. No screenshot or sample HTML set is currently checked in; run the mock command above to produce inspectable examples.

## Verification

Verified project baseline:

| Check | Result |
|-------|--------|
| Automated tests | 59 passed |
| Mock batch | 2 / 2 documents generated successfully |
| API credentials in mock mode | Not required |

Run the suite with `python -m pytest -q`. Mock generation uses the same validation, fingerprinting, injection integrity checks, audit logging, and metrics flow as API generation.

---

## CLI Reference

```
python main.py [--count N] [--mode {api,mock}] [--injector {local,manus}]
                                    [--color TEXT] [--layout STYLE]
                                    [--spacing {compact,balanced,spacious}] [--strict]
                                    [--export-audit] [--dry-run]

  --count      Number of letters to generate (1-50)
     --mode       Generation mode: api (default) or mock
  --injector   Injection backend: local (default) or manus
  --color      Color palette partial name match (e.g. "Ocean", "Slate")
  --layout     Layout style: centered-card | full-bleed | left-accented |
               boxed-sections | minimal-clean | layered-depth
  --spacing    Spacing scale: compact | balanced | spacious
     --strict     Treat validation warnings as rejection conditions
     --export-audit Export the batch audit data as JSON
  --dry-run    Check environment and config without generating
```

---

## Running Tests

```bash
python -m pytest tests/ -v
```

**59 tests** cover the core pipeline behaviors:

| Class | What It Tests |
|-------|--------------|
| `TestSchemaValidation` | Mock-mode credentials, required sections, placeholder presence, forbidden content, short/empty HTML |
| `TestImmutabilityValidation` | Pre/post injection hash stability, structural modification detection |
| `TestDesignVariation` | Config uniqueness, preference application, German address structure, no email/phone in company info |
| `TestFingerprintUniqueness` | Hash consistency, duplicate detection, similarity store registration |
| `TestLocalInjector` | Placeholder replacement, structure preservation, empty content behavior |
| `TestPipelineStateMachine` | State transitions, audit trail, retry logic, terminal states, JSON serialization |
| `TestStructuralHashNormalization` | Three-layer DOM normalization — the core correctness proof for injection integrity |
| `TestInvariantEnforcement` | CTA count, step count, prohibited markup, footer address, and invariant configuration |
| `TestMetricsEngine` | Batch outcomes, rejection summaries, retry counts, design diversity, JSON serialization |

---

## Project Structure

```
ConstrainGen/                         # GitHub repository; package paths remain unchanged
│
├── main.py                      # CLI entry point and environment checks
│
├── config/
│   └── design_presets.py        # Palette, font, layout, step, spacing parameter pools
│
├── services/
│   └── claude_service.py        # Claude API: layered prompting, retry, fence stripping
│
├── core/
│   ├── pipeline.py              # PipelineState enum, LetterContext, AuditEntry
│   ├── generator.py             # Pipeline orchestration using state machine
│   ├── validator.py             # Structural, invariant, and injection-integrity checks
│   ├── injector.py              # ContentInjector, LocalInjector, ManusInjector
│   └── metrics.py               # Batch summaries, diversity scores, JSON exports
│
├── utils/
│   ├── randomizer.py            # Design config builder, German address/company generator
│   └── fingerprint.py           # SHA-256 fingerprinting, similarity check, store I/O
│
├── tests/
│   └── test_all.py              # Full pytest suite (59 tests)
│
├── docs/
│   └── README.md                # Inspecting generated runtime outputs
│
├── outputs/                     # Runtime HTML, audit log, fingerprints, and metrics
│
├── .env.example
├── requirements.txt
└── README.md
```

---

## Design Parameters

Design presets define color palettes, font pairs, layout styles, button styles, spacing scales, and step layouts. The randomizer selects a configuration for each attempt; the fingerprint check evaluates the generated HTML rather than treating configuration variety as proof of unique output.
---

## Extending the System

**Add a color palette:** `config/design_presets.py` → `COLOR_PALETTES`

**Add an injection backend:** Subclass `ContentInjector` in `core/injector.py`, register in `get_injector()`

**Add a placeholder:** Register in `core/validator.py` → `REQUIRED_PLACEHOLDERS` and `core/injector.py` → `LocalInjector.PLACEHOLDER_MAP`

**Change the letter structure:** Update `REQUIRED_SECTIONS` in `core/validator.py` and the skeleton in `services/claude_service.py`

**Export to PDF or email-ready HTML:** Add a post-processing step in `core/generator.py` after `FINALIZED`

---

## Built With

- [Anthropic Claude API](https://docs.anthropic.com)
- [BeautifulSoup4](https://www.crummy.com/software/BeautifulSoup/)
- [python-dotenv](https://github.com/theskumar/python-dotenv)
- [pytest](https://pytest.org)

---

## About

Built and maintained by **Bravin Ouma**.

Teklini builds operational digital systems that generate revenue and save time for businesses.
- LinkedIn: [linkedin.com/in/bravin-ouma](https://www.linkedin.com/in/bravin-ouma/)
- GitHub: [github.com/bmcouma](https://github.com/bmcouma)
- Email: teklinitechnologies@gmail.com

---

*"Building what the system actually requires."*
