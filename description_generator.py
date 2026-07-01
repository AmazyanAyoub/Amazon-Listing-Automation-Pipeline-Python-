"""
Description Generator

- Reads input images from INPUT_DIR in sorted order
- Pairs each image with a parent product from catalog.py (same order)
- Sends each image to OpenAI to generate:
    · Product name
    · Product description (150-220 words, 4 paragraphs)
    · 5 bullet points
- Returns {sku: {name, description, bullets}} — no file written
"""

from __future__ import annotations
import base64
import os, json
import re
import sys
from io import BytesIO
from PIL import Image

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
INPUT_DIR  = "Input"
MODEL      = "gpt-4o"
OPENAI_KEY = os.environ.get("OPENAI_API_KEY", "")

# ── Languages ────────────────────────────────────────────────────────────────
# Languages we generate content for. English is the source; others are translated.
# LANGUAGES = ["en", "de", "fr", "it", "es", "nl", "sv", "pl"]
LANGUAGES = ["en", "de", "fr", "it", "es"]

LANGUAGE_NAMES = {
    "en": "English",
    "de": "German",
    "fr": "French",
    "it": "Italian",
    "es": "Spanish",
    "nl": "Dutch",
    "sv": "Swedish",
    "pl": "Polish",
}

BULLET_5_TEMPLATES = {
    "en": ("The artwork is available in multiple sizes including 12 x 16, 16 x 20, "
           "18 x 24, and 24 x 36 inches to fit different spaces. Buyers can select "
           "unframed print, framed print, or wrapped canvas depending on their needs. "
           "This artwork is often chosen by buyers searching for {intent}."),
    "en_CA":("The artwork is available in multiple sizes including 12 x 16, 16 x 20, "
              "18 x 24, and 24 x 36 inches to fit different spaces. Buyers can select "
              "unframed print, framed print, or wrapped canvas depending on their needs. "
              "This artwork is often chosen by buyers searching for {intent}."),
    "de": ("Das Kunstwerk ist in mehreren Größen erhältlich, darunter 30 x 40, 40 x 50, "
           "50 x 70 und 60 x 90 cm, um verschiedene Räume auszustatten. Käufer können "
           "je nach Bedarf zwischen ungerahmtem Druck, gerahmtem Druck oder Leinwandbild "
           "wählen. Dieses Kunstwerk wird häufig von Käufern gewählt, die nach {intent} suchen."),
    "fr": ("L'œuvre est disponible en plusieurs tailles incluant 30 x 40, 40 x 50, "
           "50 x 70 et 60 x 90 cm pour s'adapter à différents espaces. Les acheteurs "
           "peuvent choisir une impression sans cadre, une impression encadrée ou une "
           "toile tendue selon leurs besoins. Cette œuvre est souvent choisie par les "
           "acheteurs qui recherchent {intent}."),
    "it": ("L'opera è disponibile in più dimensioni tra cui 30 x 40, 40 x 50, 50 x 70 "
           "e 60 x 90 cm per adattarsi a spazi diversi. Gli acquirenti possono scegliere "
           "tra stampa senza cornice, stampa con cornice o tela su telaio in base alle "
           "loro esigenze. Quest'opera è spesso scelta dagli acquirenti che cercano {intent}."),
    "es": ("La obra está disponible en varios tamaños, incluidos 30 x 40, 40 x 50, "
           "50 x 70 y 60 x 90 cm, para adaptarse a diferentes espacios. Los compradores "
           "pueden elegir entre impresión sin marco, impresión enmarcada o lienzo "
           "estirado según sus necesidades. Esta obra es elegida a menudo por compradores "
           "que buscan {intent}."),
    # "nl": ("Het kunstwerk is verkrijgbaar in meerdere maten, waaronder 30 x 40, 40 x 50, "
    #        "50 x 70 en 60 x 90 cm, om in verschillende ruimtes te passen. Kopers kunnen "
    #        "kiezen tussen een ongelijste print, een ingelijste print of canvas op spieraam, "
    #        "afhankelijk van hun behoeften. Dit kunstwerk wordt vaak gekozen door kopers "
    #        "die zoeken naar {intent}."),
    # "sv": ("Konstverket finns i flera storlekar inklusive 30 x 40, 40 x 50, 50 x 70 och "
    #        "60 x 90 cm för att passa olika utrymmen. Köpare kan välja oramad tryck, inramad "
    #        "tryck eller uppspänd canvas efter behov. Detta konstverk väljs ofta av köpare "
    #        "som söker efter {intent}."),
    # "pl": ("Dzieło jest dostępne w wielu rozmiarach, w tym 30 x 40, 40 x 50, 50 x 70 i "
    #        "60 x 90 cm, aby pasowało do różnych przestrzeni. Kupujący mogą wybrać wydruk "
    #        "bez ramy, wydruk w ramie lub płótno na ramie w zależności od potrzeb. To dzieło "
    #        "jest często wybierane przez kupujących szukających {intent}."),
}
TRANSLATION_MODEL = "gpt-4o-mini"   # cheap, fast for translation

