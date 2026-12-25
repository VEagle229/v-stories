"""Multi-Provider Art & Character Cutout Engine.

Failover chain:
1. Cloudflare Workers AI (@cf/black-forest-labs/flux-1-schnell) — 10,000 neurons/day free
2. NVIDIA NIM (black-forest-labs/flux.1-schnell) — free developer API
3. Built-in Pollinations fallback (no key needed)

Includes dual-stage background removal (HSV green-screen chroma-key + rembg AI cutout)
and automatic head/face anchor detection for modular lip-sync & eye-blink compositing.
"""

from __future__ import annotations

import base64
import hashlib
import io
import logging
import urllib.parse
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import cv2
import httpx
import numpy as np
from PIL import Image

logger = logging.getLogger("vstories.art")

_REMBG_REMOVE = None


def _get_rembg():
    global _REMBG_REMOVE
    if _REMBG_REMOVE is None:
        try:
            from rembg import remove

            _REMBG_REMOVE = remove
        except Exception as exc:
            logger.warning("rembg unavailable, using chroma-key fallback: %s", exc)
            _REMBG_REMOVE = False
    return _REMBG_REMOVE if _REMBG_REMOVE is not False else None


async def _gen_cloudflare(
    prompt: str,
    account_id: str,
    api_token: str,
    width: int = 1024,
    height: int = 576,
    steps: int = 6,
) -> bytes:
    url = (
        f"https://api.cloudflare.com/client/v4/accounts/{account_id.strip()}"
        f"/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )
    headers = {
        "Authorization": f"Bearer {api_token.strip()}",
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": prompt,
        "steps": steps,
        "width": width,
        "height": height,
    }
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code != 200:
            raise RuntimeError(f"Cloudflare HTTP {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        b64_img = data.get("result", {}).get("image")
        if not b64_img:
            raise RuntimeError("Cloudflare returned no image data")
        return base64.b64decode(b64_img)


async def _gen_nvidia_nim(
    prompt: str,
    api_key: str,
    width: int = 1024,
    height: int = 576,
) -> bytes:
    url = "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.1-schnell"
    headers = {
        "Authorization": f"Bearer {api_key.strip()}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    payload = {
        "prompt": prompt,
        "width": width,
        "height": height,
        "seed": 0,
        "steps": 4,
    }
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(url, headers=headers, json=payload)
        if resp.status_code != 200:
            raise RuntimeError(f"NVIDIA NIM HTTP {resp.status_code}: {resp.text[:200]}")
        data = resp.json()
        artifacts = data.get("artifacts") or []
        if artifacts and artifacts[0].get("base64"):
            return base64.b64decode(artifacts[0]["base64"])
        if data.get("image"):
            return base64.b64decode(data["image"])
        raise RuntimeError("NVIDIA NIM returned empty image")


async def _gen_pollinations_fallback(prompt: str, width: int = 1024, height: int = 576) -> bytes:
    encoded = urllib.parse.quote(prompt[:450])
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&nologo=true"
    async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
        resp = await client.get(url)
        if resp.status_code != 200 or len(resp.content) < 5000:
            raise RuntimeError(f"Pollinations fallback HTTP {resp.status_code}")
        return resp.content


async def generate_image_bytes(
    prompt: str,
    api_keys: Dict[str, str],
    width: int = 1024,
    height: int = 576,
    cache_dir: Optional[Path] = None,
) -> bytes:
    cache_path: Optional[Path] = None
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(f"{prompt}|{width}x{height}".encode("utf-8")).hexdigest()[:20]
        cache_path = cache_dir / f"{digest}.png"
        if cache_path.exists():
            return cache_path.read_bytes()

    errors = []
    cf_acc = (api_keys.get("cloudflare_account_id") or "").strip()
    cf_tok = (api_keys.get("cloudflare_api_token") or "").strip()
    if cf_acc and cf_tok:
        try:
            logger.info("Generating image via Cloudflare Workers AI (flux-1-schnell)")
            raw = await _gen_cloudflare(prompt, cf_acc, cf_tok, width=width, height=height)
            if cache_path:
                cache_path.write_bytes(raw)
            return raw
        except Exception as exc:
            errors.append(f"Cloudflare: {exc}")
            logger.warning("Cloudflare failed: %s", exc)

    nv_key = (api_keys.get("nvidia_nim_key") or "").strip()
    if nv_key:
        try:
            logger.info("Failing over to NVIDIA NIM (FLUX.1-schnell)")
            raw = await _gen_nvidia_nim(prompt, nv_key, width=width, height=height)
            if cache_path:
                cache_path.write_bytes(raw)
            return raw
        except Exception as exc:
            errors.append(f"NVIDIA: {exc}")
            logger.warning("NVIDIA NIM failed: %s", exc)

    try:
        logger.info("Using built-in Pollinations image fallback")
        raw = await _gen_pollinations_fallback(prompt, width=width, height=height)
        if cache_path:
            cache_path.write_bytes(raw)
        return raw
    except Exception as exc:
        errors.append(f"Pollinations: {exc}")

    raise RuntimeError("All image providers failed: " + " | ".join(errors))


def _chroma_key_green(img_rgba: Image.Image) -> Image.Image:
    """Removes solid bright green (#00FF00) background with clean edge despill."""
    arr = np.array(img_rgba)
    bgr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)

    # Green screen range
    lower = np.array([35, 65, 55])
    upper = np.array([90, 255, 255])
    green_mask = cv2.inRange(hsv, lower, upper)

    # Only trust chroma key if corners are predominantly green
    h, w = green_mask.shape
    corner_ratio = (
        np.mean(green_mask[:30, :30] > 0)
        + np.mean(green_mask[:30, w - 30 :] > 0)
        + np.mean(green_mask[h - 30 :, :30] > 0)
        + np.mean(green_mask[h - 30 :, w - 30 :] > 0)
    ) / 4.0

    if corner_ratio < 0.45:
        return img_rgba

    # Clean mask edges & suppress green spill
    kernel = np.ones((3, 3), np.uint8)
    green_mask = cv2.dilate(green_mask, kernel, iterations=1)
    alpha = cv2.GaussianBlur(255 - green_mask, (3, 3), 0)
    arr[:, :, 3] = np.minimum(arr[:, :, 3], alpha)

    # Despill green fringe on edge pixels
    r = arr[:, :, 0].astype(np.int16)
    g = arr[:, :, 1].astype(np.int16)
    b = arr[:, :, 2].astype(np.int16)
    max_rb = np.maximum(r, b)
    spill = g > max_rb + 18
    arr[:, :, 1] = np.where(spill, max_rb + 8, g).astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def cutout_character_png(raw_bytes: bytes) -> Tuple[Image.Image, Dict[str, Any]]:
    """Cuts out character cleanly to transparent RGBA and estimates modular face anchors."""
    img = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")

    # Stage 1: Try AI rembg for crisp cartoon silhouettes
    rembg_fn = _get_rembg()
    if rembg_fn is not None:
        try:
            out_bytes = rembg_fn(raw_bytes)
            img = Image.open(io.BytesIO(out_bytes)).convert("RGBA")
        except Exception as exc:
            logger.warning("rembg cutout error, using chroma-key: %s", exc)
            img = _chroma_key_green(img)
    else:
        img = _chroma_key_green(img)

    # Stage 2: Also run gentle green despill if any chroma residue remains
    img = _chroma_key_green(img)

    # Trim transparent margins
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)

    # Estimate head / eyes / mouth anchor coordinates relative to character sprite
    w, h = img.size
    face_anchors = {
        "width": w,
        "height": h,
        "eye_y": int(h * 0.145),
        "left_eye_x": int(w * 0.44),
        "right_eye_x": int(w * 0.56),
        "eye_radius": max(4, int(w * 0.022)),
        "mouth_x": int(w * 0.50),
        "mouth_y": int(h * 0.195),
        "mouth_w": max(10, int(w * 0.065)),
        "mouth_h": max(6, int(w * 0.032)),
    }

    # Refine face anchor with OpenCV Haar cascade if detected
    try:
        rgb = np.array(img.convert("RGB"))
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        face_cascade = cv2.CascadeClassifier(cascade_path)
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=3, minSize=(40, 40))
        if len(faces) > 0:
            fx, fy, fw, fh = sorted(faces, key=lambda f: f[1])[0]
            face_anchors.update(
                {
                    "eye_y": int(fy + fh * 0.42),
                    "left_eye_x": int(fx + fw * 0.34),
                    "right_eye_x": int(fx + fw * 0.66),
                    "eye_radius": max(4, int(fw * 0.075)),
                    "mouth_x": int(fx + fw * 0.50),
                    "mouth_y": int(fy + fh * 0.76),
                    "mouth_w": max(10, int(fw * 0.28)),
                    "mouth_h": max(6, int(fh * 0.14)),
                }
            )
    except Exception:
        pass

    return img, face_anchors


async def generate_background(
    location_prompt: str,
    time_of_day: str,
    style: Dict[str, str],
    api_keys: Dict[str, str],
    output_path: Path,
    cache_dir: Path,
) -> Path:
    dna = style["bg_night_dna"] if time_of_day == "night" else style["bg_day_dna"]
    full_prompt = f"{location_prompt}. {dna}"
    raw = await generate_image_bytes(
        full_prompt, api_keys, width=1024, height=576, cache_dir=cache_dir
    )
    img = Image.open(io.BytesIO(raw)).convert("RGB").resize((1920, 1080), Image.Resampling.LANCZOS)
    img.save(output_path, format="PNG")
    return output_path


async def generate_character_asset(
    char_prompt: str,
    style: Dict[str, str],
    api_keys: Dict[str, str],
    output_path: Path,
    cache_dir: Path,
) -> Tuple[Path, Dict[str, Any]]:
    full_prompt = f"{char_prompt}. {style['character_dna']}"
    raw = await generate_image_bytes(
        full_prompt, api_keys, width=768, height=1024, cache_dir=cache_dir
    )
    cutout, anchors = cutout_character_png(raw)
    cutout.save(output_path, format="PNG")
    return output_path, anchors
