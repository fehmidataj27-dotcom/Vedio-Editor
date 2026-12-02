import os
import json
import logging
import asyncio
import urllib.parse
from pathlib import Path
from typing import Dict, Any, Optional, List
import httpx
import shutil
from app.config import settings

logger = logging.getLogger("autocut.ai_studio")

import re
# Hugging Face LTX Video Client singleton & concurrency lock
_ltx_client = None
_video_lock = asyncio.Lock()

def get_ltx_client():
    global _ltx_client
    if _ltx_client is None:
        from gradio_client import Client
        try:
            # Anonymous connection has its own separate public quota
            _ltx_client = Client("Lightricks/ltx-video-distilled")
        except Exception:
            token = settings.HUGGINGFACE_API_KEY.strip() or os.getenv("HUGGINGFACE_API_KEY", "")
            _ltx_client = Client("Lightricks/ltx-video-distilled", token=token if token else None)
    return _ltx_client


def prepare_cinematic_video_prompt(raw_text: str) -> str:
    """
    Cleans and converts scene text (English, Urdu script, or Roman Urdu/Hindi)
    into a vivid, highly-specific cinematic moving video prompt.
    """
    clean = raw_text.strip().replace('"', '').replace("'", "")
    clean = re.sub(r'^(Cinematic visual representing:\s*|Cinematic stock b-roll:\s*)', '', clean, flags=re.IGNORECASE)

    # Check for Urdu script translation
    if any('\u0600' <= char <= '\u06FF' for char in clean):
        try:
            from deep_translator import MyMemoryTranslator
            translated = MyMemoryTranslator(source='ur-PK', target='en-GB').translate(clean)
            if translated and len(translated) > 3:
                clean = translated
        except Exception:
            pass

    # Roman Urdu / Hindi common word mappings for precise text-to-video scenes
    ru_map = {
        r"\bsher\b": "wild lion",
        r"\bjangal\b": "lush jungle rainforest",
        r"\bbadshah\b": "majestic king",
        r"\bshikar\b": "hunting prey",
        r"\bpahad\b|\bpahar\b": "majestic snow-capped mountain peaks",
        r"\basman\b": "epic cinematic sky with dramatic clouds",
        r"\bsuraj\b": "golden glowing sun sunset",
        r"\bsamandar\b": "deep ocean waves",
        r"\bdarya\b": "flowing river water",
        r"\bgari\b|\bgaari\b": "modern sports car driving",
        r"\bjahaz\b": "airplane soaring in sky",
        r"\bfauj\b|\bsipahi\b": "military soldiers in combat gear",
        r"\bjang\b": "dramatic battlefield war",
        r"\bsheher\b|\bshahar\b": "modern futuristic neon city",
        r"\bandhera\b|\braat\b": "atmospheric dark midnight scene",
        r"\broshni\b|\bujala\b": "radiant volumetric lighting rays",
        r"\bbarish\b": "dramatic cinematic rain",
        r"\btoofan\b": "intense storm with lightning",
        r"\bret\b|\bsehra\b": "golden desert sand dunes",
        r"\bparinda\b|\buqab\b": "majestic eagle soaring high in sky",
        r"\bghoda\b|\bghora\b": "wild galloping stallion horse",
        r"\bcheetah\b": "fast sprinting cheetah",
        r"\bhathi\b": "giant wild elephant"
    }
    for pattern, rep in ru_map.items():
        clean = re.sub(pattern, rep, clean, flags=re.IGNORECASE)

    ru_stopwords = [r"\bhota hai\b", r"\bkarta hai\b", r"\braha hai\b", r"\brahi hai\b", r"\bhain\b", r"\bhai\b", r"\btha\b", r"\bthi\b", r"\bko\b", r"\bse\b", r"\bpar\b", r"\bmein\b", r"\bme\b"]
    for sw in ru_stopwords:
        clean = re.sub(sw, "", clean, flags=re.IGNORECASE)

    clean = re.sub(r'\s+', ' ', clean).strip()
    return f"Cinematic moving video: {clean[:150]}, 8k resolution, photorealistic, realistic motion, highly detailed"


