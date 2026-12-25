"""Locked Art DNA presets for V Stories.

Matches the user's uploaded Indian 2D village backgrounds (day/night) and
semi-realistic cel-shaded Indian character references, plus Dream Toon Royal.
"""

from typing import Dict

STYLE_PRESETS: Dict[str, Dict[str, str]] = {
    "v_stories_village_hd": {
        "id": "v_stories_village_hd",
        "name": "V Stories Village HD",
        "subtitle": "Lush Indian Village & Semi-Realistic 2D Characters",
        "bg_day_dna": (
            "Indian 2D animated story background art, lush traditional Indian village, "
            "vibrant banyan tree with stone chabutra, terracotta-tiled and thatched mud huts, "
            "warm golden dirt pathways, green fields and palm trees under bright blue sky with soft clouds, "
            "rich painterly gouache lighting, clean 2D animation background, 16:9 widescreen, "
            "ultra crisp HD, no characters, no people, no text, no watermark"
        ),
        "bg_night_dna": (
            "Indian 2D animated story background art at starry night, peaceful Indian village huts "
            "and roadside dhaba glowing with warm amber oil-lamp and streetlight glow, crescent moon "
            "in deep indigo starry sky, soft shadows on dirt road and lush trees, rich painterly 2D "
            "animation background, 16:9 widescreen, ultra crisp HD, no characters, no people, no text, no watermark"
        ),
        "character_dna": (
            "Indian 2D cel-shaded semi-realistic cartoon character illustration, clean thin dark outlines, "
            "natural human proportions (not chibi, not stickman), warm expressive Indian facial features, "
            "authentic traditional Indian village clothing (kurta-dhoti with gamchha, bordered cotton saree "
            "with bindi, sadhu saffron robes, or kurta-pajama), soft cel shading, full body standing cleanly "
            "centered on a solid pure bright green chroma-key background (#00FF00), zero shadows on background, "
            "no text, no watermark"
        ),
        "prop_dna": (
            "Indian 2D animated cartoon prop illustration, clean dark outlines, warm painterly cel shading, "
            "isolated cleanly centered on a solid pure bright green background (#00FF00), no people, no text"
        ),
    },
    "dream_toon_royal": {
        "id": "dream_toon_royal",
        "name": "Dream Toon Royal",
        "subtitle": "Classic Indian Moral Kahani & Palace Style",
        "bg_day_dna": (
            "Classic Indian 2D animated Hindi Kahaniya background, ornate royal Indian palace courtyard "
            "or vibrant traditional bazaar, carved sandstone arches, rich warm golden sunlight, "
            "colorful painted 2D animation scenery in Dream Toon / Panchatantra style, 16:9 widescreen, "
            "crisp HD, no characters, no people, no text, no watermark"
        ),
        "bg_night_dna": (
            "Classic Indian 2D animated Hindi Kahaniya night background, mysterious moonlit royal palace "
            "corridor or foggy village street with warm glowing mashal torches and lanterns, dramatic "
            "deep blue night sky, 2D animation scenery, 16:9 widescreen, crisp HD, no characters, no text"
        ),
        "character_dna": (
            "Classic Indian 2D animated Hindi Kahaniya character in Dream Toon / AutoDraft AI studio style, "
            "clean crisp black outlines, expressive semi-realistic Indian features, vibrant royal or folk "
            "Indian attire, full body cleanly centered on a solid pure bright green background (#00FF00), "
            "flat even lighting, no background elements, no text, no watermark"
        ),
        "prop_dna": (
            "Classic Indian 2D animated cartoon prop in Dream Toon style, crisp outlines, rich colors, "
            "isolated on a solid pure bright green background (#00FF00), no text"
        ),
    },
    "custom": {
        "id": "custom",
        "name": "Custom Style",
        "subtitle": "Your Custom Visual Direction",
        "bg_day_dna": (
            "High-detail 2D animated story background, rich atmospheric lighting, clean painterly style, "
            "16:9 widescreen, crisp HD, no characters, no text, no watermark"
        ),
        "bg_night_dna": (
            "High-detail 2D animated story night background, dramatic warm moonlight and lantern glow, "
            "16:9 widescreen, crisp HD, no characters, no text, no watermark"
        ),
        "character_dna": (
            "Clean 2D cel-shaded semi-realistic animated character illustration, natural proportions, "
            "crisp dark outlines, full body centered on solid pure bright green background (#00FF00), "
            "no text, no watermark"
        ),
        "prop_dna": (
            "Clean 2D animated prop illustration, centered on solid pure bright green background (#00FF00), no text"
        ),
    },
}


def get_style(style_id: str, custom_prompt: str = "") -> Dict[str, str]:
    base = STYLE_PRESETS.get(style_id, STYLE_PRESETS["v_stories_village_hd"]).copy()
    if style_id == "custom" and custom_prompt.strip():
        cp = custom_prompt.strip()
        base["bg_day_dna"] = f"{cp}, daytime 2D animation background, 16:9 widescreen, no characters, no text"
        base["bg_night_dna"] = f"{cp}, starry night 2D animation background, warm lighting, 16:9, no characters, no text"
        base["character_dna"] = (
            f"{cp}, clean 2D cel-shaded full body character centered on solid bright green (#00FF00), no text"
        )
    return base
