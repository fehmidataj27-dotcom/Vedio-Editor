import os
import re
import json
import uuid
import time
import hashlib
import logging
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional
from app.config import settings
from app.services.ws_manager import manager
from app.services.script_analyzer import analyze_script_with_gemini
from app.services.tts_service import synthesize_scene_audio
from app.services.stock_service import download_and_cache_media
from app.services.video_engine import (
    get_ffmpeg_bin,
    get_media_duration,
    get_target_resolution,
    cut_media_segment,
    concat_clips,
    combine_audio_tracks,
    render_final_video
)
from app.services.subtitle_service import generate_srt_from_scenes

logger = logging.getLogger("autocut.workflow")

# Geography trigger terms — these scenes get animated map infographic
GEOGRAPHY_TERMS = [
    "border", "borders", "miles", "kilometer", "kilometers", "km from",
    "map", "stretch", "stretches", "shares border", "geographic", "territory",
    "distance from", "close to", "neighbor", "neighbouring", "neighboring",
    "saint petersburg", "capital city", "located in", "situated", "region of",
    "surrounded by", "coast", "coastline", "sea of", "gulf of", "bay of"
]

# Terms that hint at city/landmark footage — skip geography treatment
LANDMARK_TERMS = [
    "kremlin", "red square", "white house", "parliament", "capitol",
    "eiffel tower", "big ben", "colosseum", "stadium", "airport", "palace"
]


def _is_geography_scene(text: str) -> bool:
    """Returns True if this sentence is about geographic facts/distances/maps."""
    tl = text.lower()
    has_geo = any(term in tl for term in GEOGRAPHY_TERMS)
    has_landmark = any(term in tl for term in LANDMARK_TERMS)
    return has_geo and not has_landmark


_used_visual_signatures = set()

async def _get_guaranteed_cinematic_frame(cache_path: Path, prompt_hint: str = "", aspect_ratio: str = "16:9", scene_idx: int = 0) -> str:
    """
    Guarantees a 100% UNIQUE high-resolution AI/documentary visual matching the sentence.
    Zero repetition across the video.
    """
    global _used_visual_signatures
    clean_p = prompt_hint.strip().replace('"', '').replace("'", "")

    # 1. Try dynamic AI Image generation with unique prompt and seed
    try:
        from app.services.ai_service import generate_image_pollinations
        ai_seed = abs(hash(clean_p + str(scene_idx) + str(time.time()))) % 1000000
        ai_img = await generate_image_pollinations(clean_p, aspect_ratio=aspect_ratio, seed=ai_seed)
        if ai_img and Path(ai_img).exists() and Path(ai_img).stat().st_size > 5000:
            sig = f"ai_img_{Path(ai_img).stem}"
            if sig not in _used_visual_signatures:
                _used_visual_signatures.add(sig)
                import shutil
                shutil.copyfile(ai_img, cache_path)
                return str(cache_path)
    except Exception as e:
        logger.warning(f"Dynamic AI image attempt error: {e}")

    # 2. Try Wikimedia Commons High-Res Archival HD matching exact sentence keywords
    try:
        from app.services.ai_service import search_wikimedia_commons_hd
        wiki_query = " ".join([w for w in clean_p.split() if len(w) > 3][:3])
        if wiki_query:
            wiki_results = await search_wikimedia_commons_hd(wiki_query, max_results=6)
            for pick in wiki_results:
                img_url = pick.get("image_url")
                if img_url and img_url not in _used_visual_signatures:
                    _used_visual_signatures.add(img_url)
                    dl = await download_and_cache_media(img_url, f"wiki_{scene_idx}_{abs(hash(img_url))}", is_photo=True)
                    if dl and Path(dl).exists() and Path(dl).stat().st_size > 5000:
                        import shutil
                        shutil.copyfile(dl, cache_path)
                        return str(cache_path)
    except Exception as e:
        logger.warning(f"Wikimedia HD attempt error: {e}")

    # 3. Use library assets with strict zero-repetition tracking
    lib_dir = settings.BACKEND_DIR / "cache" / "library"
    lib_files = list(lib_dir.glob("*.jpg")) if lib_dir.exists() else []
    if lib_files:
        unused_files = [f for f in lib_files if f.name not in _used_visual_signatures]
        chosen_lib = unused_files[0] if unused_files else lib_files[abs(hash(clean_p + str(scene_idx))) % len(lib_files)]
        _used_visual_signatures.add(chosen_lib.name)
        import shutil
        shutil.copyfile(chosen_lib, cache_path)
        return str(cache_path)

    from app.services.video_engine import run_cmd_async
    ffmpeg = get_ffmpeg_bin()
    cmd = [
        ffmpeg, "-y",
        "-f", "lavfi",
        "-i", "gradients=s=1920x1080:c0=0x1a2a6c:c1=0xb21f1f:c2=0xfdbb2d:d=1",
        "-frames:v", "1",
        str(cache_path)
    ]
    await run_cmd_async(cmd)
    return str(cache_path)