import time
_hf_quota_exceeded_until = 0.0

async def generate_ai_video_ltx(prompt: str, output_path: Optional[Path] = None) -> Optional[str]:
    """
    Generates genuine AI moving video clip (Text-to-Video) matching the sentence prompt
    using Lightricks LTX-Video on Hugging Face (100% Free with user HF token).
    Uses a semaphore lock to prevent HF concurrency queue drops.
    Fast-tracks remaining scenes if quota is temporarily exhausted.
    """
    global _hf_quota_exceeded_until
    if time.time() < _hf_quota_exceeded_until:
        return None

    full_prompt = prepare_cinematic_video_prompt(prompt)
    clean_p = prompt.strip().replace('"', '').replace("'", "")
    file_id = f"ai_vid_{abs(hash(full_prompt))}"
    if output_path is None:
        output_path = settings.CACHE_DIR / f"{file_id}.mp4"

    if output_path.exists() and output_path.stat().st_size > 15000:
        logger.info(f"AI Video cached: {output_path}")
        return str(output_path)

    logger.info(f"Generating AI Video for prompt: {full_prompt}...")

    def _sync_predict():
        client = get_ltx_client()
        res = client.predict(
            prompt=full_prompt[:250],
            negative_prompt="worst quality, blurry, distorted, jittery, watermark, subtitles, text",
            input_image_filepath=None,
            input_video_filepath=None,
            height_ui=512,
            width_ui=704,
            mode='text-to-video',
            duration_ui=2,
            ui_frames_to_use=9,
            seed_ui=42,
            randomize_seed=True,
            ui_guidance_scale=1.0,
            improve_texture_flag=True,
            api_name='/text_to_video'
        )
        if isinstance(res, (tuple, list)) and len(res) > 0:
            vid = res[0]
            if isinstance(vid, dict) and "video" in vid:
                return vid["video"]
            elif isinstance(vid, str):
                return vid
        return None

    async with _video_lock:
        try:
            loop = asyncio.get_event_loop()
            mp4_tmp = await asyncio.wait_for(
                loop.run_in_executor(None, _sync_predict),
                timeout=35.0
            )
            if mp4_tmp and os.path.exists(mp4_tmp) and os.path.getsize(mp4_tmp) > 10000:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(mp4_tmp, str(output_path))
                logger.info(f"AI Video generated successfully ({os.path.getsize(output_path)} bytes): {output_path}")
                return str(output_path)
        except Exception as e:
            err_msg = str(e)
            if "quota" in err_msg.lower() or "exceeded" in err_msg.lower():
                _hf_quota_exceeded_until = time.time() + 900
                logger.info("HF ZeroGPU daily quota resting. Fast-tracking remaining scenes with high-speed AI canvas!")
            else:
                logger.warning(f"AI Video generation warning for '{clean_p[:40]}': {e}")

    return None


# Rate limiter: Pollinations requires polite throttling
_pollinations_sem = asyncio.Semaphore(1)

async def search_wikimedia_commons_hd(query: str, max_results: int = 4) -> List[Dict[str, Any]]:
    """
    Searches Wikimedia Commons for authentic, high-resolution (1080p/4K) documentary images,
    maps, and historical records matching the exact sentence/topic. 100% Free, NO API key required.
    """
    endpoint = "https://en.wikipedia.org/w/api.php"
    search_params = {
        "action": "query",
        "list": "search",
        "srsearch": query,
        "format": "json",
        "srlimit": max_results
    }
    headers = {"User-Agent": "AutoCutStudio/2.0 (contact@autocut.ai; Educational Research)"}
    results = []

    try:
        async with httpx.AsyncClient(timeout=12.0, follow_redirects=True) as client:
            res = await client.get(endpoint, params=search_params, headers=headers)
            if res.status_code != 200:
                return []
            data = res.json()
            hits = data.get("query", {}).get("search", [])
            if not hits:
                return []

            titles = "|".join([h["title"] for h in hits])
            img_params = {
                "action": "query",
                "titles": titles,
                "prop": "pageimages",
                "format": "json",
                "pithumbsize": 1920
            }
            res2 = await client.get(endpoint, params=img_params, headers=headers)
            if res2.status_code == 200:
                pages = res2.json().get("query", {}).get("pages", {})
                for pid, p in pages.items():
                    thumb = p.get("thumbnail", {}).get("source")
                    if thumb:
                        results.append({
                            "title": p.get("title", "Documentary Image"),
                            "image_url": thumb,
                            "width": p.get("thumbnail", {}).get("width", 1920),
                            "height": p.get("thumbnail", {}).get("height", 1080)
                        })
    except Exception as e:
        logger.warning(f"Wikimedia search warning for '{query}': {e}")

    return results


