import os
import re
import json
import time
import hashlib
import asyncio
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import httpx
from app.config import settings
from app.services.video_engine import get_ffmpeg_bin, run_cmd_async

logger = logging.getLogger("autocut.tts")

TTS_CACHE_DIR = settings.CACHE_DIR / "tts_cache"
TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)

ELEVENLABS_MODELS = [
    {
        "id": "eleven_multilingual_v2",
        "name": "Multilingual v2 (Best Quality)",
        "note": "29 languages incl. English, Urdu, Hindi, Arabic — richest emotion & quality",
    },
    {
        "id": "eleven_turbo_v2_5",
        "name": "Turbo v2.5 (Faster / Cheaper)",
        "note": "32 languages — ~50% lower cost & faster generation",
    },
    {
        "id": "eleven_flash_v2_5",
        "name": "Flash v2.5 (Fastest)",
        "note": "32 languages — ultra-low latency (~75ms) & lowest cost",
    },
]

DEFAULT_FREE_VOICES = [
    {"voice_id": "en-US-ChristopherNeural", "name": "Christopher (US Male - Natural)", "gender": "male", "accent": "American", "language": "English", "category": "edge-tts"},
    {"voice_id": "en-US-JennyNeural", "name": "Jenny (US Female - Expressive)", "gender": "female", "accent": "American", "language": "English", "category": "edge-tts"},
    {"voice_id": "en-US-GuyNeural", "name": "Guy (US Male - Professional)", "gender": "male", "accent": "American", "language": "English", "category": "edge-tts"},
    {"voice_id": "en-US-AriaNeural", "name": "Aria (US Female - Warm)", "gender": "female", "accent": "American", "language": "English", "category": "edge-tts"},
    {"voice_id": "en-GB-RyanNeural", "name": "Ryan (UK Male - Authoritative)", "gender": "male", "accent": "British", "language": "English", "category": "edge-tts"},
]


def _tts_cache_key(
    text: str,
    voice_id: str,
    model_id: str,
    stability: float,
    similarity: float,
    style: float,
    speed: float,
) -> str:
    payload = f"{text}|{voice_id}|{model_id}|{stability:.2f}|{similarity:.2f}|{style:.2f}|{speed:.2f}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _build_atempo_filter(factor: float) -> str:
    """Builds chained ffmpeg atempo filter for any factor in [0.25, 4.0] preserving pitch."""
    filters = []
    remaining = factor
    while remaining > 2.0:
        filters.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5:
        filters.append("atempo=0.5")
        remaining /= 0.5
    filters.append(f"atempo={remaining:.4f}")
    return ",".join(filters)


async def apply_atempo_to_audio(input_path: Path, output_path: Path, factor: float) -> Path:
    """Applies pitch-preserving speed change via ffmpeg atempo."""
    if abs(factor - 1.0) < 0.01:
        if input_path != output_path:
            import shutil
            shutil.copyfile(input_path, output_path)
        return output_path
    ffmpeg_bin = get_ffmpeg_bin()
    atempo_str = _build_atempo_filter(factor)
    await run_cmd_async([
        ffmpeg_bin, "-y", "-i", str(input_path),
        "-filter:a", atempo_str,
        "-c:a", "libmp3lame", "-b:a", "192k",
        str(output_path)
    ])
    return output_path


async def get_elevenlabs_subscription() -> Dict[str, Any]:
    """Fetches remaining ElevenLabs character quota without exposing API key."""
    eleven_key = settings.ELEVENLABS_API_KEY.strip()
    if not eleven_key:
        return {"connected": False, "error": "ElevenLabs API key not configured"}
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                "https://api.elevenlabs.io/v1/user/subscription",
                headers={"xi-api-key": eleven_key},
            )
            if res.status_code == 200:
                data = res.json()
                used = data.get("character_count", 0)
                limit = data.get("character_limit", 0)
                return {
                    "connected": True,
                    "tier": data.get("tier", "free"),
                    "character_count": used,
                    "character_limit": limit,
                    "remaining_characters": max(0, limit - used),
                }
            elif res.status_code == 401:
                return {"connected": False, "error": "Invalid ElevenLabs API key"}
            return {"connected": False, "error": f"ElevenLabs HTTP {res.status_code}"}
    except Exception as e:
        return {"connected": False, "error": str(e)}


