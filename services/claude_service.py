"""
Claude Service — Teklini Technologies
Handles all communication with the Anthropic Claude API.
Prompting is layered: system rules → design config → HTML contract.
Claude generates design and layout only. It never defines content.
"""

import os
import json
import anthropic
from typing import Optional


CLAUDE_MODEL = "claude-sonnet-4-5"
MAX_TOKENS = 8192

CLIENT = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))


SYSTEM_PROMPT = """You are a professional HTML email and letter designer. 
Your ONLY job is to generate a complete, self-contained HTML letter with inline CSS styling.

ABSOLUTE RULES — Never violate these:
1. Output RAW HTML only. No markdown, no code fences, no explanation. HTML starts with <!DOCTYPE html>.
2. The letter structure is FIXED. You must use exactly these section IDs in this exact order:
   - id="letter-header"
   - id="hero-section"
   - id="content-section" (contains id="steps-container")
   - id="cta-section"
   - id="letter-footer"
3. You must include ALL of these placeholder tokens EXACTLY as written — do not modify, translate, or remove them:
   {{HERO_PHRASE}}, {{PARAGRAPH_1}}, {{PARAGRAPH_2}},
   {{STEP_1_TITLE}}, {{STEP_1_TEXT}},
   {{STEP_2_TITLE}}, {{STEP_2_TEXT}},
   {{STEP_3_TITLE}}, {{STEP_3_TEXT}},
   {{CTA_LABEL}}, {{CTA_LINK}}, {{HIDDEN_CONTENT}}
4. Use ALL CSS inline (no <style> blocks) for maximum email compatibility.
5. Use Google Fonts via a <link> tag in the <head>.
6. Never use JavaScript, iframes, or external images.
7. The letter must be fully responsive (max-width: 680px centered).
8. The footer must include the provided German address and company info.
9. The design must feel genuinely unique — not a default template.
10. Do not include any placeholder comments or TODO markers in the output.

Your creative freedom is limited to: colors, typography, spacing, decorative elements, 
button shapes, section backgrounds, step card designs, and visual presentation style.
You have NO freedom over: structure, section order, section IDs, or placeholder tokens."""


def build_user_prompt(design_config: dict) -> str:
    p = design_config["palette"]
    f = design_config["font"]
    addr = design_config["german_address"]
    company = design_config["company_info"]
    spacing = design_config["spacing"]

    return f"""Generate a professional HTML letter using this exact design specification:

DESIGN CONFIGURATION:
- Color Palette: Primary={p['primary']}, Secondary={p['secondary']}, Accent={p['accent']}, Highlight={p['highlight']}, Background={p['bg']}, Text={p['text']}, Muted={p['muted']}
- Heading Font: {f['heading']} (import from Google Fonts)
- Body Font: {f['body']} (import from Google Fonts)
- Layout Style: {design_config['layout']}
- Button Style: {design_config['button_style']}
- Section Padding: {spacing['section_padding']}
- Element Gap: {spacing['element_gap']}
- Line Height: {spacing['line_height']}
- Step Layout: {design_config['step_layout']}
- Header Height: {design_config['header_height']}
- Border Radius: {design_config['border_radius']}
- Shadow Intensity: {design_config['shadow_intensity']}
- Decoration Style: {design_config['decoration_style']}

FOOTER INFORMATION (use exactly as provided):
- Company: {company['company_name']}
- Address: {addr['street']}, {addr['postcode']} {addr['city']}, {addr['country']}
- Registration: {company['registration']}
- Tax ID: {company['tax_id']}
- Founded: {company['founded']}
- No email address, no phone number, no personal names in footer.

REQUIRED STRUCTURE — Follow this skeleton EXACTLY, style it uniquely:

<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Letter</title>
  [Google Fonts link tag]
</head>
<body style="margin:0; padding:0; background-color:{p['bg']}; font-family:'{f['body']}', sans-serif;">
  <div style="max-width:680px; margin:0 auto;">
    
    <!-- Header: Clean, elegant, branded. Not too large. -->
    <header id="letter-header" style="...">
      [Your unique header design using the color palette]
    </header>

    <!-- Hero: One short phrase/title only. Visually strong. -->
    <section id="hero-section" style="...">
      <h1 style="...">{{{{HERO_PHRASE}}}}</h1>
    </section>

    <!-- Content: Two paragraphs + 3 steps in {design_config['step_layout']} layout -->
    <section id="content-section" style="...">
      <p style="...">{{{{PARAGRAPH_1}}}}</p>
      <p style="...">{{{{PARAGRAPH_2}}}}</p>
      
      <div id="steps-container" style="...">
        <div class="step" style="...">
          <h3 style="...">{{{{STEP_1_TITLE}}}}</h3>
          <p style="...">{{{{STEP_1_TEXT}}}}</p>
        </div>
        <div class="step" style="...">
          <h3 style="...">{{{{STEP_2_TITLE}}}}</h3>
          <p style="...">{{{{STEP_2_TEXT}}}}</p>
        </div>
        <div class="step" style="...">
          <h3 style="...">{{{{STEP_3_TITLE}}}}</h3>
          <p style="...">{{{{STEP_3_TEXT}}}}</p>
        </div>
      </div>
    </section>

    <!-- CTA: One stylish responsive button -->
    <section id="cta-section" style="...">
      <a href="{{{{CTA_LINK}}}}" style="...">{{{{CTA_LABEL}}}}</a>
    </section>

    <!-- Footer: German address + company info. No email, no phone, no names. -->
    <footer id="letter-footer" style="...">
      [Footer content using the provided address and company info]
      <div style="display:none;">{{{{HIDDEN_CONTENT}}}}</div>
    </footer>

  </div>
</body>
</html>

Make this design feel completely unique. Apply the {design_config['layout']} layout style creatively. 
Use {design_config['decoration_style']} decorative elements thoughtfully.
Every style choice must serve the design — not repeat a standard template pattern.
Output ONLY the raw HTML. Nothing else."""


def generate_html(design_config: dict, max_retries: int = 3) -> Optional[str]:
    """
    Calls Claude API to generate a designed HTML letter.
    Returns raw HTML string or None if all retries fail.
    """
    for attempt in range(1, max_retries + 1):
        try:
            response = CLIENT.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                messages=[
                    {"role": "user", "content": build_user_prompt(design_config)}
                ],
            )

            raw = response.content[0].text.strip()

            # Strip markdown code fences if Claude added them
            if raw.startswith("```"):
                raw = re.sub(r"^```[a-z]*\n?", "", raw)
                raw = re.sub(r"\n?```$", "", raw)
                raw = raw.strip()

            if raw.startswith("<!DOCTYPE html") or raw.startswith("<html"):
                return raw
            else:
                print(f"  Attempt {attempt}: Claude did not return valid HTML. Retrying...")

        except anthropic.APIConnectionError:
            print(f"  Attempt {attempt}: Connection error. Retrying...")
        except anthropic.RateLimitError:
            print(f"  Attempt {attempt}: Rate limit hit. Waiting 10 seconds...")
            import time
            time.sleep(10)
        except anthropic.APIStatusError as e:
            print(f"  Attempt {attempt}: API error {e.status_code}: {e.message}")

    return None


# Fix missing import
import re
