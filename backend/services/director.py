"""Multi-LLM Director Engine with Automatic Failover.

Supports:
1. Google Gemini API (Key 1 -> Key 2 -> ... automatic rotation)
2. Groq API (fast backup)
3. OpenRouter API (3rd layer :free backup)

Outputs structured Hindi story scenes, locked Character Bible, voice profiles,
camera directions, emotions, and SFX tags.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger("vstories.director")

GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.0-flash",
]
GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "qwen-qwq-32b",
]
OPENROUTER_MODELS = [
    "google/gemini-2.0-flash-exp:free",
    "meta-llama/llama-3.3-70b-instruct:free",
]


def _extract_json(text: str) -> Dict[str, Any]:
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


async def _call_gemini(prompt: str, api_key: str, json_mode: bool = True) -> str:
    async with httpx.AsyncClient(timeout=90.0) as client:
        last_err = None
        for model in GEMINI_MODELS:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={api_key.strip()}"
            )
            payload: Dict[str, Any] = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.7},
            }
            if json_mode:
                payload["generationConfig"]["responseMimeType"] = "application/json"
            try:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    return data["candidates"][0]["content"]["parts"][0]["text"]
                last_err = f"Gemini {model} HTTP {resp.status_code}: {resp.text[:200]}"
                logger.warning(last_err)
            except Exception as exc:
                last_err = str(exc)
                logger.warning("Gemini error: %s", exc)
        raise RuntimeError(last_err or "Gemini failed")


async def _call_openai_compat(
    prompt: str,
    api_key: str,
    base_url: str,
    models: List[str],
    extra_headers: Optional[Dict[str, str]] = None,
) -> str:
    headers = {
        "Authorization": f"Bearer {api_key.strip()}",
        "Content-Type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)
    async with httpx.AsyncClient(timeout=90.0) as client:
        last_err = None
        for model in models:
            payload = {
                "model": model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are an expert Indian 2D animated Hindi Kahaniya film director.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
            }
            try:
                resp = await client.post(f"{base_url}/chat/completions", headers=headers, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    return data["choices"][0]["message"]["content"]
                last_err = f"{base_url} {model} HTTP {resp.status_code}: {resp.text[:200]}"
                logger.warning(last_err)
            except Exception as exc:
                last_err = str(exc)
                logger.warning("OpenAI-compat error: %s", exc)
        raise RuntimeError(last_err or "Provider failed")


async def call_llm_with_failover(
    prompt: str,
    api_keys: Dict[str, str],
    json_mode: bool = True,
) -> str:
    errors: List[str] = []

    # 1. Gemini Keys (supports primary + secondary + comma-separated)
    gemini_list: List[str] = []
    for kname in ("gemini_key_1", "gemini_key_2"):
        val = (api_keys.get(kname) or "").strip()
        if val:
            gemini_list.extend([x.strip() for x in val.split(",") if x.strip()])

    for idx, gkey in enumerate(gemini_list, start=1):
        try:
            logger.info("Trying Gemini Key #%d", idx)
            return await _call_gemini(prompt, gkey, json_mode=json_mode)
        except Exception as exc:
            errors.append(f"Gemini#{idx}: {exc}")

    # 2. Groq Failover
    groq_key = (api_keys.get("groq_key") or "").strip()
    if groq_key:
        try:
            logger.info("Failing over to Groq API")
            return await _call_openai_compat(
                prompt, groq_key, "https://api.groq.com/openai/v1", GROQ_MODELS
            )
        except Exception as exc:
            errors.append(f"Groq: {exc}")

    # 3. OpenRouter Failover
    or_key = (api_keys.get("openrouter_key") or "").strip()
    if or_key:
        try:
            logger.info("Failing over to OpenRouter API")
            return await _call_openai_compat(
                prompt,
                or_key,
                "https://openrouter.ai/api/v1",
                OPENROUTER_MODELS,
                extra_headers={"HTTP-Referer": "https://v-stories.app", "X-Title": "V Stories"},
            )
        except Exception as exc:
            errors.append(f"OpenRouter: {exc}")

    raise RuntimeError("All LLM APIs failed. Details: " + " | ".join(errors))


async def improve_hindi_story(story_text: str, api_keys: Dict[str, str]) -> str:
    prompt = f"""Tum ek viral Indian YouTube Hindi Kahaniya writer ho (Dream Toon / Hindi Moral Stories style).