async def fetch_elevenlabs_voice_by_id(voice_id: str) -> Dict[str, Any]:
    """Fetches a single voice by ID from ElevenLabs (e.g. from Voice Library)."""
    eleven_key = settings.ELEVENLABS_API_KEY.strip()
    if not eleven_key:
        raise ValueError("ElevenLabs API key is not configured on the server.")
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.get(
            f"https://api.elevenlabs.io/v1/voices/{voice_id.strip()}",
            headers={"xi-api-key": eleven_key},
        )
        if res.status_code == 200:
            ev = res.json()
            labels = ev.get("labels", {}) or {}
            return {
                "voice_id": ev["voice_id"],
                "name": ev.get("name", voice_id),
                "gender": labels.get("gender", "unknown"),
                "accent": labels.get("accent", "unknown"),
                "language": labels.get("language", "en"),
                "preview_url": ev.get("preview_url", ""),
                "category": ev.get("category", "library"),
            }
        elif res.status_code == 401:
            raise ValueError("Invalid ElevenLabs API key.")
        elif res.status_code == 404:
            raise ValueError(f"Voice ID '{voice_id}' not found in ElevenLabs.")
        raise RuntimeError(f"ElevenLabs error {res.status_code}")


async def get_available_voices() -> List[Dict[str, Any]]:
    voices = list(DEFAULT_FREE_VOICES)
    eleven_key = settings.ELEVENLABS_API_KEY.strip()
    if eleven_key:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(
                    "https://api.elevenlabs.io/v1/voices",
                    headers={"xi-api-key": eleven_key}
                )
                if res.status_code == 200:
                    el_voices = []
                    for ev in res.json().get("voices", []):
                        labels = ev.get("labels", {}) or {}
                        el_voices.append({
                            "voice_id": ev["voice_id"],
                            "name": ev["name"],
                            "gender": labels.get("gender", "unknown"),
                            "accent": labels.get("accent", "unknown"),
                            "language": labels.get("language", "en"),
                            "preview_url": ev.get("preview_url", ""),
                            "category": ev.get("category", "premade"),
                        })
                    voices = el_voices + voices
        except Exception as e:
            logger.error(f"Error fetching ElevenLabs voices: {e}")
    return voices


