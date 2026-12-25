"""V Stories — Cloud Video Generation Backend (FastAPI + FFmpeg).

Deploy directly to Hugging Face Spaces (Free Docker SDK).
Zero hardcoded API keys — every user supplies keys securely from the V Stories app Settings.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from services.animator import render_scene_mp4, stitch_final_video
from services.art_engine import generate_background, generate_character_asset
from services.director import direct_story_to_plan, improve_hindi_story
from services.styles import STYLE_PRESETS, get_style
from services.voice_engine import build_scene_audio

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("vstories.main")

BASE_DIR = Path(__file__).parent
JOBS_DIR = BASE_DIR / "jobs"
CACHE_DIR = BASE_DIR / "cache"
JOBS_DIR.mkdir(parents=True, exist_ok=True)
CACHE_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="V Stories Cloud Engine", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job tracker
JOBS: Dict[str, Dict[str, Any]] = {}


class ApiKeysPayload(BaseModel):
    gemini_key_1: str = ""
    gemini_key_2: str = ""
    groq_key: str = ""
    openrouter_key: str = ""
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    nvidia_nim_key: str = ""
    freesound_key: str = ""
    pixabay_key: str = ""


class ImproveStoryRequest(BaseModel):
    story_text: str = Field(..., min_length=10)
    api_keys: ApiKeysPayload


class GenerateVideoRequest(BaseModel):
    story_text: str = Field(..., min_length=15)
    style_id: str = "v_stories_village_hd"
    custom_style_prompt: str = ""
    target_scenes: int = Field(default=10, ge=4, le=30)
    api_keys: ApiKeysPayload


def _update_job(job_id: str, **kwargs: Any) -> None:
    if job_id in JOBS:
        JOBS[job_id].update(kwargs)


async def _run_video_pipeline(job_id: str, req: GenerateVideoRequest) -> None:
    job_dir = JOBS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    keys = req.api_keys.model_dump()
    style = get_style(req.style_id, req.custom_style_prompt)

    try:
        # Step 1: Director AI (Script, Character Bible & Scene Breakdown)
        _update_job(job_id, step_index=0, progress=8, message="Director AI kahani ke scenes aur characters bana raha hai...")
        plan = await direct_story_to_plan(
            req.story_text, req.style_id, keys, target_scenes=req.target_scenes
        )
        _update_job(job_id, title=plan.get("title", "V Stories Video"), progress=18)

        # Step 2: Generate Unique Backgrounds & Character Cutouts (cached for speed)
        _update_job(job_id, step_index=1, progress=22, message="HD gaon/mahal backgrounds aur 2D characters ban rahe hain...")
        bg_map: Dict[str, Path] = {}
        locations = plan.get("locations", [])
        for idx, loc in enumerate(locations):
            loc_id = loc["id"]
            bg_out = job_dir / f"bg_{loc_id}.png"
            await generate_background(
                loc.get("visual_prompt", "Indian village"),
                loc.get("time_of_day", "day"),
                style,
                keys,
                bg_out,
                CACHE_DIR,
            )
            bg_map[loc_id] = bg_out
            _update_job(job_id, progress=22 + int(16 * (idx + 1) / max(1, len(locations))))

        char_assets: Dict[str, Any] = {}
        char_profiles: Dict[str, str] = {}
        characters = plan.get("characters", [])
        for idx, ch in enumerate(characters):
            cid = ch["id"]
            char_profiles[cid] = ch.get("voice_profile", "yuva")
            c_out = job_dir / f"char_{cid}.png"
            path, anchors = await generate_character_asset(
                ch.get("visual_prompt", "Indian villager"),
                style,
                keys,
                c_out,
                CACHE_DIR,
            )
            char_assets[cid] = (path, anchors)
            _update_job(job_id, progress=38 + int(17 * (idx + 1) / max(1, len(characters))))

        # Step 3: Hindi Multi-Voice TTS + Emotion SFX + Auto-Ducking BGM
        _update_job(job_id, step_index=2, progress=56, message="Hindi character voices aur BGM mix ho raha hai...")
        scenes = plan.get("scenes", [])
        scene_audios: List[Dict[str, Any]] = []
        for idx, sc in enumerate(scenes):
            sc_dir = job_dir / f"scene_{idx+1:02d}"
            audio_info = await build_scene_audio(sc, char_profiles, keys, sc_dir, CACHE_DIR)
            scene_audios.append(audio_info)
            _update_job(job_id, progress=56 + int(16 * (idx + 1) / max(1, len(scenes))))

        # Step 4: Modular Lip-Sync, Eye-Blink, Camera Motion & 2D VFX Compositing
        _update_job(job_id, step_index=3, progress=73, message="Lip-sync, eye-blink aur camera motion animate ho raha hai...")
        scene_clips: List[Path] = []
        default_bg = next(iter(bg_map.values()))
        for idx, (sc, a_info) in enumerate(zip(scenes, scene_audios)):
            sc_bg = bg_map.get(sc.get("location_id"), default_bg)
            clip_out = job_dir / f"clip_{idx+1:02d}.mp4"
            await asyncio.to_thread(render_scene_mp4, sc, sc_bg, char_assets, a_info, clip_out)
            scene_clips.append(clip_out)
            _update_job(job_id, progress=73 + int(20 * (idx + 1) / max(1, len(scenes))))

        # Step 5: Final 1080p MP4 Export
        _update_job(job_id, step_index=4, progress=95, message="Final 1080p MP4 export ho raha hai...")
        final_mp4 = job_dir / "v_stories_1080p.mp4"
        await asyncio.to_thread(stitch_final_video, scene_clips, final_mp4)

        _update_job(
            job_id,
            status="completed",
            step_index=5,
            progress=100,
            message="1080p Video Ready! Download MP4 dabao.",
            video_url=f"/api/download/{job_id}",
        )
        logger.info("Job %s completed successfully.", job_id)
    except Exception as exc:
        logger.exception("Job %s failed", job_id)
        _update_job(job_id, status="failed", error=str(exc), message=f"Error: {exc}")


@app.get("/", response_class=HTMLResponse)
async def root_status():
    return """<!doctype html>
