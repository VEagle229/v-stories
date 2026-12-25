"""1080p 2D Story Animator & Compositor (Dream Toon / AutoDraft Style).

Features (100% Free Built-In OpenCV + Pillow + FFmpeg — Zero extra APIs):
- Smooth 24fps Ken Burns Camera Motion (zoom_in, zoom_out, pan_left, pan_right, static_dramatic)
- Layered Character Placement (left / center / right, facing flip, subtle breathing & walk bob)
- Audio-Synced Modular Lip-Sync Viseme Overlay (mouth open/half/closed driven by live speech RMS)
- Natural Periodic Eye-Blink Layer Animation
- Built-in 2D VFX Overlays (fire_glow, fog, rain, night_stars, sunbeams)
- Crisp 1080p H.264 MP4 Export with AAC Stereo Audio
"""

from __future__ import annotations

import logging
import math
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw

logger = logging.getLogger("vstories.animator")

FPS = 24
OUT_W = 1920
OUT_H = 1080


def _alpha_composite_fast(bg_bgr: np.ndarray, fg_rgba: np.ndarray, x: int, y: int) -> None:
    """In-place fast alpha blend of RGBA sprite onto BGR canvas."""
    bh, bw = bg_bgr.shape[:2]
    fh, fw = fg_rgba.shape[:2]

    x1, y1 = max(0, x), max(0, y)
    x2, y2 = min(bw, x + fw), min(bh, y + fh)
    if x1 >= x2 or y1 >= y2:
        return

    fx1, fy1 = x1 - x, y1 - y
    fx2, fy2 = fx1 + (x2 - x1), fy1 + (y2 - y1)

    fg_crop = fg_rgba[fy1:fy2, fx1:fx2]
    alpha = (fg_crop[:, :, 3:4].astype(np.float32)) / 255.0
    fg_bgr = fg_crop[:, :, [2, 1, 0]].astype(np.float32)

    roi = bg_bgr[y1:y2, x1:x2].astype(np.float32)
    blended = fg_bgr * alpha + roi * (1.0 - alpha)
    bg_bgr[y1:y2, x1:x2] = blended.astype(np.uint8)


def _apply_camera_transform(bg_bgr: np.ndarray, camera: str, progress: float) -> np.ndarray:
    """Smooth Ken Burns zoom/pan camera framing."""
    h, w = bg_bgr.shape[:2]
    t = max(0.0, min(1.0, progress))

    if camera == "zoom_in":
        scale = 1.0 + 0.12 * t
        cx, cy = w * 0.5, h * 0.5
    elif camera == "zoom_out":
        scale = 1.12 - 0.12 * t
        cx, cy = w * 0.5, h * 0.5
    elif camera == "pan_left":
        scale = 1.12
        cx = w * (0.55 - 0.10 * t)
        cy = h * 0.5
    elif camera == "pan_right":
        scale = 1.12
        cx = w * (0.45 + 0.10 * t)
        cy = h * 0.5
    else:
        scale = 1.03 + 0.02 * math.sin(t * math.pi)
        cx, cy = w * 0.5, h * 0.5

    crop_w = int(w / scale)
    crop_h = int(h / scale)
    x1 = max(0, min(w - crop_w, int(cx - crop_w / 2)))
    y1 = max(0, min(h - crop_h, int(cy - crop_h / 2)))
    cropped = bg_bgr[y1 : y1 + crop_h, x1 : x1 + crop_w]
    return cv2.resize(cropped, (OUT_W, OUT_H), interpolation=cv2.INTER_LINEAR)


def _apply_vfx(frame: np.ndarray, vfx: str, frame_idx: int) -> None:
    if vfx == "fire_glow":
        pulse = 0.08 + 0.04 * math.sin(frame_idx * 0.35)
        overlay = np.zeros_like(frame)
        overlay[:, :, 2] = 255  # warm red-orange
        overlay[:, :, 1] = 140
        cv2.addWeighted(overlay, pulse, frame, 1.0, 0, frame)
    elif vfx == "fog":
        alpha = 0.16 + 0.04 * math.sin(frame_idx * 0.08)
        overlay = np.full_like(frame, 235)
        cv2.addWeighted(overlay, alpha, frame, 1.0 - alpha, 0, frame)
    elif vfx == "rain":
        rng = np.random.default_rng(frame_idx + 42)
        for _ in range(95):
            rx = int(rng.integers(0, OUT_W))
            ry = int(rng.integers(0, OUT_H))
            cv2.line(frame, (rx, ry), (rx - 8, ry + 32), (220, 230, 240), 1, cv2.LINE_AA)
    elif vfx == "sunbeams":
        overlay = np.zeros_like(frame)
        pts = np.array([[0, 0], [650, 0], [1100, OUT_H], [350, OUT_H]], np.int32)
        cv2.fillPoly(overlay, [pts], (180, 235, 255))
        cv2.addWeighted(overlay, 0.06, frame, 1.0, 0, frame)
    elif vfx == "night_stars":
        # Subtle twinkling starlight in upper sky
        rng = np.random.default_rng(101)
        for s_idx in range(30):
            sx = int(rng.integers(40, OUT_W - 40))
            sy = int(rng.integers(20, int(OUT_H * 0.32)))
            brightness = int(170 + 80 * math.sin(frame_idx * 0.25 + s_idx))
            cv2.circle(frame, (sx, sy), 2, (brightness, brightness, brightness), -1)