async def enhance_prompt_with_llm(prompt: str) -> str:
    """Expands short user prompts into rich visual prompts in the style of Seedance 2.0 / Google Veo 3 / Sora."""
    gemini_key = settings.GEMINI_API_KEY.strip()
    if gemini_key:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={gemini_key}"
        user_p = (
            f"You are a visionary cinematographer for Seedance and Veo 3 high-budget documentaries. "
            f"Convert this scene sentence into a stunning, crystal-sharp, hyperrealistic scene prompt. "
            f"Describe lighting, lens (e.g. 35mm anamorphic), photorealistic details, atmosphere, color palette. "
            f"NO cartoon, NO text, NO watermarks, NO music mentions. Max 45 words: '{prompt}'"
        )
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(url, json={"contents": [{"parts": [{"text": user_p}]}]})
                if res.status_code == 200:
                    text = res.json()['candidates'][0]['content']['parts'][0]['text'].strip()
                    return text.replace('"', '').replace('\n', ' ')
        except Exception as e:
            logger.warning(f"Error enhancing prompt with Gemini: {e}")

    # High quality cinematic visual prompt
    clean_p = prompt.strip().replace('"', '').replace("'", "")
    return f"Award-winning cinematic documentary film still of {clean_p}, 8k resolution, photorealistic, IMAX 70mm anamorphic lens, volumetric atmospheric lighting, hyperdetailed textures, masterpiece, ultra-sharp"


async def generate_image_pollinations(prompt: str, aspect_ratio: str = "16:9", seed: Optional[int] = None) -> Optional[str]:
    """
    Generates an image via Pollinations free AI service.
    Returns None if rate limited or payment required.
    """
    if aspect_ratio == "9:16":
        w, h = 720, 1280
    elif aspect_ratio == "1:1":
        w, h = 1024, 1024
    else:
        w, h = 1280, 720

    encoded_prompt = urllib.parse.quote(prompt)
    seed_param = f"&seed={seed}" if seed is not None else ""
    # Test bare endpoint without model=flux to avoid 402 payment errors
    image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={w}&height={h}&nologo=true{seed_param}"

    file_id = f"ai_img_{abs(hash(prompt + str(seed)))}"
    cache_path = settings.CACHE_DIR / f"{file_id}.jpg"

    if cache_path.exists() and cache_path.stat().st_size > 5000:
        return str(cache_path)

    async with _pollinations_sem:
        await asyncio.sleep(1.2)
        try:
            async with httpx.AsyncClient(timeout=25.0, follow_redirects=True) as client:
                resp = await client.get(image_url)
                if resp.status_code == 200 and len(resp.content) > 5000:
                    with open(cache_path, "wb") as f:
                        f.write(resp.content)
                    logger.info(f"Pollinations success: {prompt[:60]}")
                    return str(cache_path)
        except Exception as e:
            logger.warning(f"Pollinations attempt error: {e}")

    return None


async def create_cinematic_fallback_graphic(prompt: str, cache_path: Path, width: int = 1280, height: int = 720) -> str:
    """Generates an atmospheric dark film canvas if all networks fail."""
    from app.services.video_engine import get_ffmpeg_bin
    ffmpeg = get_ffmpeg_bin()

    cmd = [
        ffmpeg, "-y",
        "-f", "lavfi",
        "-i", f"color=c=0x0d1527:s={width}x{height}:d=1",
        "-frames:v", "1",
        str(cache_path)
    ]
    import subprocess
    subprocess.run(cmd, capture_output=True)
    return str(cache_path)
