# AI HTML Letter Generator

**Constraint-Guided AI Rendering System with Multi-Agent Separation**

Built by [Bravin Ouma](https://github.com/bmcouma) | [Teklini Technologies](https://bmcouma.github.io/teklini-technologies-com/)

---

## Why This System Exists

Most AI-powered document generators share the same failure mode: they give the model full creative and structural control, then hope the output is consistent. That approach works for demos. It does not work for production.

This system exists to answer a different question:

> How do you give an AI model genuine design freedom while guaranteeing that the output always conforms to a fixed structural contract?

The answer is not better prompting. It is architectural separation. Design and content live in completely isolated domains. Structure is enforced programmatically at every stage — not assumed. Every generated letter is validated before injection, fingerprinted for uniqueness, and validated again after injection. Every decision the system makes is logged to an inspectable audit trail.

The result is a system that can generate thousands of visually unique, professionally designed letters — and every single one will have the same structure, the same sections in the same order, and the same placeholder schema. The AI handles creativity within defined constraints. The system enforces the constraints. Neither interferes with the other.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        USER INPUT                               │
│          count + color + layout + spacing + injector            │
└──────────────────────────────┬──────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                    DESIGN RANDOMIZER                            │
│  Builds a deterministic config object from preset parameter     │
│  pools: 8 palettes × 8 font pairs × 6 layouts × 6 step styles  │
│  43,000+ unique design combinations before Claude styling       │
└──────────────────────────────┬──────────────────────────────────┘
                               │ design_config dict
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                      CLAUDE API                                 │
│  Receives: fixed HTML skeleton + design_config                  │
│  Produces: styled HTML with {{PLACEHOLDER}} tokens intact       │
│  Cannot: add sections, change IDs, remove placeholders          │
│  Retries: up to 3× on API failure or malformed output           │
└──────────────────────────────┬──────────────────────────────────┘
                               │ raw HTML
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                  PRE-INJECTION VALIDATOR                        │
│  Checks: required section IDs present                           │
│  Checks: all 12 placeholder tokens intact                       │
│  Checks: no forbidden content (script, iframe, JS events)       │
│  Checks: CTA button present, 3 step blocks present              │
│  Fail → REJECTED → retry with new design                        │
└──────────────────────────────┬──────────────────────────────────┘
                               │ validated HTML
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                  DESIGN FINGERPRINTER                           │
│  Extracts style signature: colors, class tokens, attribute set  │
│  Computes SHA-256 of normalized style representation            │
│  Checks: exact hash match against previous outputs              │
│  Checks: style token similarity above 82% threshold             │
│  Duplicate → DUPLICATE state → retry with new design            │
└──────────────────────────────┬──────────────────────────────────┘
                               │ unique HTML
                               ▼
┌──────────────────────────────────────────────────────────────────┐
│                    CONTENT INJECTOR                              │
│  LocalInjector (default): deterministic placeholder replacement  │
│  ManusInjector (optional): Manus.im API with strict instruction  │
│  Both implement ContentInjector abstract interface               │
│  Swappable with one CLI flag. Pipeline does not change.          │
└──────────────────────────────┬───────────────────────────────────┘
                               │ injected HTML
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                POST-INJECTION INTEGRITY VALIDATOR               │
│  Three-layer DOM normalization before hashing:                  │
│    Layer 1 — Structural (tag names, IDs, classes): HASHED       │
│    Layer 2 — Semantic placeholders: CANONICALIZED               │
│    Layer 3 — Runtime values (URLs, text, addresses): EXCLUDED   │
│  Pre-hash must equal post-hash. Structural change → REJECTED    │
│  Fallback: auto-retry with LocalInjector before rejecting       │
└──────────────────────────────┬──────────────────────────────────┘
                               │ verified HTML
                               ▼
┌─────────────────────────────────────────────────────────────────┐
│                         OUTPUT                                  │
│  Writes: outputs/letter_NNN_TIMESTAMP.html                      │
│  Logs:   outputs/audit_log.jsonl (append-only, every letter)    │
│  Stores: outputs/.fingerprints.json (cross-run deduplication)   │
└─────────────────────────────────────────────────────────────────┘
```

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

**Failure: Design fingerprint collision at scale**
When generating 20+ letters in a single run, Claude begins to converge toward familiar color arrangements and step card patterns even with varied design configs. The fingerprinter catches this using SHA-256 exact match plus an 82% style token similarity threshold. Collisions trigger a new design config and a fresh Claude call without interrupting the batch.

**Failure: Manus modifying layout**
If Manus is used as the injection backend and it modifies HTML structure (not just text), the post-injection integrity validator catches it via structural hash comparison and automatically retries with `LocalInjector` as a fallback. If `LocalInjector` also fails the integrity check, the letter is rejected. This has never occurred with `LocalInjector` because its injection logic is deterministic and constrained to registered placeholders only.

**Failure: All retries exhausted**
If a letter fails validation, fingerprinting, or injection across all four attempts, it transitions to `FAILED`. The batch continues. The failure is logged to `outputs/audit_log.jsonl` with the full state trail. No partial or corrupted output is written to disk.

---

## Fixed Letter Structure

Every generated letter uses these sections in this exact order. The structure is identical across every letter. The design is never the same twice.

| Section ID | Contents |
|-----------|---------|
| `#letter-header` | Clean, elegant, branded. Not oversized. |
| `#hero-section` | One short phrase (`{{HERO_PHRASE}}`). Visually dominant. |
| `#content-section` | `{{PARAGRAPH_1}}`, `{{PARAGRAPH_2}}`, and `#steps-container` |
| `#steps-container` | Three steps: titles, text, and step styling per design config |
| `#cta-section` | One button: `{{CTA_LABEL}}` linking to `{{CTA_LINK}}` |
| `#letter-footer` | Random German address + company info. No email, phone, or names. |

---

## Quick Start

### 1. Clone and install

```bash
git clone https://github.com/bmcouma/ai-html-letter-generator.git
cd ai-html-letter-generator
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Add your ANTHROPIC_API_KEY to .env
```

### 3. Run

```bash
# Interactive mode (guided prompts)
python main.py

# Generate 5 letters with CLI flags
python main.py --count 5

# With design preferences
python main.py --count 10 --color "Ocean" --layout minimal-clean --spacing spacious

# Using Manus injection backend
python main.py --count 3 --injector manus

# Validate environment without generating
python main.py --dry-run
```

### 4. Inspect output

Generated letters: `outputs/letter_NNN_TIMESTAMP.html`
Audit log: `outputs/audit_log.jsonl`

---

## CLI Reference

```
python main.py [--count N] [--injector {local,manus}] [--color TEXT]
               [--layout STYLE] [--spacing {compact,balanced,spacious}]
               [--dry-run]

  --count      Number of letters to generate (1-50)
  --injector   Injection backend: local (default) or manus
  --color      Color palette partial name match (e.g. "Ocean", "Slate")
  --layout     Layout style: centered-card | full-bleed | left-accented |
               boxed-sections | minimal-clean | layered-depth
  --spacing    Spacing scale: compact | balanced | spacious
  --dry-run    Check environment and config without generating
```

---

## Running Tests

```bash
python -m pytest tests/ -v
```

**43 tests across 7 classes:**

| Class | What It Tests |
|-------|--------------|
| `TestSchemaValidation` | Required sections, placeholder presence, forbidden content, short/empty HTML |
| `TestImmutabilityValidation` | Pre/post injection hash stability, structural modification detection |
| `TestDesignVariation` | Config uniqueness, preference application, German address structure, no email/phone in company info |
| `TestFingerprintUniqueness` | Hash consistency, duplicate detection, similarity store registration |
| `TestLocalInjector` | Placeholder replacement, structure preservation, empty content behavior |
| `TestPipelineStateMachine` | State transitions, audit trail, retry logic, terminal states, JSON serialization |
| `TestStructuralHashNormalization` | Three-layer DOM normalization — the core correctness proof for injection integrity |

---

## Project Structure

```
ai-html-letter-generator/
│
├── main.py                      # CLI entry point, interactive + argument modes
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
│   ├── validator.py             # Pre/post injection validation, three-layer hash
│   └── injector.py              # ContentInjector base, LocalInjector, ManusInjector
│
├── utils/
│   ├── randomizer.py            # Design config builder, German address/company generator
│   └── fingerprint.py           # SHA-256 fingerprinting, similarity check, store I/O
│
├── tests/
│   └── test_all.py              # Full pytest suite (43 tests)
│
├── outputs/                     # Generated HTML + audit_log.jsonl (git-ignored)
│
├── .env.example
├── requirements.txt
└── README.md
```

---

## Design Parameter Space

**Color Palettes:** Midnight Corporate · Forest Executive · Slate Premium · Crimson Authority · Ocean Depth · Charcoal Minimal · Amber Business · Teal Modern

**Font Pairs:** Playfair Display/Source Sans Pro · Montserrat/Open Sans · Merriweather/Lato · Raleway/Nunito · Libre Baskerville/Roboto · Josefin Sans/PT Sans · Cormorant Garamond/Poppins · DM Serif Display/DM Sans

**Layout Styles:** `centered-card` · `full-bleed` · `left-accented` · `boxed-sections` · `minimal-clean` · `layered-depth`

**Step Layouts:** `numbered-cards` · `icon-row` · `timeline-vertical` · `highlighted-blocks` · `bordered-list` · `split-grid`

**Combined variation space:** 8 × 8 × 6 × 6 × 3 × 5 = **17,280 base combinations** across main parameters alone, before border radius, shadow intensity, and decoration style variations.

---

## Extending the System

**Add a color palette:** `config/design_presets.py` → `COLOR_PALETTES`

**Add an injection backend:** Subclass `ContentInjector` in `core/injector.py`, register in `get_injector()`

**Add a placeholder:** Register in `core/validator.py` → `REQUIRED_PLACEHOLDERS` and `core/injector.py` → `LocalInjector.PLACEHOLDER_MAP`

**Change the letter structure:** Update `REQUIRED_SECTIONS` in `core/validator.py` and the skeleton in `services/claude_service.py`

**Export to PDF or email-ready HTML:** Add a post-processing step in `core/generator.py` after `FINALIZED`

---

## Push to GitHub

```bash
git init
git add .
git commit -m "feat: constraint-guided AI letter generation system with structural integrity enforcement"
git branch -M main
git remote add origin https://github.com/bmcouma/ai-html-letter-generator.git
git push -u origin main
```

---

## Built With

- [Anthropic Claude API](https://docs.anthropic.com)
- [BeautifulSoup4](https://www.crummy.com/software/BeautifulSoup/)
- [python-dotenv](https://github.com/theskumar/python-dotenv)
- [pytest](https://pytest.org)

---

## About

Built and maintained by **Bravin Ouma**, Founder of [Teklini Technologies](https://bmcouma.github.io/teklini-technologies-com/).

Teklini builds operational digital systems that generate revenue and save time for businesses.

- Website: [bmcouma.github.io/teklini-technologies-com](https://bmcouma.github.io/teklini-technologies-com/)
- LinkedIn: [linkedin.com/in/bravin-ouma](https://www.linkedin.com/in/bravin-ouma/)
- GitHub: [github.com/bmcouma](https://github.com/bmcouma)
- Email: teklinitechnologies@gmail.com

---

*"Do not build what the client described. Build what the system actually requires."*