<html><head><meta charset="utf-8"><title>V Stories Cloud Engine</title>
<style>body{font-family:system-ui,sans-serif;background:#0f172a;color:#f8fafc;display:grid;place-items:center;min-height:100vh;margin:0}
.card{background:#1e293b;padding:32px;border-radius:18px;max-width:480px;text-align:center;box-shadow:0 12px 32px rgba(0,0,0,.35)}
.badge{display:inline-block;background:#10b981;color:#052e16;font-weight:700;padding:4px 12px;border-radius:999px;font-size:13px;margin-bottom:12px}
</style></head><body><div class="card"><div class="badge">CLOUD ENGINE ONLINE</div>
<h1>V Stories Backend</h1><p>Copy this page URL and paste it inside your <b>V Stories App → Settings → Backend URL</b>.</p>
</div></body></html>"""


@app.get("/health")
async def health():
    return {"status": "ok", "service": "v-stories-backend", "styles": list(STYLE_PRESETS.keys())}


@app.post("/api/improve-story")
async def api_improve_story(req: ImproveStoryRequest):
    try:
        improved = await improve_hindi_story(req.story_text, req.api_keys.model_dump())
        return {"improved_story": improved}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/generate")
async def api_generate(req: GenerateVideoRequest, bg_tasks: BackgroundTasks):
    job_id = uuid.uuid4().hex[:12]
    JOBS[job_id] = {
        "job_id": job_id,
        "status": "processing",
        "step_index": 0,
        "progress": 2,
        "title": "V Stories Video",
        "message": "Cloud rendering start ho rahi hai...",
        "video_url": None,
        "error": None,
    }
    bg_tasks.add_task(_run_video_pipeline, job_id, req)
    return {"job_id": job_id, "status": "processing"}


@app.get("/api/status/{job_id}")
async def api_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found (server may have restarted).")
    return job


@app.get("/api/download/{job_id}")
async def api_download(job_id: str):
    video_path = JOBS_DIR / job_id / "v_stories_1080p.mp4"
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Video file not ready or expired.")
    return FileResponse(
        path=video_path,
        media_type="video/mp4",
        filename=f"VStories_{job_id}.mp4",
    )