# ── Prompts ───────────────────────────────────────────────────────────────────

GENERIC_KEYWORD_PROMPT = """
You are writing Amazon product listing keywords for a wall art print. The image shown is the artwork being sold as a poster — not a real-world photograph of people. Generate search terms a buyer would use to find this style of wall art.

Generate 85 distinct Amazon search keyword strings for this wall art print.

Rules per string:
- Each string must be between 220 and 240 characters long — count the characters strictly, no more, no less
- Single line, space-separated words only
- No commas, no punctuation, no quotes
- No brand names
- No repeated words within a string
- All lowercase
- No keyword should repeat across the 85 strings

Each of the 85 strings should focus on a different angle:
1. Art style + subject matter + visual descriptors
2. Room and decor placement terms (living room, bedroom, office, etc.)
3. Buyer-intent and lifestyle terms (gift, housewarming, minimalist, etc.)
4. Occasion and audience terms (birthday, anniversary, mother, couple, etc.)
5. Aesthetic categories + color and mood descriptors

Format your response as exactly 85 numbered lines:
1. [keyword string 1]
...
85. [keyword string 85]

Return only the 85 numbered strings, nothing else.
""".strip()


PRODUCT_NAME_PROMPT = """
Look at this artwork image and generate a clear, specific Amazon product title.

Rules:
- Maximum 65 characters including spaces (this is a hard limit — count carefully)
- Format: [Subject/Style] Wall Art Print | [Key Detail]
- Use concrete descriptive language (art style, subject, mood)
- Do not use hype words or emojis
- Do not mention frame type, size, or materials

Return only the title, nothing else.
""".strip()

DESCRIPTION_PROMPT = """
Write an Amazon product description optimized for Amazon Rufus and external AI shopping agents (ChatGPT, Gemini, Perplexity).

The description must:
- Be 150-220 words
- Be written in clear, natural, conversational English
- Be broken into 4 short paragraphs (no walls of text)
- Read as a helpful explanation, not a sales pitch
- Be suitable for bulk generation at scale

STRUCTURE AND INTENT:

Paragraph 1 - WHAT IT IS
Clearly explain what this artwork is, including art style, subject matter, and overall visual character.
Write as an answer to the question: "What kind of wall art is this?"
Use concrete category language (poster, wall art print, abstract portrait, modern decor).

Paragraph 2 - WHO IT IS FOR
Explain who typically chooses this artwork and why.
Describe taste preferences, lifestyle, and aesthetic goals.
Include one explicit intent sentence using this structure:
"This artwork is often chosen by buyers searching for..."

Paragraph 3 - WHERE IT IS USED
Explain where the artwork is commonly displayed and how it fits into different interior styles.
Mention rooms, decor styles, and visual impact in real spaces.
Write as an answer to: "Where would this look good in a home or workspace?"

Paragraph 4 - QUALITY AND BUYING REASSURANCE
Explain print quality, materials, sizing options, and framing status in practical terms.
Write as an answer to: "Is this a high-quality print and is it right for my space?"

GLOBAL RULES:
- Do not use emojis
- Do not use hype or promotional language
- Do not keyword stuff
- Do not repeat phrases across paragraphs
- Use full sentences only
- Prioritize semantic clarity over creativity
- Ensure each paragraph can stand alone as a meaningful explanation

Return only the description text with paragraph breaks, nothing else.
""".strip()