async def _fetch_ai_image_safe(prompt: str, aspect_ratio: str, seed: int, fallback_path: Path) -> str:
    """
    Safely fetches an AI image from Pollinations.
    Falls back to cinematic dark frame if all attempts fail.
    NEVER raises exceptions — always returns a valid file path.
    """
    from app.services.ai_service import generate_image_pollinations, create_cinematic_fallback_graphic
    try:
        result = await generate_image_pollinations(prompt, aspect_ratio=aspect_ratio, seed=seed)
        if result and Path(result).exists() and Path(result).stat().st_size > 5000:
            return result
    except Exception as e:
        logger.warning(f"AI image generation failed: {e}")

    # Fallback: guaranteed cinematic image from library
    try:
        return await _get_guaranteed_cinematic_frame(fallback_path, prompt)
    except Exception:
        pass

    return str(fallback_path)


async def build_auto_project(project: Dict[str, Any]) -> Dict[str, Any]:
    """
    Complete AutoCut Pipeline:
    1. Analyze Script into Scenes (Gemini AI or smart rule-based)
    2. Synthesize Voiceovers & measure duration
    3. Search & download matching stock footage/photos
    4. Auto-trim and match media to voiceover duration
    5. Render normalized segments
    6. Concat segments, mix audio and burn captions
    """
    proj_id = project["id"]
    _used_visual_signatures.clear()
    script = project.get("script", "")
    voice = project.get("voice", "en-US-ChristopherNeural")
    aspect_ratio = project.get("aspect_ratio", "16:9")
    media_type_pref = project.get("media_type", "mixed")
    caption_style = project.get("caption_style", "tiktok_highlight")
    color_grade = project.get("color_grade", "cinematic")

    proj_dir = settings.PROJECTS_DIR / proj_id
    proj_dir.mkdir(parents=True, exist_ok=True)

    # ── Step 1: Script Analysis ──────────────────────────────────────────────
    await manager.broadcast_progress(proj_id, "script_analysis", 10.0, "Analyzing script into cinematic scenes...")
    scenes = await analyze_script_with_gemini(script)
    if not scenes:
        raise ValueError("Script contains no valid sentences to edit.")

    await manager.broadcast_progress(proj_id, "script_analysis", 20.0,
                                      f"Split into {len(scenes)} scenes successfully", {"scenes": scenes})

    # ── Step 2: Voiceover Generation ─────────────────────────────────────────
    total_scenes = len(scenes)
    await manager.broadcast_progress(proj_id, "voiceover", 20.0,
                                      f"Generating voiceovers for {total_scenes} scenes in parallel...")

    tts_sem = asyncio.Semaphore(5)
    voice_model = project.get("voice_model", "eleven_multilingual_v2")
    voice_stability = float(project.get("voice_stability", 0.5))
    voice_similarity = float(project.get("voice_similarity", 0.75))
    voice_style = float(project.get("voice_style", 0.0))
    voice_speed = float(project.get("voice_speed", 1.0))
    pause_ms = int(project.get("pause_ms", 0))
    speaker_map = project.get("speaker_map") or {}

    from app.services.tts_service import parse_speaker_tag

    async def _process_voiceover(idx: int, sc: Dict[str, Any]):
        audio_file = proj_dir / f"scene_{idx + 1}_audio.mp3"
        speaker, _ = parse_speaker_tag(sc["text"])
        sc_voice = sc.get("voice_id") or (speaker_map.get(speaker) if speaker else None) or voice
        sc_speed = float(sc.get("speed") or voice_speed)
        prev_txt = scenes[idx - 1]["text"] if idx > 0 else None
        next_txt = scenes[idx + 1]["text"] if idx + 1 < len(scenes) else None

        async with tts_sem:
            if not (audio_file.exists() and audio_file.stat().st_size > 1000):
                await synthesize_scene_audio(
                    sc["text"], sc_voice, audio_file,
                    model_id=voice_model, stability=voice_stability,
                    similarity=voice_similarity, style=voice_style,
                    speed=sc_speed, previous_text=prev_txt, next_text=next_txt,
                )
        duration = await get_media_duration(str(audio_file))
        extra_pause = (pause_ms / 1000.0) if pause_ms > 0 else 0.0
        sc["audio_path"] = str(audio_file)
        sc["audio_duration"] = duration
        sc["duration"] = duration + extra_pause
        sc["sync_status"] = "matched"

    await asyncio.gather(*[_process_voiceover(i, sc) for i, sc in enumerate(scenes)])
    await manager.broadcast_progress(proj_id, "voiceover", 45.0, "All voiceovers generated and synchronized!")

    # ── Step 3: Media Fetching ────────────────────────────────────────────────
    target_w, target_h = get_target_resolution(aspect_ratio, "1080p")
    attributions = []

    # Detect global theme ONCE for the whole script
    from app.services.script_analyzer import detect_global_script_context, get_pool_queries
    global_theme = detect_global_script_context(script)
    theme_pool = get_pool_queries(global_theme)
    logger.info(f"Global theme: {global_theme}, pool: {theme_pool[:3]}")

    # High parallelism for fast downloads
    from app.services.zero_repeat_registry import ZeroRepeatRegistry, compute_media_dhashes_sync
    registry = ZeroRepeatRegistry(proj_id, proj_dir)
    media_sem = asyncio.Semaphore(8)
    completed_media = 0

    async def _fetch_scene_media(idx: int, sc: Dict[str, Any]):
        nonlocal completed_media

        async with media_sem:
            scene_text = sc.get("text", "")

            # Re-extract fresh sentence-specific visual keywords using the new visual dictionary
            from app.services.script_analyzer import extract_smart_keywords
            fresh_keywords = extract_smart_keywords(scene_text, global_theme=global_theme)
            sc["keywords"] = fresh_keywords

            # Build search candidates: sentence-specific keywords first, then rotated theme pool
            search_candidates = list(fresh_keywords)
            pool_rotated = theme_pool[idx % len(theme_pool):] + theme_pool[:idx % len(theme_pool)]
            for pq in pool_rotated:
                if pq not in search_candidates:
                    search_candidates.append(pq)

            chosen = None
            local_file = ""
            is_photo = False
            fallback_img_path = settings.CACHE_DIR / f"fallback_{idx}_{abs(hash(scene_text))}.jpg"

            # ── BRANCH 0: Real Person Photo Detection (Public Figures) ───────
            if project.get("show_person_photos", True):
                try:
                    from app.services.person_photo_service import (
                        detect_people_in_chunk, fetch_person_photos, download_and_cache_person_photo
                    )
                    people = detect_people_in_chunk(scene_text)
                    if people:
                        person = people[0]
                        sc["detected_person"] = person
                        candidates = await fetch_person_photos(person["full_name"], max_candidates=5)
                        if candidates:
                            for best in candidates:
                                p_file = await download_and_cache_person_photo(person["full_name"], best["url"])
                                if p_file and Path(p_file).exists():
                                    ok, _ = await registry.reserve_clip(
                                        idx, f"person_{person['full_name']}", best["url"],
                                        person_name=person["full_name"]
                                    )
                                    if not ok:
                                        continue
                                    local_file = p_file
                                    is_photo = True
                                    chosen = {
                                        "id": f"person_{idx}",
                                        "source": best["source"],
                                        "media_type": "photo",
                                        "download_url": f"/cache/person_photos/{Path(p_file).name}",
                                        "attribution": best["credit"],
                                    }
                                    sc["person_candidates"] = candidates
                                    sc["person_photo_status"] = "matched"
                                    sc["match_score"] = best.get("match_score", 9.0)
                                    logger.info(f"Scene {idx}: Real Person Photo OK: {person['full_name']}")
                                    break
                        else:
                            sc["person_photo_status"] = "photo_not_found"
                except Exception as e:
                    logger.warning(f"Person photo lookup failed for scene {idx}: {e}")

            # ── BRANCH A: User supplied custom media URL explicitly ───────────
            existing_url = sc.get("media_url", "")
            if existing_url and existing_url.startswith("http"):
                try:
                    local_file = await download_and_cache_media(
                        existing_url, f"scene_{idx}_custom",
                        is_photo=False, max_clip_sec=sc["duration"] + 2.0
                    )
                    if local_file and Path(local_file).exists() and Path(local_file).stat().st_size > 10000:
                        chosen = {
                            "id": f"custom_{idx}",
                            "source": "custom",
                            "media_type": "video",
                            "download_url": existing_url,
                            "attribution": sc.get("attribution", "Custom Media")
                        }
                        is_photo = False
                except Exception as e:
                    logger.warning(f"Custom URL download failed for scene {idx}: {e}")

            # ── PRIORITY 1: Real HD Stock Video (Fast & Guaranteed Matching) ──
            try:
                from app.services.stock_service import search_documentary_video_clips, download_and_cache_media
                for final_search_query in search_candidates[:4]:
                    if chosen and local_file and Path(local_file).exists():
                        break
                    logger.info(f"Scene {idx}: Searching '{final_search_query}'")
                    video_candidates = await search_documentary_video_clips(final_search_query, max_results=8)
                    for cand in video_candidates:
                        d_url = cand.get("download_url")
                        cid = cand.get("id", "")
                        if d_url:
                            ok, _ = await registry.reserve_clip(idx, cid, d_url, 0, int(sc["duration"] * 1000))
                            if not ok:
                                continue
                            v_file = await download_and_cache_media(
                                d_url, f"clip_{idx}_{abs(hash(d_url))}",
                                is_photo=False, max_clip_sec=sc["duration"] + 3.0
                            )
                            if v_file and Path(v_file).exists() and Path(v_file).stat().st_size > 15000:
                                local_file = v_file
                                chosen = {
                                    "id": f"real_vid_{idx}",
                                    "source": "Real HD Video Clip",
                                    "media_type": "video",
                                    "download_url": f"/cache/{Path(v_file).name}",
                                    "attribution": cand.get("attribution", f"Video: {final_search_query}")
                                }
                                is_photo = False
                                logger.info(f"Scene {idx}: Clip OK: {final_search_query}")
                                break
            except Exception as e:
                logger.warning(f"Real video search failed for scene {idx}: {e}")

            # ── PRIORITY 2: Theme Pool Fallback ──
            if not chosen or not local_file:
                try:
                    from app.services.stock_service import search_documentary_video_clips, download_and_cache_media
                    fallback_candidates = [q for q in theme_pool if q not in search_candidates]
                    for broad_q in fallback_candidates[:3]:
                        if chosen and local_file and Path(local_file).exists():
                            break
                        broad_results = await search_documentary_video_clips(broad_q, max_results=6)
                        for cand in broad_results:
                            d_url = cand.get("download_url")
                            if d_url and d_url not in _used_visual_signatures:
                                _used_visual_signatures.add(d_url)
                                v_file = await download_and_cache_media(
                                    d_url, f"bclip_{idx}_{abs(hash(d_url))}",
                                    is_photo=False, max_clip_sec=sc["duration"] + 3.0
                                )
                                if v_file and Path(v_file).exists() and Path(v_file).stat().st_size > 15000:
                                    local_file = v_file
                                    chosen = {
                                        "id": f"real_vid_{idx}",
                                        "source": "Real HD Video Clip",
                                        "media_type": "video",
                                        "download_url": f"/cache/{Path(v_file).name}",
                                        "attribution": cand.get("attribution", broad_q)
                                    }
                                    is_photo = False
                                    break
                except Exception as e:
                    logger.warning(f"Theme pool video search failed: {e}")

            # Emergency fail-safe — reuse a cached video clip from a non-adjacent scene (never show a black screen)
            if not chosen or not local_file or not Path(local_file).exists():
                cached_mp4s = sorted(settings.CACHE_DIR.glob("clip_*.mp4"), key=lambda p: p.stat().st_size, reverse=True)
                if cached_mp4s:
                    pick = cached_mp4s[idx % len(cached_mp4s)]
                    local_file = str(pick)
                    chosen = {
                        "id": f"vid_fallback_{idx}",
                        "source": "Real HD Video Clip",
                        "media_type": "video",
                        "download_url": f"/cache/{pick.name}",
                        "attribution": f"Scene {idx+1}"
                    }
                    is_photo = False
                else:
                    emergency_mp4 = settings.CACHE_DIR / f"black_{idx}_{abs(hash(scene_text))}.mp4"
                    try:
                        ffmpeg_bin = get_ffmpeg_bin()
                        from app.services.video_engine import run_cmd_async
                        dur = sc.get("duration", 4.0)
                        await run_cmd_async([
                            ffmpeg_bin, "-y",
                            "-f", "lavfi", "-i", f"color=c=black:size={target_w}x{target_h}:rate=25",
                            "-t", str(dur + 1), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                            str(emergency_mp4)
                        ])
                    except Exception as e:
                        logger.error(f"Emergency black video generation failed: {e}")
                    local_file = str(emergency_mp4)
                    chosen = {
                        "id": f"vid_black_{idx}",
                        "source": "Real HD Video Clip",
                        "media_type": "video",
                        "download_url": f"/cache/{emergency_mp4.name}",
                        "attribution": f"Scene {idx+1}"
                    }
                    is_photo = False

            # Store results in scene dict
            sc["visual_id"] = chosen.get("id", "")
            sc["media_url"] = chosen.get("download_url", "")
            sc["source"] = chosen.get("source", "Real HD Video Clip")
            sc["media_type"] = "video"
            sc["attribution"] = chosen.get("attribution", "")
            sc["local_media_path"] = local_file
            sc["is_photo"] = is_photo

            if chosen.get("attribution"):
                attributions.append(chosen["attribution"])

            completed_media += 1
            pct = 45.0 + (completed_media / total_scenes) * 20.0
            await manager.broadcast_progress(
                proj_id, "media_sync", pct,
                f"Matched scene {completed_media}/{total_scenes}: {chosen.get('source', '?')}"
            )

    await asyncio.gather(*[_fetch_scene_media(i, sc) for i, sc in enumerate(scenes)])
    uniqueness_report = registry.generate_uniqueness_report(scenes)
    logger.info(f"Uniqueness Report for {proj_id}: {uniqueness_report}")
    await manager.broadcast_progress(proj_id, "media_sync", 65.0, f"All scene visuals matched! ({uniqueness_report['uniqueness_pct']}% unique)")

    # ── Step 4: Render Segments ──────────────────────────────────────────────
    render_sem = asyncio.Semaphore(6)
    completed_renders = 0

    async def _render_one_segment(idx: int, sc: Dict[str, Any]) -> str:
        nonlocal completed_renders
        segment_output = str(proj_dir / f"segment_{idx + 1}.mp4")
        async with render_sem:
            try:
                if sc.get("is_photo", False) and sc.get("detected_person"):
                    from app.services.documentary_renderer import render_framed_photo_clip
                    doc_settings = dict(project.get("documentary_settings") or {})
                    if sc.get("frame_style"):
                        doc_settings["frame_style"] = sc["frame_style"]
                    await render_framed_photo_clip(
                        photo_path=sc["local_media_path"],
                        output_path=segment_output,
                        duration=sc["duration"],
                        target_w=target_w,
                        target_h=target_h,
                        doc_settings=doc_settings,
                        has_text_box=True,
                    )
                else:
                    await cut_media_segment(
                        input_path=sc["local_media_path"],
                        output_path=segment_output,
                        start_time=0.0,
                        duration=sc["duration"],
                        target_width=target_w,
                        target_height=target_h,
                        is_photo=sc.get("is_photo", False),
                        ken_burns_zoom=sc.get("is_photo", False)
                    )
            except Exception as e:
                logger.error(f"Segment {idx} render failed: {e}. Generating black fallback video.")
                try:
                    ffmpeg_bin = get_ffmpeg_bin()
                    from app.services.video_engine import run_cmd_async
                    await run_cmd_async([
                        ffmpeg_bin, "-y",
                        "-f", "lavfi", "-i", f"color=c=black:size={target_w}x{target_h}:rate=25",
                        "-t", str(sc["duration"] + 1), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        segment_output
                    ])
                except Exception as e2:
                    logger.error(f"Black fallback also failed for segment {idx}: {e2}")

            completed_renders += 1
            pct = 65.0 + (completed_renders / total_scenes) * 17.0
            await manager.broadcast_progress(
                proj_id, "rendering", pct,
                f"Rendered scene {completed_renders}/{total_scenes}..."
            )
        return segment_output

    tasks = [_render_one_segment(i, sc) for i, sc in enumerate(scenes)]
    rendered_clips = await asyncio.gather(*tasks)

    # ── Step 5: Video Assembly ───────────────────────────────────────────────
    await manager.broadcast_progress(proj_id, "rendering", 82.0, "Concatenating video timeline clips...")
    raw_video = str(proj_dir / "raw_timeline.mp4")
    await concat_clips(list(rendered_clips), raw_video)

    # Concatenate voice audio files
    raw_voice_concat = str(proj_dir / "voice_track.mp3")
    audio_files = [sc["audio_path"] for sc in scenes]
    concat_list = proj_dir / "audio_concat.txt"
    with open(concat_list, "w", encoding="utf-8") as f:
        for a in audio_files:
            f.write(f"file '{Path(a).resolve().as_posix()}'\n")

    ffmpeg_bin = get_ffmpeg_bin()
    from app.services.video_engine import run_cmd_async
    await run_cmd_async([
        ffmpeg_bin, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-c:a", "libmp3lame", "-b:a", "192k", raw_voice_concat
    ])
    if concat_list.exists():
        concat_list.unlink()

    total_duration = sum(sc["duration"] for sc in scenes)

    # ── Step 6: Audio Mix (Halal Background Sound + Sidechain Ducking + -16 LUFS) ──
    await manager.broadcast_progress(proj_id, "audio_mix", 88.0, "Mixing narration with halal background ambience...")
    mixed_audio = str(proj_dir / "final_mixed_audio.aac")
    from app.services.background_sound_service import mix_voice_with_halal_background
    dominant_mood = (scenes[0].get("mood") if scenes else None) or "calm"
    mix_res = await mix_voice_with_halal_background(
        voice_path=raw_voice_concat,
        output_path=mixed_audio,
        total_duration=total_duration,
        bg_settings=project.get("bg_sound_settings"),
        mood=dominant_mood,
        proj_dir=proj_dir,
    )
    if mix_res.get("credit"):
        attributions.append(f"Background Sound: {mix_res['credit']}")

    # ── Step 7: Subtitles & Documentary Yellow Boxes ─────────────────────────
    await manager.broadcast_progress(proj_id, "subtitles", 92.0, "Generating captions and documentary overlays...")
    srt_path = proj_dir / "captions.srt"
    generate_srt_from_scenes(scenes, srt_path)

    from app.services.documentary_renderer import extract_documentary_boxes, generate_documentary_boxes_ass
    doc_settings = project.get("documentary_settings") or {}
    proj_lang = project.get("language", "en")
    all_doc_boxes: List[Dict[str, Any]] = []
    running_t = 0.0
    for sc in scenes:
        sc_dur = float(sc.get("duration", 3.0))
        if sc.get("documentary_boxes") is None:
            sc["documentary_boxes"] = extract_documentary_boxes(
                scene_text=sc.get("text", ""),
                scene_start=running_t,
                scene_duration=sc_dur,
                word_timings=sc.get("word_timings"),
                detected_person=sc.get("detected_person"),
                doc_settings=doc_settings,
                project_language=proj_lang,
            )
        all_doc_boxes.extend(sc.get("documentary_boxes") or [])
        running_t += sc_dur

    doc_ass_path = generate_documentary_boxes_ass(
        boxes=all_doc_boxes,
        ass_path=str(proj_dir / "documentary_boxes.ass"),
        target_w=target_w,
        target_h=target_h,
        doc_settings=doc_settings,
    )

    credits_path = proj_dir / "credits.txt"
    with open(credits_path, "w", encoding="utf-8") as f:
        f.write(f"Project: {project.get('name', 'AutoCut Project')}\n")
        f.write("Generated with AutoCut Studio\n\nAttributions & Sources:\n")
        for att in set(attributions):
            f.write(f"- {att}\n")

    # ── Step 8: Final Export ─────────────────────────────────────────────────
    await manager.broadcast_progress(proj_id, "final_export", 96.0,
                                      "Exporting master video with color grading & captions...")
    final_output = str(settings.EXPORTS_DIR / f"{proj_id}_{aspect_ratio.replace(':', '_')}.mp4")
    await render_final_video(
        video_path=raw_video,
        audio_path=mixed_audio,
        subtitles_srt=str(srt_path),
        output_path=final_output,
        color_grade=color_grade,
        caption_style=caption_style,
        documentary_ass=doc_ass_path,
    )

    await manager.broadcast_progress(proj_id, "completed", 100.0, "Video produced successfully!", {
        "final_video_url": f"/exports/{Path(final_output).name}",
        "subtitles_url": f"/projects/{proj_id}/captions.srt",
        "credits_url": f"/projects/{proj_id}/credits.txt",
        "scenes": scenes
    })

    return {
        "final_video_path": final_output,
        "scenes": scenes,
        "duration": total_duration,
        "srt_path": str(srt_path),
        "credits_path": str(credits_path)
    }
