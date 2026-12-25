"""Hindi Multi-Character Voice, Emotion SFX & Auto-Ducking BGM Engine.

- 100% Free Unlimited Hindi TTS via Edge-TTS (no API key needed)
- 8 Character Voice Profiles using FFmpeg pitch/tempo/EQ DSP
- Freesound API integration for real human SFX ([LAUGH], [CRY], [COUGH], [GASP]) and BGM
- Clean built-in procedural fallback BGM if Freesound key is omitted
- Automatic audio ducking (-18 dB BGM under dialogue)
"""

from __future__ import annotations

import asyncio
import logging
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import edge_tts
import httpx
import numpy as np

logger = logging.getLogger("vstories.voice")

# 8 Distinct Hindi Character Profiles (Edge-TTS base + FFmpeg DSP)
VOICE_PROFILES: Dict[str, Dict[str, Any]] = {
    "narrator": {"voice": "hi-IN-MadhurNeural", "rate": "-4%", "pitch": "+0Hz", "dsp": ""},
    "raja": {"voice": "hi-IN-MadhurNeural", "rate": "-8%", "pitch": "-8Hz", "dsp": "bass=g=4"},
    "budha": {"voice": "hi-IN-MadhurNeural", "rate": "-14%", "pitch": "-12Hz", "dsp": "lowpass=f=3200"},
    "budhiya": {"voice": "hi-IN-SwaraNeural", "rate": "-12%", "pitch": "-10Hz", "dsp": "lowpass=f=3400"},
    "aurat": {"voice": "hi-IN-SwaraNeural", "rate": "+0%", "pitch": "+2Hz", "dsp": ""},
    "yuva": {"voice": "hi-IN-MadhurNeural", "rate": "+4%", "pitch": "+6Hz", "dsp": ""},
    "baccha": {"voice": "hi-IN-SwaraNeural", "rate": "+10%", "pitch": "+18Hz", "dsp": "treble=g=3"},
    "villain": {"voice": "hi-IN-MadhurNeural", "rate": "-6%", "pitch": "-16Hz", "dsp": "bass=g=6"},
}

SFX_QUERIES = {
    "[LAUGH]": "human laugh cartoon comedy",
    "[CRY]": "crying sobbing sad",
    "[COUGH]": "old man cough",
    "[GASP]": "surprised gasp dramatic",
}

MOOD_BGM_QUERIES = {
    "peaceful": "indian flute peaceful village ambient",
    "happy": "happy cheerful acoustic folk loop",
    "emotional": "sad emotional flute piano slow",
    "suspense": "dark suspense mystery drone ambient",
    "dramatic": "dramatic cinematic tension orchestral",
    "night_calm": "night crickets calm village ambience",
}


def _run_ffmpeg(args: List[str]) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + args
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg error: {proc.stderr[:300]}")


def get_audio_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return max(0.5, float(proc.stdout.strip()))
    except Exception:
        return 2.5


def extract_rms_envelope(wav_path: Path, fps: int = 24) -> List[float]:
    """Extracts normalized per-frame speech loudness (0.0 to 1.0) for lip-sync visemes."""
    raw_pcm = wav_path.with_suffix(".pcm")
    _run_ffmpeg(["-i", str(wav_path), "-ac", "1", "-ar", "16000", "-f", "s16le", str(raw_pcm)])
    samples = np.fromfile(raw_pcm, dtype=np.int16).astype(np.float32) / 32768.0
    raw_pcm.unlink(missing_ok=True)

    if len(samples) == 0:
        return [0.0]

    step = max(1, int(16000 / fps))
    levels: List[float] = []
    for idx in range(0, len(samples), step):
        chunk = samples[idx : idx + step]
        rms = float(np.sqrt(np.mean(chunk**2))) if len(chunk) else 0.0
        levels.append(rms)

    peak = max(levels) if levels else 1.0
    if peak < 1e-4:
        return [0.0 for _ in levels]
    return [min(1.0, lvl / peak) for lvl in levels]


