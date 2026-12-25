from __future__ import annotations

import base64
import hashlib
import io
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import cv2
import httpx
import numpy as np
from PIL import Image

logger = logging.getLogger("vstories.art")


async def _gen_cloudflare(
    prompt: str,
    account_id: str,
    api_token: str,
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


async def generate_image_bytes(
    prompt: str,
    api_keys: Dict[str, str],
    cache_dir: Optional[Path] = None,
) -> bytes:
    cache_path: Optional[Path] = None
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:20]
        cache_path = cache_dir / f"{digest}.png"
        if cache_path.exists():
            return cache_path.read_bytes()

    cf_acc = (api_keys.get("cloudflare_account_id") or "").strip()
    cf_tok = (api_keys.get("cloudflare_api_token") or "").strip()
    if not cf_acc or not cf_tok:
        raise RuntimeError("Cloudflare Account ID aur API Token Settings mein dalo.")

    logger.info("Generating image via Cloudflare Workers AI (flux-1-schnell)")
    raw = await _gen_cloudflare(prompt, cf_acc, cf_tok, steps=6)
    if cache_path:
        cache_path.write_bytes(raw)
    return raw


def _remove_background_lightweight(img_rgba: Image.Image) -> Image.Image:
    """Fast low-RAM HSV green-screen chroma-key + corner flood-fill cutout."""
    arr = np.array(img_rgba)
    bgr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, w = hsv.shape[:2]

    green_mask = cv2.inRange(hsv, np.array([34, 55, 50]), np.array([92, 255, 255]))
    corner_ratio = (
        np.mean(green_mask[:25, :25] > 0)
        + np.mean(green_mask[:25, w - 25 :] > 0)
        + np.mean(green_mask[h - 25 :, :25] > 0)
        + np.mean(green_mask[h - 25 :, w - 25 :] > 0)
    ) / 4.0

    if corner_ratio >= 0.40:
        kernel = np.ones((3, 3), np.uint8)
        bg_mask = cv2.dilate(green_mask, kernel, iterations=1)
        alpha = cv2.GaussianBlur(255 - bg_mask, (3, 3), 0)
        arr[:, :, 3] = np.minimum(arr[:, :, 3], alpha)
        r = arr[:, :, 0].astype(np.int16)
        g = arr[:, :, 1].astype(np.int16)
        b = arr[:, :, 2].astype(np.int16)
        max_rb = np.maximum(r, b)
        arr[:, :, 1] = np.where(g > max_rb + 16, max_rb + 6, g).astype(np.uint8)
        return Image.fromarray(arr, mode="RGBA")

    flood_mask = np.zeros((h + 2, w + 2), np.uint8)
    work = bgr.copy()
    for sx, sy in [(2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3)]:
        cv2.floodFill(
            work,
            flood_mask,
            (sx, sy),
            (0, 255, 0),
            loDiff=(22, 22, 22),
            upDiff=(22, 22, 22),
            flags=4 | (255 << 8),
        )
    bg_region = flood_mask[1:-1, 1:-1]
    if np.mean(bg_region > 0) > 0.15:
        alpha = cv2.GaussianBlur(255 - bg_region, (3, 3), 0)
        arr[:, :, 3] = np.minimum(arr[:, :, 3], alpha)
    return Image.fromarray(arr, mode="RGBA")


def cutout_character_png(raw_bytes: bytes) -> Tuple[Image.Image, Dict[str, Any]]:
    img = Image.open(io.BytesIO(raw_bytes)).convert("RGBA")
    img = _remove_background_lightweight(img)

    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)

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


def _fit_16_9_hd(img: Image.Image) -> Image.Image:
    """Cleanly center-crops square image to 16:9 widescreen without stretching, then scales to 1080p."""
    w, h = img.size
    target_h = int(w * 9 / 16)
    if target_h < h:
        top = (h - target_h) // 2
        img = img.crop((0, top, w, top + target_h))
    return img.resize((1920, 1080), Image.Resampling.LANCZOS)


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
    raw = await generate_image_bytes(full_prompt, api_keys, cache_dir=cache_dir)
    img = _fit_16_9_hd(Image.open(io.BytesIO(raw)).convert("RGB"))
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
    raw = await generate_image_bytes(full_prompt, api_keys, cache_dir=cache_dir)
    cutout, anchors = cutout_character_png(raw)
    cutout.save(output_path, format="PNG")
    return output_path, anchors