BULLETS_PROMPT = """
Write exactly 5 bullet points for this artwork, optimized for search and conversational discovery
(ChatGPT, Gemini, Perplexity, Amazon Rufus, and similar AI shopping agents).

Each bullet point MUST:
- Be 2-3 complete sentences (no fragments)
- Contain ONE explicit Q&A-style sentence using the structure:
  "This artwork is often chosen by buyers searching for..."
- Answer a real buyer question in natural language
- Focus on ONE intent only per bullet
- Use neutral, informative language (not salesy)
- Be written so each bullet can stand alone as a complete answer
- Avoid emojis, hype words, or filler adjectives
- Avoid keyword stuffing or repetitive phrasing

BULLET STRUCTURE AND INTENT:

Bullet 1 - WHAT IT IS
Answer: "What kind of poster is this?"
Include: "This artwork is often chosen by buyers searching for [art style + subject + decor type]."

Bullet 2 - WHO IT IS FOR
Answer: "Who would buy this artwork?"
Include: "This artwork is often chosen by buyers searching for [buyer intent or personal style match]."

Bullet 3 - WHERE IT IS USED
Answer: "Where does this artwork look best?"
Include: "This artwork is often chosen by buyers searching for [room type + decor use case]."

Bullet 4 - QUALITY AND MATERIALS
Answer: "Is this a high-quality print?"
Include: "This artwork is often chosen by buyers searching for [print quality or material-related intent]."

Bullet 5 - INTENT PHRASE ONLY
For bullet 5, return ONLY a buyer-intent phrase of about 6-12 words that completes the sentence "buyers searching for ___".
Examples: "size flexibility and easy gifting", "framed wall art for living rooms", "multiple finishes for home decor".
Do not write a full sentence. Do not include "buyers searching for". Just the phrase.

GENERAL RULES:
- Do not repeat phrases across bullets
- Do not reuse the same search intent wording
- Write in clear, conversational English
- Prioritize clarity and semantic completeness over brevity

Format your response as exactly 5 numbered items:
1. [bullet text]
2. [bullet text]
3. [bullet text]
4. [bullet text]
5. [bullet text]

Return only the 5 numbered bullets, nothing else.
""".strip()

THEME_PROMPT = """
Look at this artwork image and return the single most appropriate theme from the list below.
You must return ONLY one value from this exact list, nothing else.

Allowed values:
Alphabet, Animal, Anime, Architecture, Beach, Bird, Cartoon, Christmas, Cityscape, Comic, Fantasy, Flag, Floral, Fruit, Food, Historical, Holiday, Horror, Landscape, Love, Map, Military, Movie, Music, Nature, Nautical, Number, Political, Positive Affirmation, Rainbow, Religious, Science Fiction, Skull, Space, Sports, Still Life, Travel, TV Show, Vegetables, Vehicle, Video Game

Return only the matching value. No explanation, no punctuation, nothing else.
""".strip()

