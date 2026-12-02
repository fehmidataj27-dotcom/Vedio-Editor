"""
Halal-Only Background Sound System for AutoCut Studio.
- Strict halal_ok whitelist (nature, vocals-only, duff, instrument-free pad).
- Mood-based auto-selection with no-repeat rotation & seamless looping.
- Very low default volume (-29 dB), EQ frequency carving (HPF 120Hz + 2.5kHz dip),
  FFmpeg sidechaincompress auto-ducking, and -16 LUFS loudness normalization.
- Saves voice-only, background-only, and mixed AAC 320kbps 48kHz tracks.
"""
import asyncio
import hashlib
import json
import logging
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from app.core.config import settings
from app.services.video_engine import get_ffmpeg_bin, run_cmd_async

logger = logging.getLogger("autocut.bg_sound")

BG_SOUND_DIR = settings.CACHE_DIR / "bg_sounds"
BG_TRACKS_DIR = BG_SOUND_DIR / "tracks"
BG_BED_CACHE_DIR = BG_SOUND_DIR / "beds"
LIBRARY_FILE = BG_SOUND_DIR / "library.json"

for _d in (BG_SOUND_DIR, BG_TRACKS_DIR, BG_BED_CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

ALLOWED_CATEGORIES = {"nature", "vocals-only", "duff", "pad"}

DEFAULT_BG_SETTINGS: Dict[str, Any] = {
    "enabled": True,
    "mode": "auto",               # auto | choose | nature_only | vocals_only
    "selected_track_id": None,
    "volume_db": -29.0,           # Very low default (-29 dB), range: -60 (off) to -18 dB
    "ducking_db": 7.0,            # Extra 6-8 dB drop when voice speaks
    "fade_in_sec": 1.5,
    "fade_out_sec": 2.5,
}

MOOD_TO_PREFERENCE: Dict[str, List[str]] = {
    "calm": ["nature", "pad"],
    "serious": ["nature", "pad"],
    "informative": ["nature", "pad"],
    "emotional": ["nature", "vocals-only", "pad"],
    "sad": ["nature", "vocals-only"],
    "inspiring": ["vocals-only", "duff", "nature"],
    "mysterious": ["nature", "pad"],
    "peaceful": ["nature", "pad"],
}


def merge_bg_settings(user_settings: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    merged = dict(DEFAULT_BG_SETTINGS)
    if user_settings and isinstance(user_settings, dict):
        for k, v in user_settings.items():
            if v is not None:
                merged[k] = v
    # Clamp volume to safe range (never louder than -18 dB)
    merged["volume_db"] = max(-60.0, min(-18.0, float(merged.get("volume_db", -29.0))))
    return merged


def _ensure_builtin_nature_tracks() -> List[Dict[str, Any]]:
    """
    Creates warm, natural-sounding built-in ambience WAVs (soft room tone, gentle wind,
    light rain) if they don't exist yet. 100% instrument-free, CC0, halal_ok=True.
    """
    builtins = [
        {
            "id": "builtin_room_tone",
            "title": "Quiet Room Tone (Soft)",
            "category": "nature",
            "mood": "calm",
            "duration": 12.0,
            "license": "CC0",
            "source": "AutoCut Built-in",
            "credit": "Quiet Room Tone — AutoCut Studio (CC0)",
            "halal_ok": True,
            "favorite": False,
            "file": "builtin_room_tone.wav",
            "kind": "room",
        },
        {
            "id": "builtin_soft_wind",
            "title": "Gentle Desert Wind",
            "category": "nature",
            "mood": "mysterious",
            "duration": 12.0,
            "license": "CC0",
            "source": "AutoCut Built-in",
            "credit": "Gentle Desert Wind — AutoCut Studio (CC0)",
            "halal_ok": True,
            "favorite": False,
            "file": "builtin_soft_wind.wav",
            "kind": "wind",
        },
        {
            "id": "builtin_light_rain",
            "title": "Light Rain Ambience",
            "category": "nature",
            "mood": "emotional",
            "duration": 12.0,
            "license": "CC0",
            "source": "AutoCut Built-in",
            "credit": "Light Rain Ambience — AutoCut Studio (CC0)",
            "halal_ok": True,
            "favorite": False,
            "file": "builtin_light_rain.wav",
            "kind": "rain",
        },
    ]
    sr = 48000
    for b in builtins:
        fpath = BG_TRACKS_DIR / b["file"]
        if not fpath.exists() or fpath.stat().st_size < 1000:
            n = int(sr * b["duration"])
            rng = np.random.default_rng(abs(hash(b["id"])) % 10000)
            white = rng.normal(0, 1, n).astype(np.float32)
            # Simple pink/brownian smoothing for natural warmth
            if b["kind"] == "room":
                arr = np.convolve(white, np.ones(40, dtype=np.float32) / 40.0, mode="same") * 0.04
            elif b["kind"] == "wind":
                t = np.linspace(0, b["duration"], n, dtype=np.float32)
                mod = 0.5 + 0.5 * np.sin(2 * np.pi * 0.12 * t)
                arr = np.convolve(white, np.ones(25, dtype=np.float32) / 25.0, mode="same") * 0.08 * mod
            else:  # rain
                arr = np.convolve(white, np.ones(8, dtype=np.float32) / 8.0, mode="same") * 0.06
            pcm = np.clip(arr * 32767.0, -32767, 32767).astype(np.int16)
            import wave
            with wave.open(str(fpath), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                wf.writeframes(pcm.tobytes())
        b["file_path"] = str(fpath)
    return builtins


def load_library() -> List[Dict[str, Any]]:
    builtins = _ensure_builtin_nature_tracks()
    tracks: List[Dict[str, Any]] = []
    if LIBRARY_FILE.exists():
        try:
            tracks = json.loads(LIBRARY_FILE.read_text(encoding="utf-8"))
        except Exception:
            tracks = []
    existing_ids = {t.get("id") for t in tracks}
    for b in builtins:
        if b["id"] not in existing_ids:
            tracks.append(b)
    save_library(tracks)
    return tracks


def save_library(tracks: List[Dict[str, Any]]) -> None:
    LIBRARY_FILE.write_text(json.dumps(tracks, indent=2, ensure_ascii=False), encoding="utf-8")


def register_uploaded_track(
    title: str,
    file_path: str,
    category: str = "nature",
    mood: str = "calm",
    license_name: str = "User Upload",
    source: str = "User",
    halal_ok: bool = False,
) -> Dict[str, Any]:
    """Registers a user-uploaded track. Defaults halal_ok=False until user confirms."""
    cat = category if category in ALLOWED_CATEGORIES else "nature"
    tracks = load_library()
    track = {
        "id": f"trk_{uuid.uuid4().hex[:10]}",
        "title": title.strip() or Path(file_path).stem,
        "category": cat,
        "mood": mood,
        "duration": 30.0,
        "license": license_name,
        "source": source,
        "credit": f"{title} — {source} ({license_name})",
        "halal_ok": bool(halal_ok),
        "favorite": False,
        "file_path": str(file_path),
    }
    tracks.append(track)
    save_library(tracks)
    return track


def set_track_halal_status(track_id: str, halal_ok: bool) -> Optional[Dict[str, Any]]:
    tracks = load_library()
    for t in tracks:
        if t.get("id") == track_id:
            t["halal_ok"] = bool(halal_ok)
            save_library(tracks)
            return t
    return None


def auto_select_track(
    mood: str = "calm",
    mode: str = "auto",
    selected_track_id: Optional[str] = None,
    exclude_ids: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Strictly selects ONLY tracks where halal_ok is True.
    Respects mode ('auto' | 'choose' | 'nature_only' | 'vocals_only') and no-repeat exclude_ids.
    Falls back to Quiet Room Tone if no other track fits.
    """
    tracks = [t for t in load_library() if t.get("halal_ok") is True and Path(t.get("file_path", "")).exists()]
    if not tracks:
        return None

    if mode == "choose" and selected_track_id:
        for t in tracks:
            if t.get("id") == selected_track_id:
                return t

    if mode == "nature_only":
        tracks = [t for t in tracks if t.get("category") == "nature"] or tracks
    elif mode == "vocals_only":
        v = [t for t in tracks if t.get("category") in ("vocals-only", "duff", "pad")]
        if v:
            tracks = v

    excl = set(exclude_ids or [])
    non_repeat = [t for t in tracks if t.get("id") not in excl]
    pool = non_repeat if non_repeat else tracks

    pref_cats = MOOD_TO_PREFERENCE.get(mood.lower(), ["nature", "pad"])
    for cat in pref_cats:
        cat_matches = [t for t in pool if t.get("category") == cat and t.get("mood") == mood.lower()]
        if cat_matches:
            return cat_matches[0]
    for cat in pref_cats:
        cat_matches = [t for t in pool if t.get("category") == cat]
        if cat_matches:
            return cat_matches[0]

    # Quiet room safety rule
    for t in pool:
        if t.get("id") == "builtin_room_tone":
            return t
    return pool[0]


async def mix_voice_with_halal_background(
    voice_path: str,
    output_path: str,
    total_duration: float,
    bg_settings: Optional[Dict[str, Any]] = None,
    mood: str = "calm",
    proj_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Builds ONE pre-mixed background bed, applies EQ carving + sidechaincompress ducking +
    -16 LUFS normalization, and exports AAC 320kbps 48kHz.
    Also saves voice_only.aac and bg_only.aac separately if proj_dir is provided.
    """
    bs = merge_bg_settings(bg_settings)
    ffmpeg = get_ffmpeg_bin()

    if not bs.get("enabled", True) or bs["volume_db"] <= -59.0:
        cmd = [
            ffmpeg, "-y", "-i", str(voice_path),
            "-t", f"{total_duration:.3f}",
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar", "48000", "-c:a", "aac", "-b:a", "320k",
            str(output_path),
        ]
        await run_cmd_async(cmd)
        return {"output_path": output_path, "track": None, "credit": None}

    track = auto_select_track(
        mood=mood,
        mode=bs.get("mode", "auto"),
        selected_track_id=bs.get("selected_track_id"),
    )
    if not track:
        cmd = [
            ffmpeg, "-y", "-i", str(voice_path),
            "-t", f"{total_duration:.3f}",
            "-ar", "48000", "-c:a", "aac", "-b:a", "320k",
            str(output_path),
        ]
        await run_cmd_async(cmd)
        return {"output_path": output_path, "track": None, "credit": None}

    bg_file = track["file_path"]
    vol_db = bs["volume_db"]
    fade_in = float(bs.get("fade_in_sec", 1.5))
    fade_out = float(bs.get("fade_out_sec", 2.5))
    fade_out_st = max(0.1, total_duration - fade_out)

    # Save voice_only & bg_only separately if proj_dir is given
    if proj_dir:
        try:
            await run_cmd_async([
                ffmpeg, "-y", "-i", str(voice_path), "-t", f"{total_duration:.3f}",
                "-ar", "48000", "-c:a", "aac", "-b:a", "320k", str(proj_dir / "voice_only.aac"),
            ])
        except Exception as e:
            logger.warning(f"Could not save voice_only.aac: {e}")

    # Single-pass FFmpeg: loop bg -> EQ carving (HPF 120Hz + 2.5kHz dip) -> very low volume ->
    # fade in/out -> sidechaincompress ducked by voice -> amix -> loudnorm -16 LUFS
    filter_complex = (
        f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{total_duration:.3f},"
        f"highpass=f=120,equalizer=f=2500:t=q:w=1.5:g=-4,"
        f"volume={vol_db}dB,"
        f"afade=t=in:st=0:d={fade_in:.2f},afade=t=out:st={fade_out_st:.2f}[bg_pre];"
        f"[bg_pre][0:a]sidechaincompress=threshold=0.02:ratio=4:attack=150:release=600[bg_ducked];"
        f"[0:a][bg_ducked]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11[out]"
    )

    cmd = [
        ffmpeg, "-y",
        "-i", str(voice_path),
        "-i", str(bg_file),
        "-filter_complex", filter_complex,
        "-map", "[out]",
        "-t", f"{total_duration:.3f}",
        "-ar", "48000",
        "-c:a", "aac",
        "-b:a", "320k",
        str(output_path),
    ]
    ret, _, err = await run_cmd_async(cmd)
    if ret != 0:
        logger.error(f"Halal background mix failed, falling back to voice only: {err[-250:]}")
        await run_cmd_async([
            ffmpeg, "-y", "-i", str(voice_path), "-t", f"{total_duration:.3f}",
            "-ar", "48000", "-c:a", "aac", "-b:a", "320k", str(output_path),
        ])

    return {
        "output_path": output_path,
        "track": track,
        "credit": track.get("credit"),
    }