async def generate_voiceover_edge(text: str, voice_id: str, output_path: Path, speed: float = 1.0) -> Path:
    """Generates natural human voice speech using Edge-TTS with speed control, with SAPI/gTTS fallback."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    target_voice = voice_id if voice_id and "Neural" in voice_id else "en-US-ChristopherNeural"

    # Edge-TTS rate string: e.g. +20%, -15%
    pct_delta = int(round((speed - 1.0) * 100))
    rate_str = f"{pct_delta:+d}%"

    try:
        import edge_tts
        for attempt in range(2):
            try:
                communicate = edge_tts.Communicate(text, target_voice, rate=rate_str, volume="+0%")
                await asyncio.wait_for(communicate.save(str(output_path)), timeout=15.0)
                if output_path.exists() and output_path.stat().st_size > 1000:
                    return output_path
            except Exception as e:
                logger.warning(f"Edge-TTS attempt {attempt+1} failed for {target_voice}: {e}")
                await asyncio.sleep(0.5)
    except Exception as e:
        logger.warning(f"Edge-TTS failed for voice {voice_id}: {e}, falling back to local TTS")

    try:
        import pyttsx3
        loop = asyncio.get_event_loop()
        def _synth_pyttsx3():
            engine = pyttsx3.init()
            voices = engine.getProperty('voices')
            male_voices = [v for v in voices if 'david' in v.name.lower() or 'male' in v.name.lower()]
            if male_voices:
                engine.setProperty('voice', male_voices[0].id)
            engine.setProperty('rate', int(150 * speed))
            engine.setProperty('volume', 1.0)
            engine.save_to_file(text, str(output_path))
            engine.runAndWait()
        await loop.run_in_executor(None, _synth_pyttsx3)
        if output_path.exists() and output_path.stat().st_size > 1000:
            return output_path
    except Exception as e:
        logger.warning(f"SAPI TTS failed: {e}")

    try:
        from gtts import gTTS
        loop = asyncio.get_event_loop()
        def _synth_gtts():
            tts = gTTS(text=text, lang='en', tld='com', slow=False)
            tts.save(str(output_path))
        await loop.run_in_executor(None, _synth_gtts)
        if output_path.exists() and output_path.stat().st_size > 1000:
            return output_path
    except Exception as e:
        logger.error(f"All TTS methods failed: {e}")

    return output_path


async def generate_voiceover_elevenlabs(
    text: str,
    voice_id: str,
    output_path: Path,
    model_id: str = "eleven_multilingual_v2",
    stability: float = 0.5,
    similarity: float = 0.75,
    style: float = 0.0,
    speed: float = 1.0,
    previous_text: Optional[str] = None,
    next_text: Optional[str] = None,
) -> Path:
    eleven_key = settings.ELEVENLABS_API_KEY.strip()
    if not eleven_key:
        raise ValueError("ElevenLabs API key is missing")

    # Clamp native speed to ElevenLabs supported range [0.7, 1.2]
    native_speed = max(0.7, min(1.2, speed))
    post_atempo = speed / native_speed

    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {"xi-api-key": eleven_key, "Content-Type": "application/json"}
    payload: Dict[str, Any] = {
        "text": text,
        "model_id": model_id or "eleven_multilingual_v2",
        "voice_settings": {
            "stability": stability,
            "similarity_boost": similarity,
            "style": style,
            "speed": round(native_speed, 2),
        },
    }
    if previous_text:
        payload["previous_text"] = previous_text[-300:]
    if next_text:
        payload["next_text"] = next_text[:300]

    last_err = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=35.0) as client:
                resp = await client.post(url, json=payload, headers=headers)
                if resp.status_code == 200:
                    if abs(post_atempo - 1.0) > 0.01:
                        raw_tmp = output_path.with_suffix(".raw.mp3")
                        with open(raw_tmp, "wb") as f:
                            f.write(resp.content)
                        await apply_atempo_to_audio(raw_tmp, output_path, post_atempo)
                        if raw_tmp.exists():
                            raw_tmp.unlink()
                    else:
                        with open(output_path, "wb") as f:
                            f.write(resp.content)
                    return output_path
                elif resp.status_code == 401:
                    raise ValueError("Invalid ElevenLabs API key or unauthorized.")
                elif resp.status_code in (402, 429):
                    if "quota" in resp.text.lower() or resp.status_code == 402:
                        raise RuntimeError("ElevenLabs quota exceeded.")
                    # Rate limit — exponential backoff
                    await asyncio.sleep(1.5 * (2 ** attempt))
                    last_err = RuntimeError(f"ElevenLabs rate limit (429)")
                else:
                    last_err = RuntimeError(f"ElevenLabs error {resp.status_code}")
                    await asyncio.sleep(1.0 * (2 ** attempt))
        except ValueError:
            raise
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.0 * (2 ** attempt))

    raise last_err or RuntimeError("ElevenLabs TTS failed after retries")


def parse_speaker_tag(text: str) -> Tuple[Optional[str], str]:
    """Extracts optional [Speaker]: prefix from a chunk."""
    m = re.match(r'^\s*\[([^\]]+)\]\s*:\s*(.+)$', text, re.DOTALL)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None, text


async def synthesize_scene_audio(
    text: str,
    voice_id: str,
    output_file: Path,
    model_id: str = "eleven_multilingual_v2",
    stability: float = 0.5,
    similarity: float = 0.75,
    style: float = 0.0,
    speed: float = 1.0,
    previous_text: Optional[str] = None,
    next_text: Optional[str] = None,
) -> Path:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    _, clean_text = parse_speaker_tag(text)

    # Check disk cache first
    ckey = _tts_cache_key(clean_text, voice_id, model_id, stability, similarity, style, speed)
    cached_file = TTS_CACHE_DIR / f"{ckey}.mp3"
    if cached_file.exists() and cached_file.stat().st_size > 1000:
        import shutil
        shutil.copyfile(cached_file, output_file)
        return output_file

    if settings.ELEVENLABS_API_KEY.strip() and not voice_id.endswith("Neural"):
        try:
            await generate_voiceover_elevenlabs(
                clean_text, voice_id, output_file,
                model_id=model_id, stability=stability,
                similarity=similarity, style=style, speed=speed,
                previous_text=previous_text, next_text=next_text,
            )
            if output_file.exists() and output_file.stat().st_size > 1000:
                import shutil
                shutil.copyfile(output_file, cached_file)
            return output_file
        except Exception as e:
            logger.warning(f"ElevenLabs failed ({e}), falling back to Edge/Local TTS")
            await generate_voiceover_edge(clean_text, "en-US-ChristopherNeural", output_file, speed=speed)
            return output_file
    else:
        target_voice = voice_id if voice_id.endswith("Neural") else "en-US-ChristopherNeural"
        await generate_voiceover_edge(clean_text, target_voice, output_file, speed=speed)
        if output_file.exists() and output_file.stat().st_size > 1000:
            import shutil
            shutil.copyfile(output_file, cached_file)
        return output_file