def _draw_modular_face_overlays(
    sprite_rgba: np.ndarray,
    anchors: Dict[str, Any],
    mouth_open_level: float,
    is_blinking: bool,
    scale_x: float,
    scale_y: float,
) -> np.ndarray:
    """Applies modular lip-sync mouth viseme and eye-blink layer onto the character face."""
    if not is_blinking and mouth_open_level < 0.18:
        return sprite_rgba

    out = sprite_rgba.copy()
    pil_img = Image.fromarray(out, mode="RGBA")
    draw = ImageDraw.Draw(pil_img)

    # 1. Modular Eye-Blink Layer (warm Indian skin-tone eyelid cover + lash line)
    if is_blinking:
        ey = int(anchors["eye_y"] * scale_y)
        er = max(4, int(anchors["eye_radius"] * scale_x))
        for ex_key in ("left_eye_x", "right_eye_x"):
            ex = int(anchors[ex_key] * scale_x)
            # Sample skin tone slightly above the eye for seamless blend
            sample_y = max(0, min(out.shape[0] - 1, ey - er - 4))
            sample_x = max(0, min(out.shape[1] - 1, ex))
            skin_rgba = tuple(int(c) for c in out[sample_y, sample_x])
            if skin_rgba[3] > 180:
                skin_fill = (skin_rgba[0], skin_rgba[1], skin_rgba[2], 235)
                draw.ellipse([ex - er - 2, ey - er, ex + er + 2, ey + er], fill=skin_fill)
                draw.arc([ex - er, ey - 2, ex + er, ey + er], start=10, end=170, fill=(35, 22, 18, 255), width=2)

    # 2. Modular Lip-Sync Viseme Layer (Audio-Driven Mouth Open States)
    if mouth_open_level >= 0.18:
        mx = int(anchors["mouth_x"] * scale_x)
        my = int(anchors["mouth_y"] * scale_y)
        mw = max(8, int(anchors["mouth_w"] * scale_x))
        mh = max(4, int(anchors["mouth_h"] * scale_y * min(1.3, 0.55 + mouth_open_level)))

        # Dark mouth cavity + subtle tongue tint (Dream Toon / AutoDraft 2D viseme look)
        draw.ellipse(
            [mx - mw // 2, my - mh // 2, mx + mw // 2, my + mh // 2],
            fill=(62, 18, 22, 245),
            outline=(30, 15, 15, 255),
            width=2,
        )
        if mouth_open_level > 0.45:
            # Upper teeth highlight
            draw.rectangle(
                [mx - mw // 3, my - mh // 2 + 2, mx + mw // 3, my - mh // 6],
                fill=(248, 244, 238, 235),
            )
            # Lower tongue hint
            draw.ellipse(
                [mx - mw // 4, my, mx + mw // 4, my + mh // 2 - 1],
                fill=(185, 72, 78, 230),
            )

    return np.array(pil_img)


def _get_speaker_rms(timeline: List[Dict[str, Any]], char_id: str, t_sec: float) -> float:
    for item in timeline:
        if item["speaker_id"] == char_id and item["start"] <= t_sec <= item["end"]:
            rel_frame = int((t_sec - item["start"]) * FPS)
            rms_list = item.get("rms") or []
            if 0 <= rel_frame < len(rms_list):
                return rms_list[rel_frame]
            return 0.4
    return 0.0


def render_scene_mp4(
    scene: Dict[str, Any],
    bg_path: Path,
    char_assets: Dict[str, Tuple[Path, Dict[str, Any]]],
    audio_info: Dict[str, Any],
    out_mp4: Path,
) -> Path:
    """Renders one complete animated 1080p scene clip with audio."""
    duration = float(audio_info["duration"])
    total_frames = max(FPS, int(math.ceil(duration * FPS)))
    timeline = audio_info["timeline"]

    bg_bgr = cv2.imread(str(bg_path), cv2.IMREAD_COLOR)
    if bg_bgr is None:
        bg_bgr = np.full((OUT_H, OUT_W, 3), (200, 220, 240), dtype=np.uint8)
    else:
        bg_bgr = cv2.resize(bg_bgr, (OUT_W, OUT_H), interpolation=cv2.INTER_AREA)

    # Preload & scale characters on screen
    placed_chars: List[Dict[str, Any]] = []
    target_h = int(OUT_H * 0.72)
    pos_map = {"left": int(OUT_W * 0.26), "center": int(OUT_W * 0.50), "right": int(OUT_W * 0.74)}

    for c_entry in scene.get("characters_on_screen") or []:
        cid = c_entry.get("id")
        if cid not in char_assets:
            continue
        cpath, anchors = char_assets[cid]
        pil_c = Image.open(cpath).convert("RGBA")
        orig_w, orig_h = pil_c.size
        scale = target_h / max(1, orig_h)
        new_w, new_h = max(40, int(orig_w * scale)), target_h
        pil_c = pil_c.resize((new_w, new_h), Image.Resampling.LANCZOS)

        facing = c_entry.get("facing", "front")
        flipped = facing == "left"
        if flipped:
            pil_c = pil_c.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

        arr = np.array(pil_c)
        adj_anchors = anchors.copy()
        if flipped:
            adj_anchors["left_eye_x"] = orig_w - anchors["right_eye_x"]
            adj_anchors["right_eye_x"] = orig_w - anchors["left_eye_x"]
            adj_anchors["mouth_x"] = orig_w - anchors["mouth_x"]

        placed_chars.append(
            {
                "id": cid,
                "sprite": arr,
                "anchors": adj_anchors,
                "scale_x": new_w / max(1, orig_w),
                "scale_y": new_h / max(1, orig_h),
                "base_x": pos_map.get(c_entry.get("position", "center"), OUT_W // 2) - new_w // 2,
                "base_y": OUT_H - new_h + 25,
                "pose": c_entry.get("pose", "standing"),
            }
        )

    # Pipe raw BGR frames directly to FFmpeg H.264 encoder for speed & low RAM
    camera = scene.get("camera", "zoom_in")
    vfx = scene.get("vfx", "none")

    ffmpeg_cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{OUT_W}x{OUT_H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(audio_info["audio_path"]),
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "22",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        str(out_mp4),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    try:
        for f_idx in range(total_frames):
            t_sec = f_idx / FPS
            progress = f_idx / max(1, total_frames - 1)
            frame = _apply_camera_transform(bg_bgr, camera, progress)

            for c_idx, ch in enumerate(placed_chars):
                # Subtle natural life animation: gentle breathing or walking bob
                if ch["pose"] == "walking":
                    bob_y = int(10 * abs(math.sin(t_sec * 5.0)))
                    walk_shift = int((progress - 0.5) * 140)
                else:
                    bob_y = int(4 * math.sin(t_sec * 2.2 + c_idx))
                    walk_shift = 0

                # Natural blink every ~3.4 seconds for 3 frames
                blink_cycle = (f_idx + c_idx * 29) % 82
                is_blinking = blink_cycle in (0, 1, 2)

                # Live RMS audio-synced lip-sync
                mouth_lvl = _get_speaker_rms(timeline, ch["id"], t_sec)
                sprite = _draw_modular_face_overlays(
                    ch["sprite"],
                    ch["anchors"],
                    mouth_lvl,
                    is_blinking,
                    ch["scale_x"],
                    ch["scale_y"],
                )
                _alpha_composite_fast(frame, sprite, ch["base_x"] + walk_shift, ch["base_y"] - bob_y)

            _apply_vfx(frame, vfx, f_idx)

            # Soft fade-in/fade-out (0.25s) on scene boundaries
            fade_frames = 6
            if f_idx < fade_frames:
                frame = (frame.astype(np.float32) * ((f_idx + 1) / fade_frames)).astype(np.uint8)
            elif f_idx >= total_frames - fade_frames:
                rem = total_frames - f_idx
                frame = (frame.astype(np.float32) * (rem / fade_frames)).astype(np.uint8)

            proc.stdin.write(frame.tobytes())
    finally:
        proc.stdin.close()

    stderr_out = proc.stderr.read().decode("utf-8", errors="ignore") if proc.stderr else ""
    proc.wait()
    if proc.returncode != 0:
        raise RuntimeError(f"Scene FFmpeg render failed: {stderr_out[:300]}")
    return out_mp4


def stitch_final_video(scene_clips: List[Path], final_mp4: Path) -> Path:
    list_file = final_mp4.parent / "scenes_concat.txt"
    list_file.write_text("\n".join([f"file '{c.resolve()}'" for c in scene_clips]), encoding="utf-8")
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(list_file),
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        str(final_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"Final stitch failed: {proc.stderr[:300]}")
    return final_mp4