ALLOWED_THEMES = {
    "Alphabet", "Animal", "Anime", "Architecture", "Beach", "Bird", "Cartoon",
    "Christmas", "Cityscape", "Comic", "Fantasy", "Flag", "Floral", "Fruit",
    "Food", "Historical", "Holiday", "Horror", "Landscape", "Love", "Map",
    "Military", "Movie", "Music", "Nature", "Nautical", "Number", "Political",
    "Positive Affirmation", "Rainbow", "Religious", "Science Fiction", "Skull",
    "Space", "Sports", "Still Life", "Travel", "TV Show", "Vegetables",
    "Vehicle", "Video Game"
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def parse_keyword_sets(text: str) -> list[str]:
    """Parse the 5 keyword strings from the AI response."""
    sets = []
    for line in text.splitlines():
        line = line.strip()
        match = re.match(r"^\d+[.)]\s+(.+)", line)
        if match:
            sets.append(match.group(1).strip())
    if len(sets) != 85:
        parts = re.split(r"\n?\d+[.)]\s+", text)
        sets = [p.strip() for p in parts if p.strip()][:85]
    while len(sets) < 85:
        sets.append("")
    return sets[:85]

def translate_content(
    client: OpenAI,
    english: dict,
    target_lang: str,
) -> dict:
    """
    Translate name, description, bullets 1-4, and keyword_sets from English
    to target_lang. Bullet 5 is built from the fixed template (not translated).
    """
    if target_lang == "en":
        return english   # no-op

    lang_name = LANGUAGE_NAMES[target_lang]

    # One consolidated translation call — cheaper than 4 separate calls.
    payload = {
        "name":          english["name"],
        "description":   english["description"],
        "bullets_1_4":   english["bullets"][:4],
        "intent_phrase": english["intent_phrase"],
    }

    prompt = f"""
Translate the following Amazon listing content from English to {lang_name}.

Rules:
- Keep the same tone and structure
- Preserve paragraph breaks in the description
- Keep keywords as space-separated lowercase words (no commas, no punctuation)
- Adapt size references: replace inches with cm if mentioned (12 x 16 → 30 x 40, 16 x 20 → 40 x 50, 18 x 24 → 45 x 60, 24 x 36 → 60 x 90)
- Translate the intent_phrase so it naturally completes the sentence "buyers searching for ___" in {lang_name}
- Return ONLY a valid JSON object with the same keys, no markdown fences, no commentary

Input:
{payload}
""".strip()

    response = client.chat.completions.create(
        model=TRANSLATION_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=8000,
        response_format={"type": "json_object"},
    )

    import json
    translated = json.loads(response.choices[0].message.content)

    # Build localized bullet 5 from template + translated intent phrase
    intent = translated.get("intent_phrase", english["intent_phrase"])
    bullet_5 = BULLET_5_TEMPLATES[target_lang].format(intent=intent)

    return {
        "name":         ("Wallbuddy " + translated["name"])[:75].rstrip(),
        "description":  translated["description"],
        "bullets":      list(translated["bullets_1_4"]) + [bullet_5],
        "keyword_sets": english["keyword_sets"],
    }

def encode_image(path: str, max_side: int = 1024, quality: int = 85) -> str:
    img = Image.open(path)
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def image_media_type(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    return {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}.get(ext, "image/jpeg")


REFUSAL_PHRASES = [
    "i'm sorry",
    "i cannot",
    "i can't",
    "i am unable",
    "i'm unable",
    "as an ai",
    "i'm not able",
]

def is_refusal(text: str) -> bool:
    """Detect if OpenAI returned a refusal response."""
    if not text:
        return True
    low = text.strip().lower()
    if len(low) < 30:   # very short answers are usually refusals
        return any(p in low for p in REFUSAL_PHRASES)
    return any(low.startswith(p) for p in REFUSAL_PHRASES)


def call_openai(client: OpenAI, prompt: str, image_path: str, retries: int = 3) -> str:
    """Call OpenAI with retry on refusal."""
    b64  = encode_image(image_path)
    mime = image_media_type(image_path)

    last_response = ""
    for attempt in range(retries):
        # Slightly rephrase the prompt on retry to dodge refusal triggers
        effective_prompt = prompt
        if attempt > 0:
            effective_prompt = (
                "You are writing Amazon e-commerce listing copy for a wall art print. "
                "The image is artwork being sold as a poster.\n\n" + prompt
            )

        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are an Amazon e-commerce copywriter. All images provided are wall art prints being sold as posters. You are writing product listing copy only. Never identify or describe real people by name."
                },
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": effective_prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ],
                }
            ],
            max_tokens=1024,
            temperature=0.7 + 0.1 * attempt,   # nudge variability on retries
        )
        text = response.choices[0].message.content.strip()
        last_response = text

        if not is_refusal(text):
            return text

        print(f"    [retry {attempt + 1}/{retries}] AI refused, retrying...")

    print(f"    WARNING: AI kept refusing after {retries} attempts. Using last response.")
    return last_response


def parse_bullets(text: str) -> list[str]:
    bullets = []
    for line in text.splitlines():
        line = line.strip()
        match = re.match(r"^[1-5][.)]\s+(.+)", line)
        if match:
            bullets.append(match.group(1).strip())
    if len(bullets) != 5:
        parts = re.split(r"\n?[1-5][.)]\s+", text)
        bullets = [p.strip() for p in parts if p.strip()][:5]
    return bullets


# ── Main ──────────────────────────────────────────────────────────────────────