Neeche di gayi kahani ko zyada emotional, engaging, dramatic dialogues aur clear visual scenes ke saath polish karo.
- Language: Natural conversational Hindi (Devanagari script).
- Length: Original kahani ko expand karke gripping banao, lekin core plot wahi rakho.
- Sirf improved Hindi kahani likho, koi extra intro ya explanation mat do.

Original Kahani:
{story_text}
"""
    result = await call_llm_with_failover(prompt, api_keys, json_mode=False)
    return result.strip()


async def direct_story_to_plan(
    story_text: str,
    style_id: str,
    api_keys: Dict[str, str],
    target_scenes: int = 12,
) -> Dict[str, Any]:
    prompt = f"""You are a master Indian 2D Animated Story Director (Dream Toon / AutoDraft AI style).
Convert this Hindi story into a complete production JSON plan for a crisp 1080p animated video.

RULES:
1. Create a "characters" list (max 5 main characters). Each character MUST have a locked visual description in English (age, Indian outfit colors, hair/mustache/bindi/pagdi, skin tone) so they look 100% consistent across all scenes, plus a "voice_profile" chosen strictly from:
   ["narrator", "raja", "budha", "budhiya", "aurat", "yuva", "baccha", "villain"]
2. Create a "locations" list (max 6 unique locations) with "id", "time_of_day" ("day" or "night"), and detailed English "visual_prompt" (Indian village/palace/forest/dhaba scenery, NO people).
3. Create {target_scenes} to {target_scenes + 6} vivid "scenes" covering the ENTIRE story from start to moral ending without skipping any part.
4. Each scene has:
   - "scene_id": integer starting at 1
   - "location_id": matching one id from "locations"
   - "camera": one of ["zoom_in", "zoom_out", "pan_left", "pan_right", "static_dramatic"]
   - "mood": one of ["peaceful", "happy", "emotional", "suspense", "dramatic", "night_calm"]
   - "vfx": one of ["none", "fire_glow", "fog", "rain", "night_stars", "sunbeams"]
   - "characters_on_screen": list of objects [{{"id": "char_id", "position": "left"|"center"|"right", "pose": "standing"|"walking"|"sitting"|"pointing", "facing": "front"|"left"|"right"}}] (max 2 characters per scene)
   - "dialogues": list of 1 to 3 spoken lines in natural Hindi Devanagari:
     [{{"speaker_id": "narrator" or a character id, "text": "Hindi dialogue...", "emotion": "neutral"|"happy"|"sad"|"angry"|"surprised", "sfx_tag": "none"|"[LAUGH]"|"[CRY]"|"[COUGH]"|"[GASP]"}}]

Return ONLY valid JSON matching this exact schema:
{{
  "title": "Hindi Story Title",
  "moral": "Short Hindi moral line",
  "characters": [
    {{"id": "ramu", "name": "Ramu", "voice_profile": "yuva", "visual_prompt": "young Indian village farmer in green cotton kurta, white dhoti, red checkered gamchha on shoulder, thin mustache, brown sandals"}}
  ],
  "locations": [
    {{"id": "village_banyan", "time_of_day": "day", "visual_prompt": "Indian village square with huge banyan tree, stone chabutra, terracotta roof mud huts, dirt road"}}
  ],
  "scenes": [
    {{
      "scene_id": 1,
      "location_id": "village_banyan",
      "camera": "zoom_in",
      "mood": "peaceful",
      "vfx": "sunbeams",
      "characters_on_screen": [{{"id": "ramu", "position": "center", "pose": "standing", "facing": "front"}}],
      "dialogues": [{{"speaker_id": "narrator", "text": "Ek sundar se gaon mein Ramu naam ka kisan rehta tha.", "emotion": "neutral", "sfx_tag": "none"}}]
    }}
  ]
}}

HINDI STORY:
{story_text}
"""
    raw = await call_llm_with_failover(prompt, api_keys, json_mode=True)
    plan = _extract_json(raw)

    # Safety normalization so downstream never crashes
    if not plan.get("locations"):
        plan["locations"] = [
            {
                "id": "default_village",
                "time_of_day": "day",
                "visual_prompt": "Peaceful Indian village square with banyan tree and mud huts",
            }
        ]
    if not plan.get("characters"):
        plan["characters"] = [
            {
                "id": "hero",
                "name": "Hero",
                "voice_profile": "yuva",
                "visual_prompt": "young Indian villager in green kurta, white dhoti, red gamchha",
            }
        ]
    if not plan.get("scenes"):
        raise RuntimeError("Director AI returned 0 scenes.")
    return plan