async def synthesize_dialogue_wav(
    text: str,
    profile_name: str,
    out_wav: Path,
) -> Tuple[Path, float]:
    prof = VOICE_PROFILES.get(profile_name, VOICE_PROFILES["narrator"])
    tmp_mp3 = out_wav.with_suffix(".mp3")

    communicate = edge_tts.Communicate(
        text=text.strip() or "...",
        voice=prof["voice"],
        rate=prof["rate"],
        pitch=prof["pitch"],
    )
    await communicate.save(str(tmp_mp3))

    filters = ["acompressor=threshold=-18dB:ratio=3:attack=10:release=120", "loudnorm=I=-16:TP=-1.5"]
    if prof["dsp"]:
        filters.insert(0, prof["dsp"])

    _run_ffmpeg(
        [
            "-i",
            str(tmp_mp3),
            "-af",
            ",".join(filters),
            "-ar",
            "44100",
            "-ac",
            "2",
            str(out_wav),
        ]
    )
    tmp_mp3.unlink(missing_ok=True)
    return out_wav, get_audio_duration(out_wav)


async def fetch_freesound_clip(
    query: str,
    freesound_key: str,
    dest_path: Path,
    max_duration: int = 120,
) -> Optional[Path]:
    if not freesound_key.strip():
        return None
    if dest_path.exists():
        return dest_path
    try:
        params = {
            "query": query,
            "filter": f"duration:[1 TO {max_duration}]",
            "fields": "id,name,previews",
            "page_size": 3,
            "token": freesound_key.strip(),
        }
        async with httpx.AsyncClient(timeout=25.0) as client:
            r = await client.get("https://freesound.org/apiv2/search/text/", params=params)
            if r.status_code != 200:
                return None
            results = r.json().get("results") or []
            for item in results:
                preview_url = (item.get("previews") or {}).get("preview-hq-mp3")
                if preview_url:
                    audio_resp = await client.get(preview_url)
                    if audio_resp.status_code == 200 and len(audio_resp.content) > 4000:
                        dest_path.write_bytes(audio_resp.content)
                        return dest_path
    except Exception as exc:
        logger.warning("Freesound fetch skipped (%s): %s", query, exc)
    return None


def generate_soft_ambient_bgm(duration_sec: float, mood: str, out_wav: Path) -> Path:
    """Zero-API fallback gentle drone/tanpura ambient bed so video always has warm sound."""
    freq_map = {
        "peaceful": (220.0, 330.0),
        "happy": (261.6, 392.0),
        "emotional": (196.0, 293.7),
        "suspense": (110.0, 155.6),
        "dramatic": (146.8, 220.0),
        "night_calm": (174.6, 261.6),
    }
    f1, f2 = freq_map.get(mood, (220.0, 330.0))
    _run_ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={f1}:duration={duration_sec:.2f}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={f2}:duration={duration_sec:.2f}",
            "-filter_complex",
            "[0:a][1:a]amix=inputs=2:duration=shortest,lowpass=f=600,volume=0.055,"
            f"afade=t=in:st=0:d=0.6,afade=t=out:st={max(0.1, duration_sec-0.6):.2f}:d=0.6[a]",
            "-map",
            "[a]",
            "-ar",
            "44100",
            "-ac",
            "2",
            str(out_wav),
        ]
    )
    return out_wav


