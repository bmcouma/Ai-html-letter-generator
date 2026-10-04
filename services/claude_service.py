"""
Claude Service — Handles all communication with the Anthropic Claude API.

Prompting is layered: system rules → design config → HTML contract.
Claude generates design and layout only. It never defines content.
"""

import os
import json
from typing import Optional


CLAUDE_MODEL = "claude-sonnet-4-5"
MAX_TOKENS = 8192


def get_client():
    """Create the Anthropic client only when an API key is actually available."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return None
    try:
        import anthropic
    except Exception:
        return None
    return anthropic.Anthropic(api_key=api_key)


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


def mock_generate_html(design_config: dict) -> str:
    """
    Returns a mock HTML template for testing without API calls.
    Contains all required placeholders and structure.
    Varies extensively based on design_config to avoid duplicate detection.
    """
    import random

    # Extract config values
    palette = design_config.get('palette', {})
    font = design_config.get('font', {})
    layout = design_config.get('layout', 'minimal-clean')
    spacing = design_config.get('spacing', {})
    button_style = design_config.get('button_style', 'pill-solid')
    step_layout = design_config.get('step_layout', 'numbered-cards')
    header_height = design_config.get('header_height', 'standard')
    border_radius = design_config.get('border_radius', '8px')
    shadow_intensity = design_config.get('shadow_intensity', 'subtle')
    decoration_style = design_config.get('decoration_style', 'plain')
    german_address = design_config.get('german_address', {})
    company_info = design_config.get('company_info', {})

    # Colors
    primary = palette.get('primary', '#667eea')
    secondary = palette.get('secondary', '#764ba2')
    accent = palette.get('accent', '#f093fb')
    highlight = palette.get('highlight', '#f5576c')
    bg = palette.get('bg', '#f5f5f5')
    text_color = palette.get('text', '#1e293b')
    muted = palette.get('muted', '#64748b')

    # Fonts
    heading_font = font.get('heading', 'Inter')
    body_font = font.get('body', 'Inter')

    # Spacing
    section_padding = spacing.get('section_padding', '48px 56px')
    element_gap = spacing.get('element_gap', '24px')
    line_height = spacing.get('line_height', '1.65')

    # Create deterministic but varied seed based on config
    config_hash = hash(str(design_config))
    random.seed(config_hash)

    # Layout-specific container styles
    layout_styles = {
        'centered-card': f'max-width: 680px; margin: 40px auto; background: white; border-radius: {border_radius};',
        'full-bleed': f'width: 100%; background: white;',
        'left-accented': f'max-width: 680px; margin: 0 auto; background: white; border-left: 8px solid {primary};',
        'boxed-sections': f'max-width: 680px; margin: 0 auto; background: white; border: 1px solid #e0e0e0; border-radius: {border_radius};',
        'minimal-clean': f'max-width: 600px; margin: 0 auto; background: white;',
        'layered-depth': f'max-width: 650px; margin: 0 auto; background: white; border-radius: {border_radius};',
    }
    container_style = layout_styles.get(layout, layout_styles['minimal-clean'])

    # Shadow intensity
    shadow_styles = {
        'none': '',
        'subtle': 'box-shadow: 0 2px 8px rgba(0,0,0,0.1);',
        'medium': 'box-shadow: 0 4px 16px rgba(0,0,0,0.15);',
        'pronounced': 'box-shadow: 0 8px 32px rgba(0,0,0,0.2);',
    }
    shadow = shadow_styles.get(shadow_intensity, '')

    # Header height variations
    header_heights = {
        'compact': '60px',
        'standard': '80px',
        'tall': '120px',
    }
    header_height_px = header_heights.get(header_height, '80px')

    # Button style variations
    button_styles = {
        'pill-solid': f'background: {primary}; color: white; border-radius: 25px; border: none; padding: 12px 24px;',
        'sharp-solid': f'background: {primary}; color: white; border-radius: 4px; border: none; padding: 12px 24px;',
        'outline-bold': f'background: transparent; color: {primary}; border: 2px solid {primary}; border-radius: 4px; padding: 10px 22px;',
        'gradient-primary': f'background: linear-gradient(90deg, {primary} 0%, {secondary} 100%); color: white; border-radius: 4px; border: none; padding: 12px 24px;',
        'shadow-lifted': f'background: {primary}; color: white; border-radius: 4px; border: none; padding: 12px 24px; box-shadow: 0 4px 12px rgba(0,0,0,0.2);',
        'underline-link': f'background: transparent; color: {primary}; border: none; padding: 8px 16px; text-decoration: underline;',
    }
    button_css = button_styles.get(button_style, button_styles['pill-solid'])

    # Step layout variations
    def generate_steps_html():
        base_step_style = f'padding: 20px; margin-bottom: {element_gap}; border-radius: {border_radius}; line-height: {line_height};'

        if step_layout == 'numbered-cards':
            return f'''
            <div id="steps-container" style="display: flex; flex-direction: column; gap: {element_gap};">
                <div style="{base_step_style} background: linear-gradient(135deg, {primary} 0%, {secondary} 100%); color: white;">
                    <div style="font-size: 24px; font-weight: bold; margin-bottom: 8px;">1</div>
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif;">{{{{STEP_1_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif;">{{{{STEP_1_TEXT}}}}</p>
                </div>
                <div style="{base_step_style} background: {bg}; border: 2px solid {accent};">
                    <div style="font-size: 24px; font-weight: bold; margin-bottom: 8px; color: {primary};">2</div>
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif; color: {text_color};">{{{{STEP_2_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif; color: {muted};">{{{{STEP_2_TEXT}}}}</p>
                </div>
                <div style="{base_step_style} background: {highlight}20; border-left: 4px solid {highlight};">
                    <div style="font-size: 24px; font-weight: bold; margin-bottom: 8px; color: {primary};">3</div>
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif; color: {text_color};">{{{{STEP_3_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif; color: {muted};">{{{{STEP_3_TEXT}}}}</p>
                </div>
            </div>'''

        elif step_layout == 'timeline-vertical':
            return f'''
            <div id="steps-container" style="position: relative; padding-left: 40px;">
                <div style="position: absolute; left: 15px; top: 0; bottom: 0; width: 2px; background: {primary};"></div>
                <div style="{base_step_style} background: {bg}; margin-bottom: {element_gap}; position: relative;">
                    <div style="position: absolute; left: -35px; top: 20px; width: 20px; height: 20px; background: {primary}; border-radius: 50%; color: white; display: flex; align-items: center; justify-content: center; font-weight: bold;">1</div>
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif; color: {text_color};">{{{{STEP_1_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif; color: {muted};">{{{{STEP_1_TEXT}}}}</p>
                </div>
                <div style="{base_step_style} background: {bg}; margin-bottom: {element_gap}; position: relative;">
                    <div style="position: absolute; left: -35px; top: 20px; width: 20px; height: 20px; background: {secondary}; border-radius: 50%; color: white; display: flex; align-items: center; justify-content: center; font-weight: bold;">2</div>
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif; color: {text_color};">{{{{STEP_2_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif; color: {muted};">{{{{STEP_2_TEXT}}}}</p>
                </div>
                <div style="{base_step_style} background: {bg}; position: relative;">
                    <div style="position: absolute; left: -35px; top: 20px; width: 20px; height: 20px; background: {accent}; border-radius: 50%; color: white; display: flex; align-items: center; justify-content: center; font-weight: bold;">3</div>
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif; color: {text_color};">{{{{STEP_3_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif; color: {muted};">{{{{STEP_3_TEXT}}}}</p>
                </div>
            </div>'''

        elif step_layout == 'split-grid':
            return f'''
            <div id="steps-container" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: {element_gap};">
                <div style="{base_step_style} background: {bg}; border: 1px solid {primary}20;">
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif; color: {text_color};">{{{{STEP_1_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif; color: {muted};">{{{{STEP_1_TEXT}}}}</p>
                </div>
                <div style="{base_step_style} background: linear-gradient(135deg, {secondary} 0%, {accent} 100%); color: white;">
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif;">{{{{STEP_2_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif;">{{{{STEP_2_TEXT}}}}</p>
                </div>
                <div style="{base_step_style} background: {highlight}15; border-left: 4px solid {highlight};">
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif; color: {text_color};">{{{{STEP_3_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif; color: {muted};">{{{{STEP_3_TEXT}}}}</p>
                </div>
            </div>'''

        else:  # Default bordered-list or other
            return f'''
            <div id="steps-container" style="display: flex; flex-direction: column; gap: {element_gap};">
                <div style="{base_step_style} background: {bg}; border-left: 4px solid {primary};">
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif; color: {text_color};">{{{{STEP_1_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif; color: {muted};">{{{{STEP_1_TEXT}}}}</p>
                </div>
                <div style="{base_step_style} background: {bg}; border-left: 4px solid {secondary};">
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif; color: {text_color};">{{{{STEP_2_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif; color: {muted};">{{{{STEP_2_TEXT}}}}</p>
                </div>
                <div style="{base_step_style} background: {bg}; border-left: 4px solid {accent};">
                    <h3 style="margin: 0 0 8px 0; font-family: '{heading_font}', serif; color: {text_color};">{{{{STEP_3_TITLE}}}}</h3>
                    <p style="margin: 0; font-family: '{body_font}', sans-serif; color: {muted};">{{{{STEP_3_TEXT}}}}</p>
                </div>
            </div>'''

    # Decoration style variations
    decoration_elements = {
        'plain': '',
        'geometric': f'<div style="position: absolute; top: 20px; right: 20px; width: 40px; height: 40px; background: {primary}20; clip-path: polygon(50% 0%, 0% 100%, 100% 100%);"></div>',
        'gradient-accent': f'<div style="position: absolute; bottom: 0; left: 0; right: 0; height: 4px; background: linear-gradient(90deg, {primary}, {secondary}, {accent});"></div>',
        'rule-lines': f'<div style="position: absolute; top: 0; left: 0; right: 0; height: 2px; background: repeating-linear-gradient(90deg, {primary}, {primary} 10px, transparent 10px, transparent 20px);"></div>',
        'dot-pattern': f'<div style="position: absolute; top: 10px; right: 10px; width: 30px; height: 30px; background-image: radial-gradient(circle, {primary} 2px, transparent 2px); background-size: 6px 6px;"></div>',
    }
    decoration = decoration_elements.get(decoration_style, '')

    # Generate final HTML
    html = f'''<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Professional Letter</title>
    <link href="https://fonts.googleapis.com/css2?family={heading_font.replace(' ', '+')}:wght@400;500;600;700&display=swap" rel="stylesheet">
    <link href="https://fonts.googleapis.com/css2?family={body_font.replace(' ', '+')}:wght@400;500;600&display=swap" rel="stylesheet">
</head>
<body style="margin: 0; padding: 20px; font-family: '{body_font}', sans-serif; background-color: {bg}; color: {text_color}; line-height: {line_height};">
    <div style="{container_style} {shadow} position: relative; overflow: hidden;">
        {decoration}

        <header id="letter-header" style="background: linear-gradient(135deg, {primary} 0%, {secondary} 100%); color: white; padding: {section_padding}; height: {header_height_px}; display: flex; align-items: center; justify-content: center;">
            <h1 style="margin: 0; font-family: '{heading_font}', serif; font-size: 28px; font-weight: 600;">{{{{HERO_PHRASE}}}}</h1>
        </header>

        <section id="hero-section" style="padding: {section_padding}; text-align: center; background-color: {bg};">
            <h1 style="margin: 0 0 {element_gap} 0; font-family: '{heading_font}', serif; font-size: 32px; font-weight: 700; color: {primary};">{{{{HERO_PHRASE}}}}</h1>
            <p style="margin: 0; font-size: 18px; color: {muted}; max-width: 600px; margin: 0 auto;">{{{{PARAGRAPH_1}}}}</p>
        </section>

        <section id="content-section" style="padding: {section_padding};">
            <p style="margin: 0 0 {element_gap} 0; font-size: 16px; color: {text_color};">{{{{PARAGRAPH_2}}}}</p>
            {generate_steps_html()}
        </section>

        <section id="cta-section" style="padding: {section_padding}; text-align: center; background: linear-gradient(135deg, {secondary} 0%, {primary} 100%);">
            <a href="{{{{CTA_LINK}}}}" style="display: inline-block; {button_css} text-decoration: none; font-family: '{body_font}', sans-serif; font-weight: 600; font-size: 16px; transition: all 0.3s ease;">{{{{CTA_LABEL}}}}</a>
        </section>

        <footer id="letter-footer" style="padding: {section_padding}; background-color: #333; color: white; text-align: center; font-size: 14px;">
            <div style="margin-bottom: {element_gap};">
                <strong>{company_info.get('company_name', 'Company Name')}</strong><br>
                {german_address.get('street', 'Street Address')}, {german_address.get('postcode', '12345')} {german_address.get('city', 'City')}, {german_address.get('country', 'Deutschland')}<br>
                {company_info.get('registration', 'HRB 123456')} | {company_info.get('tax_id', 'DE123456789')} | Founded {company_info.get('founded', '2020')}
            </div>
            <div style="display:none;">{{{{HIDDEN_CONTENT}}}}</div>
        </footer>
    </div>
</body>
</html>'''

    return html


def generate_html(design_config: dict, max_retries: int = 3, mode: str = "api") -> Optional[str]:
    """
    Calls Claude API to generate a designed HTML letter, or returns mock HTML.
    Returns raw HTML string or None if all retries fail.
    """
    if mode == "mock":
        print("  Using mock generation (no API call)")
        return mock_generate_html(design_config)

    client = get_client()
    if client is None:
        print("  Claude unavailable → fallback to MOCK generator (deterministic mode)")
        return mock_generate_html(design_config)

    try:
        import anthropic
    except Exception:
        print("  Claude SDK import failed → fallback to MOCK generator (deterministic mode)")
        return mock_generate_html(design_config)

    for attempt in range(1, max_retries + 1):
        try:
            response = client.messages.create(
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
        except Exception as e:
            print(f"  Attempt {attempt}: Unexpected error: {e}")
            if "authentication" in str(e).lower() or "api key" in str(e).lower():
                print("  Claude unavailable → fallback to MOCK generator (deterministic mode)")
                return mock_generate_html(design_config)

    return None


# Fix missing import
import re
