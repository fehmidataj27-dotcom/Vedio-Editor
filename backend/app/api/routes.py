import os
import json
import uuid
import logging
from pathlib import Path
from typing import List, Dict, Any
from fastapi import APIRouter, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from app.config import settings
from app.db import get_connection
from app.models.schemas import (
    ProjectCreate, ProjectUpdate, StockSearchQuery, AIGenerateRequest, ExportRequest
)
from app.services.ws_manager import manager
from app.services.script_analyzer import analyze_script_with_gemini
from app.services.tts_service import get_available_voices, synthesize_scene_audio
from app.services.stock_service import search_stock_media, download_and_cache_media
from app.services.ai_service import enhance_prompt_with_llm, generate_image_pollinations
from app.services.auto_workflow import build_auto_project
from app.services.video_engine import get_media_duration, get_target_resolution, cut_media_segment, concat_clips, render_final_video

router = APIRouter()
logger = logging.getLogger("autocut.api")

@router.websocket("/ws/{project_id}")
async def websocket_endpoint(websocket: WebSocket, project_id: str):
    await manager.connect(project_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(project_id, websocket)

@router.get("/projects")
async def list_projects():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects ORDER BY updated_at DESC")
    rows = cursor.fetchall()
    conn.close()
    projects = []
    for r in rows:
        d = dict(r)
        d["scenes"] = json.loads(d.get("scenes") or "[]")
        d["timeline"] = json.loads(d.get("timeline") or "[]")
        projects.append(d)
    return projects

@router.post("/projects")
async def create_project(data: ProjectCreate):
    proj_id = str(uuid.uuid4())[:8]
    conn = get_connection()
    cursor = conn.cursor()
    
    # Auto-analyze script into initial scenes immediately upon creation
    initial_scenes = []
    if data.script and data.script.strip():
        try:
            initial_scenes = await analyze_script_with_gemini(data.script)
        except Exception as err:
            logger.warning(f"Initial script analysis failed, falling back to empty scenes: {err}")

    cursor.execute("""
        INSERT INTO projects (id, name, aspect_ratio, media_type, working_mode, voice, caption_style, music, transition_style, color_grade, script, scenes, timeline)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        proj_id, data.name, data.aspect_ratio, data.media_type, data.working_mode,
        data.voice, data.caption_style, data.music, data.transition_style, data.color_grade,
        data.script, json.dumps(initial_scenes), "[]"
    ))
    conn.commit()
    conn.close()
    
    # Fetch full created project object with parsed scenes
    full_proj = await get_project(proj_id)
    return full_proj

@router.get("/projects/{project_id}")
async def get_project(project_id: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")
    d = dict(row)
    d["scenes"] = json.loads(d.get("scenes") or "[]")
    d["timeline"] = json.loads(d.get("timeline") or "[]")
    return d

@router.put("/projects/{project_id}")
async def update_project(project_id: str, data: ProjectUpdate):
    conn = get_connection()
    cursor = conn.cursor()
    fields = []
    values = []
    for k, v in data.dict(exclude_unset=True).items():
        if k in ["scenes", "timeline"]:
            fields.append(f"{k} = ?")
            values.append(json.dumps([item.dict() if hasattr(item, "dict") else item for item in v]))
        else:
            fields.append(f"{k} = ?")
            values.append(v)
    if fields:
        values.append(project_id)
        cursor.execute(f"UPDATE projects SET {', '.join(fields)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?", values)
        conn.commit()
    conn.close()
    return {"message": "Project updated"}

@router.post("/projects/{project_id}/analyze")
async def analyze_project_script(project_id: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT script FROM projects WHERE id = ?", (project_id,))
    row = cursor.fetchone()
    if not row or not row["script"]:
        conn.close()
        raise HTTPException(status_code=400, detail="No script provided for this project")
    
    scenes = await analyze_script_with_gemini(row["script"])
    cursor.execute("UPDATE projects SET scenes = ? WHERE id = ?", (json.dumps(scenes), project_id))
    conn.commit()
    conn.close()
    return {"scenes": scenes}

@router.post("/projects/{project_id}/generate-auto")
async def start_auto_generation(project_id: str, background_tasks: BackgroundTasks):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")

    proj_dict = dict(row)
    
    async def run_pipeline():
        try:
            res = await build_auto_project(proj_dict)
            c = get_connection()
            cur = c.cursor()
            cur.execute("UPDATE projects SET scenes = ? WHERE id = ?", (json.dumps(res["scenes"]), project_id))
            c.commit()
            c.close()
        except Exception as e:
            import traceback
            logger.error(f"Auto generation failed: {e}\n{traceback.format_exc()}")
            await manager.broadcast_progress(project_id, "error", 0.0, f"Error: {str(e)}")

    background_tasks.add_task(run_pipeline)
    return {"status": "started", "message": "AutoCut Studio workflow started"}

@router.get("/voices")
async def list_voices():
    return await get_available_voices()

@router.post("/voices/preview")
async def preview_voice_sample(payload: Dict[str, Any]):
    voice_id = str(payload.get("voice_id", "en-US-ChristopherNeural"))
    sample_text = str(payload.get("text", "This is how your video voiceover will sound with AutoCut Studio."))[:400]
    model_id = str(payload.get("model_id", "eleven_multilingual_v2"))
    speed = float(payload.get("speed", 1.0))
    stability = float(payload.get("stability", 0.5))
    similarity = float(payload.get("similarity", 0.75))
    style = float(payload.get("style", 0.0))

    import hashlib
    h = hashlib.sha256(f"{voice_id}|{sample_text}|{model_id}|{speed:.2f}|{stability:.2f}".encode()).hexdigest()[:16]
    sample_path = settings.CACHE_DIR / f"voice_preview_{h}.mp3"
    if not sample_path.exists():
        from app.services.tts_service import synthesize_scene_audio
        await synthesize_scene_audio(
            sample_text, voice_id, sample_path,
            model_id=model_id, stability=stability,
            similarity=similarity, style=style, speed=speed,
        )
    return {"url": f"/cache/{sample_path.name}"}


@router.get("/elevenlabs/status")
async def elevenlabs_status():
    from app.services.tts_service import get_elevenlabs_subscription, ELEVENLABS_MODELS
    sub = await get_elevenlabs_subscription()
    sub["models"] = ELEVENLABS_MODELS
    return sub


@router.post("/elevenlabs/add-voice")
async def elevenlabs_add_voice(payload: Dict[str, str]):
    voice_id = (payload.get("voice_id") or "").strip()
    custom_name = (payload.get("name") or "").strip()
    if not voice_id:
        raise HTTPException(status_code=400, detail="voice_id is required")
    try:
        from app.services.tts_service import fetch_elevenlabs_voice_by_id
        v = await fetch_elevenlabs_voice_by_id(voice_id)
        if custom_name:
            v["name"] = custom_name
        return v
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/voices/estimate")
async def estimate_voice_cost(payload: Dict[str, Any]):
    script = str(payload.get("script") or "")
    import re
    clean = re.sub(r'\[[^\]]+\]\s*:\s*', '', script).strip()
    chars = len(clean)
    words = len(clean.split()) if clean else 0
    return {"characters": chars, "words": words, "estimated_credits": chars}


@router.post("/people/search")
async def search_person_photos_endpoint(payload: Dict[str, Any]):
    name = str(payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="name is required")
    from app.services.person_photo_service import fetch_person_photos
    candidates = await fetch_person_photos(name, max_candidates=5)
    return {"name": name, "candidates": candidates}


@router.post("/projects/{project_id}/regenerate-voice")
async def regenerate_project_voice(project_id: str, payload: Dict[str, Any]):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Project not found")

    proj = dict(row)
    scenes = json.loads(proj.get("scenes") or "[]")
    voice_id = str(payload.get("voice_id") or proj.get("voice") or "en-US-ChristopherNeural")
    model_id = str(payload.get("model_id") or "eleven_multilingual_v2")
    speed = float(payload.get("speed", 1.0))
    stability = float(payload.get("stability", 0.5))
    similarity = float(payload.get("similarity", 0.75))
    style = float(payload.get("style", 0.0))
    chunk_indices = payload.get("chunk_indices")  # None = all chunks

    proj_dir = settings.PROJECTS_DIR / project_id
    proj_dir.mkdir(parents=True, exist_ok=True)
    from app.services.tts_service import synthesize_scene_audio
    from app.services.video_engine import get_media_duration

    target_indices = set(chunk_indices) if isinstance(chunk_indices, list) else set(range(len(scenes)))
    sem = asyncio.Semaphore(5)

    async def _regen_one(idx: int):
        if idx not in target_indices or idx >= len(scenes):
            return
        sc = scenes[idx]
        audio_file = proj_dir / f"scene_{idx + 1}_audio.mp3"
        # Keep old version for undo/A-B
        if audio_file.exists():
            backup = proj_dir / f"scene_{idx + 1}_audio.prev.mp3"
            import shutil
            shutil.copyfile(audio_file, backup)
        sc_voice = sc.get("voice_id") or voice_id
        sc_speed = float(sc.get("speed") or speed)
        prev_txt = scenes[idx - 1]["text"] if idx > 0 else None
        next_txt = scenes[idx + 1]["text"] if idx + 1 < len(scenes) else None
        async with sem:
            await synthesize_scene_audio(
                sc["text"], sc_voice, audio_file,
                model_id=model_id, stability=stability,
                similarity=similarity, style=style, speed=sc_speed,
                previous_text=prev_txt, next_text=next_txt,
            )
        dur = await get_media_duration(str(audio_file))
        sc["audio_path"] = str(audio_file)
        sc["audio_duration"] = dur
        sc["duration"] = dur
        sc["sync_status"] = "matched"

    await asyncio.gather(*[_regen_one(i) for i in range(len(scenes))])
    cursor.execute("UPDATE projects SET scenes = ?, voice = ? WHERE id = ?", (json.dumps(scenes), voice_id, project_id))
    conn.commit()
    conn.close()
    return {"status": "ok", "scenes": scenes}

@router.post("/stock/search")
async def search_stock(query: StockSearchQuery):
    items = await search_stock_media(
        query=query.query,
        source=query.source,
        media_type=query.media_type,
        orientation=query.orientation,
        page=query.page
    )
    return {"results": items}

@router.post("/ai/enhance-prompt")
async def enhance_prompt(payload: Dict[str, str]):
    text = payload.get("prompt", "")
    enhanced = await enhance_prompt_with_llm(text)
    return {"enhanced": enhanced}

@router.post("/ai/generate")
async def ai_generate(req: AIGenerateRequest):
    if req.type == "image":
        local_path = await generate_image_pollinations(
            prompt=req.prompt,
            aspect_ratio=req.aspect_ratio,
            seed=req.seed
        )
        return {
            "media_type": "photo",
            "url": f"/cache/{Path(local_path).name}",
            "local_path": local_path,
            "prompt": req.prompt
        }
    else:
        # Mock AI video generation using video stock fallback for free zero-cost preview
        return {
            "media_type": "video",
            "url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4",
            "prompt": req.prompt
        }

@router.get("/settings")
async def get_settings():
    return {
        "GEMINI_API_KEY": bool(settings.GEMINI_API_KEY),
        "ELEVENLABS_API_KEY": bool(settings.ELEVENLABS_API_KEY),
        "PEXELS_API_KEY": bool(settings.PEXELS_API_KEY),
        "PIXABAY_API_KEY": bool(settings.PIXABAY_API_KEY),
        "YOUTUBE_API_KEY": bool(settings.YOUTUBE_API_KEY),
        "FAL_KEY": bool(settings.FAL_KEY),
        "DEFAULT_CLIP_DURATION": settings.DEFAULT_CLIP_DURATION,
        "USE_GPU": settings.USE_GPU,
        "AI_IMAGE_PROVIDER": settings.AI_IMAGE_PROVIDER,
        "AI_VIDEO_PROVIDER": settings.AI_VIDEO_PROVIDER,
        "FFMPEG_PATH": settings.FFMPEG_PATH,
    }

@router.post("/settings")
async def save_settings(new_settings: Dict[str, Any]):
    env_lines = []
    env_file = settings.BACKEND_DIR / ".env"
    
    current = {}
    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    current[k.strip()] = v.strip()

    for k, v in new_settings.items():
        if v is not None:
            current[k] = str(v)

    with open(env_file, "w", encoding="utf-8") as f:
        for k, v in current.items():
            f.write(f"{k}={v}\n")

    settings.reload()
    return {"message": "Settings saved successfully"}

@router.post("/projects/{project_id}/export")
async def export_project(project_id: str, req: ExportRequest):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")

    proj = dict(row)
    scenes = json.loads(proj.get("scenes") or "[]")
    if not scenes:
        raise HTTPException(status_code=400, detail="Project has no scenes to export")

    exports = []
    for ratio in req.aspect_ratios:
        proj_copy = dict(proj)
        proj_copy["aspect_ratio"] = ratio
        res = await build_auto_project(proj_copy)
        exports.append({
            "aspect_ratio": ratio,
            "video_url": f"/exports/{Path(res['final_video_path']).name}",
            "filename": Path(res['final_video_path']).name
        })

    return {
        "status": "success",
        "exports": exports,
        "captions_url": f"/projects/{project_id}/captions.srt",
        "credits_url": f"/projects/{project_id}/credits.txt"
    }

@router.post("/projects/{project_id}/scenes/{scene_index}/regenerate-audio")
async def regenerate_scene_audio(project_id: str, scene_index: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Project not found")

    scenes = json.loads(row["scenes"] or "[]")
    if scene_index >= len(scenes):
        conn.close()
        raise HTTPException(status_code=400, detail="Invalid scene index")

    sc = scenes[scene_index]
    proj_dir = settings.PROJECTS_DIR / project_id
    audio_file = proj_dir / f"scene_{scene_index + 1}_audio.mp3"
    await synthesize_scene_audio(sc["text"], row["voice"] or "en-US-ChristopherNeural", audio_file)

    dur = await get_media_duration(str(audio_file))
    sc["audio_path"] = str(audio_file)
    sc["audio_duration"] = dur
    sc["duration"] = dur
    sc["sync_status"] = "matched"
    scenes[scene_index] = sc

    cursor.execute("UPDATE projects SET scenes = ? WHERE id = ?", (json.dumps(scenes), project_id))
    conn.commit()
    conn.close()

    return {"scene": sc, "scenes": scenes}


# ── HALAL BACKGROUND SOUND ENDPOINTS ─────────────────────────────────────────

@router.get("/bg-sounds")
async def list_bg_sounds():
    try:
        from app.services.background_sound_service import load_library
        return {"tracks": load_library()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/bg-sounds/{track_id}/halal-check")
async def update_bg_sound_halal(track_id: str, payload: dict):
    try:
        from app.services.background_sound_service import set_track_halal_status
        halal_ok = bool(payload.get("halal_ok", False))
        updated = set_track_halal_status(track_id, halal_ok)
        if not updated:
            raise HTTPException(status_code=404, detail="Track not found")
        return {"track": updated}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/projects/{project_id}/scenes/{scene_index}/auto-fill")
async def auto_fill_scene(project_id: str, scene_index: int):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Project not found")

    scenes = json.loads(row["scenes"] or "[]")
    if scene_index >= len(scenes):
        conn.close()
        raise HTTPException(status_code=400, detail="Invalid scene index")

    sc = scenes[scene_index]
    scene_text = sc.get("text", "")
    
    # 1. Extract smart search query using the script's global theme
    keywords = sc.get("keywords") or []
    full_script = row.get("script", "")
    
    from app.services.script_analyzer import detect_global_script_context, extract_smart_keywords, get_pool_queries
    global_theme = detect_global_script_context(full_script) if full_script else "generic"
    
    # Regenerate fresh proven keywords for this scene using the theme
    fresh_kw = extract_smart_keywords(scene_text, global_theme=global_theme)
    if fresh_kw:
        keywords = fresh_kw
        sc["keywords"] = fresh_kw

    # Build search candidate list: fresh keywords + rotated theme pool for variety
    pool = get_pool_queries(global_theme)
    search_candidates = list(keywords)
    pool_rotated = pool[scene_index % len(pool):] + pool[:scene_index % len(pool)]
    for pq in pool_rotated:
        if pq not in search_candidates:
            search_candidates.append(pq)

    # Find a new unique clip — try each candidate until we get something different
    from app.services.stock_service import search_documentary_video_clips, download_and_cache_media
    chosen = None
    cur_url = sc.get("media_url", "")
    all_used_urls = {s.get("media_url") for s in scenes if s.get("media_url")}

    for query in search_candidates:
        if chosen:
            break
        items = await search_documentary_video_clips(query, max_results=10)
        for cand in items:
            cand_url = cand.get("download_url", "")
            if cand_url and cand_url != cur_url and cand_url not in all_used_urls:
                chosen = cand
                break
        if not chosen and items:
            for cand in items:
                cand_url = cand.get("download_url", "")
                if cand_url and cand_url != cur_url:
                    chosen = cand
                    break

    if chosen:
        d_url = chosen["download_url"]
        sc["media_url"] = d_url
        sc["thumbnail"] = chosen.get("thumbnail") or chosen.get("download_url")
        sc["source"] = chosen.get("source", "Real HD Video Clip")
        sc["attribution"] = chosen.get("attribution", f"Footage: {query}")
        sc["is_photo"] = False
        
        # Download, trim and prepare segment immediately
        try:
            local_clip = await download_and_cache_media(
                d_url, f"clip_{scene_index}_{abs(hash(d_url))}",
                is_photo=False, max_clip_sec=sc.get("duration", 4.0) + 3.0
            )
            sc["local_media_path"] = local_clip

            # Fast render individual segment immediately so user sees it right away
            proj_dir = settings.PROJECTS_DIR / project_id
            seg_out = str(proj_dir / f"segment_{scene_index + 1}.mp4")
            target_w, target_h = get_target_resolution(row["aspect_ratio"] or "16:9", "1080p")
            await cut_media_segment(
                input_path=local_clip,
                output_path=seg_out,
                start_time=0.0,
                duration=sc.get("duration", 4.0),
                target_width=target_w,
                target_height=target_h,
                is_photo=False,
                ken_burns_zoom=False
            )
            logger.info(f"Regenerated and cut segment {scene_index + 1}: {seg_out}")

            # Re-assemble the master final video so the video player immediately shows the changed scene!
            all_segments = []
            for s_i in range(len(scenes)):
                s_path = proj_dir / f"segment_{s_i + 1}.mp4"
                if s_path.exists():
                    all_segments.append(str(s_path))
            
            if len(all_segments) == len(scenes):
                raw_video = str(proj_dir / "raw_timeline.mp4")
                await concat_clips(all_segments, raw_video)
                
                mixed_audio = str(proj_dir / "final_mixed_audio.mp3")
                srt_path = str(proj_dir / "captions.srt")
                final_out = str(settings.EXPORTS_DIR / f"{project_id}_{row['aspect_ratio'].replace(':', '_')}.mp4")
                
                await render_final_video(
                    video_path=raw_video,
                    audio_path=mixed_audio,
                    subtitles_srt=srt_path if Path(srt_path).exists() else None,
                    output_path=final_out,
                    color_grade="cinematic",
                    caption_style="tiktok_highlight"
                )
                logger.info(f"Master video re-assembled successfully after regenerating scene {scene_index + 1}")
        except Exception as e:
            logger.warning(f"Failed caching/reassembling clip on auto-fill: {e}")

    scenes[scene_index] = sc

    cursor.execute("UPDATE projects SET scenes = ? WHERE id = ?", (json.dumps(scenes), project_id))
    conn.commit()
    conn.close()

    return {"scene": sc, "scenes": scenes}


# ── HALAL BACKGROUND SOUND ENDPOINTS ─────────────────────────────────────────

@router.get("/bg-sounds")
async def list_bg_sounds():
    try:
        from app.services.background_sound_service import load_library
        return {"tracks": load_library()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/bg-sounds/{track_id}/halal-check")
async def update_bg_sound_halal(track_id: str, payload: dict):
    try:
        from app.services.background_sound_service import set_track_halal_status
        halal_ok = bool(payload.get("halal_ok", False))
        updated = set_track_halal_status(track_id, halal_ok)
        if not updated:
            raise HTTPException(status_code=404, detail="Track not found")
        return {"track": updated}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