async def build_scene_audio(
    scene: Dict[str, Any],
    char_profiles: Dict[str, str],
    api_keys: Dict[str, str],
    scene_dir: Path,
    cache_dir: Path,
) -> Dict[str, Any]:
    """Generates dialogue track, lip-sync timeline, optional SFX, and auto-ducked BGM."""
    scene_dir.mkdir(parents=True, exist_ok=True)
    dialogues = scene.get("dialogues") or []
    freesound_key = (api_keys.get("freesound_key") or "").strip()

    segment_paths: List[Path] = []
    timeline: List[Dict[str, Any]] = []
    current_t = 0.25  # brief breathing pause at scene start

    # Leading 0.25s silence
    lead_sil = scene_dir / "lead_sil.wav"
    _run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "0.25", str(lead_sil)])
    segment_paths.append(lead_sil)

    for idx, line in enumerate(dialogues):
        speaker = line.get("speaker_id", "narrator")
        profile = "narrator" if speaker == "narrator" else char_profiles.get(speaker, "yuva")
        wav_path = scene_dir / f"line_{idx}.wav"

        await synthesize_dialogue_wav(line.get("text", ""), profile, wav_path)
        dur = get_audio_duration(wav_path)
        rms = extract_rms_envelope(wav_path, fps=24)

        # Optional Emotion SFX appended briefly if Freesound key available
        sfx_tag = line.get("sfx_tag", "none")
        if sfx_tag in SFX_QUERIES and freesound_key:
            sfx_file = cache_dir / f"sfx_{sfx_tag.strip('[]').lower()}.mp3"
            fetched = await fetch_freesound_clip(SFX_QUERIES[sfx_tag], freesound_key, sfx_file, max_duration=6)
            if fetched:
                mixed_line = scene_dir / f"line_{idx}_sfx.wav"
                _run_ffmpeg(
                    [
                        "-i",
                        str(wav_path),
                        "-i",
                        str(fetched),
                        "-filter_complex",
                        "[1:a]atrim=0:1.6,volume=0.35[s];[0:a][s]amix=inputs=2:duration=first[a]",
                        "-map",
                        "[a]",
                        "-ar",
                        "44100",
                        "-ac",
                        "2",
                        str(mixed_line),
                    ]
                )
                wav_path = mixed_line

        segment_paths.append(wav_path)
        timeline.append(
            {
                "speaker_id": speaker,
                "start": current_t,
                "end": current_t + dur,
                "emotion": line.get("emotion", "neutral"),
                "rms": rms,
            }
        )
        current_t += dur

        # 0.3s natural pause between dialogues
        gap_sil = scene_dir / f"gap_{idx}.wav"
        _run_ffmpeg(["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "0.30", str(gap_sil)])
        segment_paths.append(gap_sil)
        current_t += 0.30

    # Concatenate voice segments
    concat_list = scene_dir / "concat.txt"
    concat_list.write_text("\n".join([f"file '{p.resolve()}'" for p in segment_paths]), encoding="utf-8")
    voice_track = scene_dir / "voice_full.wav"
    _run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(concat_list), "-c:a", "pcm_s16le", str(voice_track)])

    total_dur = max(2.5, get_audio_duration(voice_track))

    # Fetch or generate BGM and duck -18dB under dialogue
    mood = scene.get("mood", "peaceful")
    bgm_file: Optional[Path] = None
    if freesound_key and mood in MOOD_BGM_QUERIES:
        bgm_cache = cache_dir / f"bgm_{mood}.mp3"
        bgm_file = await fetch_freesound_clip(MOOD_BGM_QUERIES[mood], freesound_key, bgm_cache, max_duration=180)

    if bgm_file is None:
        bgm_file = generate_soft_ambient_bgm(total_dur + 1.0, mood, scene_dir / "bgm_fallback.wav")

    final_audio = scene_dir / "scene_audio.wav"
    _run_ffmpeg(
        [
            "-i",
            str(voice_track),
            "-stream_loop",
            "-1",
            "-i",
            str(bgm_file),
            "-t",
            f"{total_dur:.2f}",
            "-filter_complex",
            "[1:a]volume=0.14[bgm];[bgm][0:a]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[ducked];"
            "[0:a][ducked]amix=inputs=2:duration=first:dropout_transition=1[out]",
            "-map",
            "[out]",
            "-ar",
            "44100",
            "-ac",
            "2",
            str(final_audio),
        ]
    )

    return {
        "audio_path": final_audio,
        "duration": total_dur,
        "timeline": timeline,
    }