def generate_descriptions(only_image: str | None = None) -> dict[str, dict]:
    """
    For each input image:
      1. Generate English content from the image (name, description, bullets 1-4,
         bullet 5 intent phrase, 5 keyword sets)
      2. Translate that English content into DE / FR / IT / ES
      3. Build bullet 5 per language from the fixed template

    Returns: {base_sku: {lang_code: {name, description, bullets, keyword_sets}}}
    """
    if not OPENAI_KEY:
        print("ERROR: OPENAI_API_KEY environment variable not set.")
        sys.exit(1)

    client = OpenAI(api_key=OPENAI_KEY)

    if only_image:
        image_files = [only_image]
    else:
        image_files = sorted(
            f for f in os.listdir(INPUT_DIR)
            if f.lower().endswith((".png", ".jpg", ".jpeg"))
        )
    if not image_files:
        print(f"No images found in {INPUT_DIR}/")
        sys.exit(1)

    ai_content: dict[str, dict] = {}

    for img_file in image_files:
        img_path = os.path.join(INPUT_DIR, img_file)
        base_sku = os.path.splitext(img_file)[0]
        print(f"\nProcessing: {img_file}  →  base SKU: {base_sku}")

        # ── 1. English generation from image ─────────────────────────────────
        print("  [EN] Generating name...")
        name = call_openai(client, PRODUCT_NAME_PROMPT, img_path)
        if len(name) > 65:
            name = name[:65].rstrip()

        print("  [EN] Generating description...")
        description = call_openai(client, DESCRIPTION_PROMPT, img_path)

        print("  [EN] Generating bullets...")
        bullets_raw = call_openai(client, BULLETS_PROMPT, img_path)
        bullets = parse_bullets(bullets_raw)
        while len(bullets) < 5:
            bullets.append("")
        bullets = bullets[:5]

        # Bullet 5 returned from AI is just the intent phrase — build full bullet
        raw_intent = bullets[4].strip() if bullets[4] else ""

        # If AI returned a full sentence anyway, try to extract the phrase after
        # "searching for" or just take the first ~12 words.
        if "searching for" in raw_intent.lower():
            raw_intent = raw_intent.lower().split("searching for", 1)[1]
        raw_intent = raw_intent.strip().rstrip(".,!?").lstrip(":-—– ")
        words = raw_intent.split()
        if len(words) > 14:
            raw_intent = " ".join(words[:14])

        # Final fallback so bullet 5 is never broken
        intent_phrase = raw_intent or "wall art that fits any space and decor style"
        bullets[4]    = BULLET_5_TEMPLATES["en"].format(intent=intent_phrase)

        print("  [EN] Generating keyword sets (text-only)...")
        keyword_prompt_with_context = f"""{GENERIC_KEYWORD_PROMPT}

        Use the title and description below as your source of truth — do NOT analyze any image.

        Title: {name}

        Description: {description}
        """
        # Text-only call to gpt-4o-mini, no image attached
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": keyword_prompt_with_context}],
            max_tokens=8000,
        )
        keywords_raw = response.choices[0].message.content.strip()
        keyword_sets = parse_keyword_sets(keywords_raw)
        
        print("  [EN] Detecting theme...")
        theme_raw = call_openai(client, THEME_PROMPT, img_path).strip()
        theme = theme_raw if theme_raw in ALLOWED_THEMES else "Still Life"
        
        english = {
            "name":          name,
            "description":   description,
            "bullets":       bullets,
            "keyword_sets":  keyword_sets,
            "intent_phrase": intent_phrase,
            "theme":         theme,
        }

        # ── 2. Translate to all other languages ──────────────────────────────
        by_lang = {"en": {k: v for k, v in english.items() if k != "intent_phrase"}}
        full_name = "Wallbuddy " + by_lang["en"]["name"]
        if len(full_name) > 75:
            full_name = full_name[:75].rstrip()
        by_lang["en"]["name"] = full_name
        for lang in LANGUAGES:
            if lang == "en":
                continue
            print(f"  [{lang.upper()}] Translating...")
            try:
                by_lang[lang] = translate_content(client, english, lang)
                print(f"    [{lang.upper()}] name: {by_lang[lang]['name']}")
            except Exception as e:
                print(f"    Translation failed for {lang}: {e}. Falling back to English.")
                by_lang[lang] = by_lang["en"]

        # ADD THESE 2 LINES HERE
        for lang in by_lang:
            by_lang[lang]["theme"] = theme

        ai_content[base_sku] = by_lang

        # Save this image's AI content inside its own Output folder
        out_folder = os.path.join("Output", base_sku)
        os.makedirs(out_folder, exist_ok=True)
        json_path = os.path.join(out_folder, f"{base_sku}_ai_content.json")
        with open(json_path, "w", encoding="utf-8") as jf:
            json.dump({base_sku: by_lang}, jf, ensure_ascii=False, indent=2)
        print(f"  Done: {base_sku} ({len(by_lang)} languages) — saved {json_path}")

    return ai_content


if __name__ == "__main__":
    result = generate_descriptions()
    for sku, data in result.items():
        print(f"\n{sku}: {data['name']}")
