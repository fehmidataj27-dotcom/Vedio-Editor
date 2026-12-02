import os
import re
import json
import logging
import asyncio
import subprocess
import urllib.parse
from pathlib import Path
from typing import List, Dict, Any, Optional
import httpx
from app.config import settings

logger = logging.getLogger("autocut.stock")

COMMON_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Referer': 'https://pixabay.com/'
}

MIXKIT_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Accept-Language': 'en-US,en;q=0.9',
    'Referer': 'https://mixkit.co/',
    'Origin': 'https://mixkit.co',
}


async def _stream_download_to_file(url: str, dest: Path, timeout: float = 60.0) -> bool:
    """
    Streams a file from URL to disk in chunks — no RAM overflow on large files.
    Returns True on success.
    """
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout, connect=10.0),
            follow_redirects=True,
            headers=COMMON_HEADERS
        ) as client:
            async with client.stream("GET", url) as resp:
                if resp.status_code != 200:
                    logger.warning(f"Stream download got {resp.status_code} for {url}")
                    return False
                total = 0
                with open(dest, "wb") as f:
                    async for chunk in resp.aiter_bytes(65536):  # 64KB chunks
                        f.write(chunk)
                        total += len(chunk)
        logger.info(f"Stream download OK: {dest.name} ({total} bytes)")
        return total > 30000
    except Exception as e:
        logger.warning(f"Stream download error for {url}: {e}")
        return False


async def search_mixkit_videos(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """
    Searches Mixkit.co for 100% free, zero-watermark, genuine HD stock video clips.
    """
    results = []
    clean = re.sub(r'[^a-zA-Z0-9\s]', ' ', query).strip()
    words = [w.lower() for w in clean.split() if len(w) > 3]

    search_terms = []
    if len(words) >= 2:
        search_terms.append(f"{words[0]}-{words[1]}")
    for w in words:
        if w not in search_terms:
            search_terms.append(w)
    if not search_terms:
        search_terms = ["cinematic", "nature"]

    seen_mp4 = set()
    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=MIXKIT_HEADERS) as client:
        for term in search_terms:
            if len(results) >= max_results:
                break
            try:
                search_url = f"https://mixkit.co/free-stock-video/{term}/"
                resp = await client.get(search_url)
                if resp.status_code == 200:
                    mp4_links = re.findall(r'https://assets\.mixkit\.co/videos/[^\s"\'<>]+\.mp4', resp.text)
                    for mp4 in mp4_links:
                        clean_mp4 = mp4.split("?")[0]
                        if clean_mp4 not in seen_mp4:
                            seen_mp4.add(clean_mp4)
                            results.append({
                                "id": f"mixkit_{abs(hash(clean_mp4))}",
                                "source": "Mixkit HD Video (No Watermark)",
                                "media_type": "video",
                                "title": f"Mixkit Footage: {term.replace('-', ' ').title()}",
                                "download_url": clean_mp4,
                                "attribution": f"Mixkit: {term}"
                            })
                            if len(results) >= max_results:
                                break
            except Exception as e:
                logger.debug(f"Mixkit term '{term}' error: {e}")

    logger.info(f"Mixkit search '{query}' returned {len(results)} clean MP4 clips")
    return results


async def search_pixabay_videos(query: str, max_results: int = 8, orientation: str = "horizontal") -> List[Dict[str, Any]]:
    """
    Fetches genuine HD MP4 video clips from Pixabay Official API.
    - orientation='horizontal' ensures ONLY landscape (16:9) clips — NEVER portrait 9:16.
    - Prefers MEDIUM quality (1280x720, ~5MB) over LARGE (1920x1080, ~11MB):
      Medium downloads in ~11s on a typical connection; large can take 45s+ and timeout.
    - Portrait clips are double-filtered: API param + dimension check in API response.
    """
    key = settings.PIXABAY_API_KEY.strip()
    if not key:
        return []

    clean = re.sub(r'[^a-zA-Z0-9\s]', ' ', query).strip()
    words = [w.lower() for w in clean.split() if len(w) > 3]

    # Build search query variants: "word1+word2" then single word
    search_queries = []
    if len(words) >= 2:
        search_queries.append("+".join(words[:2]))
    if words:
        search_queries.append(words[0])
    if not search_queries:
        search_queries.append("documentary")

    results = []
    seen_urls = set()

    # Negative words that represent irrelevant or low-quality stock footage
    GLOBAL_EXCLUDE_TAGS = {
        "beer", "alcohol", "pub", "bar", "beverage", "drink", "cocktail", "liquor",
        "statue", "greek", "roman", "poseidon", "zeus", "sculpture", "monument",
        "meadow", "blooming", "flowers", "tulips", "rose", "garden",
        "campfire", "bonfire", "fireplace", "woodfire",
        "autumn", "foliage", "leaves", "falling leaves",
        "photographer", "camera woman", "photoshoot", "model",
        "source code", "programming", "developer", "software development",
        "shopping center", "mall", "elevator", "supermarket",
        "hornet", "wasp", "insects", "hive", "beekeeping",
        "soap bubble", "bubble bath",
        "cartoon", "template", "intro", "outro", "presentation",
        "kettlebell", "kettlebells", "dumbbell", "workout", "gym", "fitness",
        "green screen", "greenscreen", "chroma key", "chromakey", "green background",
    }

    async with httpx.AsyncClient(timeout=12.0) as client:
        for q in search_queries:
            if len(results) >= max_results:
                break
            try:
                url = (
                    f"https://pixabay.com/api/videos/"
                    f"?key={key}&q={q}&video_type=film&per_page=30&orientation={orientation}"
                )
                resp = await client.get(url)
                if resp.status_code != 200:
                    logger.warning(f"Pixabay API {resp.status_code} for query '{q}'")
                    continue

                data = resp.json()
                for hit in data.get("hits", []):
                    # Check negative tags against hit tags
                    tags_str = (hit.get("tags") or "").lower()
                    hit_tag_words = [t.strip() for t in tags_str.split(",")]
                    # Reject if any excluded tag is explicitly present in clip tags
                    if any(bad in tags_str for bad in GLOBAL_EXCLUDE_TAGS):
                        continue

                    vids = hit.get("videos", {})

                    # ── SIZE PREFERENCE: medium > large > small ──
                    # Medium = 1280x720 ~5MB (fast download)
                    # Large = 1920x1080 ~11MB (too slow)
                    chosen_v = None
                    for size_key in ("medium", "large", "small"):
                        v = vids.get(size_key, {})
                        if not v.get("url"):
                            continue
                        # Reject portrait clips (width < height)
                        w = v.get("width", 1280)
                        h = v.get("height", 720)
                        if w > 0 and h > 0 and w < h:
                            logger.debug(f"Skipping portrait {w}x{h} in '{q}'")
                            continue
                        # Must be minimum 640px wide
                        if w < 640:
                            continue
                        chosen_v = v
                        break

                    if not chosen_v:
                        continue

                    mp4_url = chosen_v.get("url")
                    if mp4_url and mp4_url not in seen_urls:
                        seen_urls.add(mp4_url)
                        tags = hit.get("tags", "Video Clip")
                        results.append({
                            "id": f"pixabay_{hit.get('id', abs(hash(mp4_url)))}",
                            "source": "Pixabay HD Video",
                            "media_type": "video",
                            "title": f"Pixabay Footage: {tags.title()}",
                            "download_url": mp4_url,
                            "clip_width": chosen_v.get("width", 1280),
                            "clip_height": chosen_v.get("height", 720),
                            "clip_size_bytes": chosen_v.get("size", 0),
                            "duration": hit.get("duration", 10),
                            "attribution": f"Pixabay Footage: {tags}"
                        })
                        if len(results) >= max_results:
                            break
            except Exception as e:
                logger.warning(f"Pixabay search error for '{q}': {e}")

    logger.info(f"Pixabay '{query}' -> {len(results)} landscape clips")
    return results


async def search_pexels_videos(query: str, max_results: int = 8, orientation: str = "landscape") -> List[Dict[str, Any]]:
    """Fetches genuine HD MP4 video clips from Pexels API."""
    key = settings.PEXELS_API_KEY.strip()
    if not key:
        return []
    clean = re.sub(r'[^a-zA-Z0-9\s]', ' ', query).strip()
    if not clean:
        return []
    results = []
    seen_urls = set()
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(
                "https://api.pexels.com/videos/search",
                params={"query": clean, "per_page": min(15, max_results * 2), "orientation": orientation},
                headers={"Authorization": key},
            )
            if resp.status_code != 200:
                logger.warning(f"Pexels API {resp.status_code} for '{clean}'")
                return []
            for vid in resp.json().get("videos", []):
                files = vid.get("video_files", [])
                # Prefer HD (1280x720 or 1920x1080), avoid 4K to keep downloads fast
                hd_files = [
                    f for f in files
                    if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 640
                ]
                hd_files.sort(key=lambda f: abs((f.get("width") or 1280) - 1280))
                if not hd_files:
                    continue
                chosen = hd_files[0]
                mp4_url = chosen.get("link")
                if mp4_url and mp4_url not in seen_urls:
                    seen_urls.add(mp4_url)
                    user_name = (vid.get("user") or {}).get("name", "Pexels")
                    results.append({
                        "id": f"pexels_{vid.get('id', abs(hash(mp4_url)))}",
                        "source": "Pexels HD Video",
                        "media_type": "video",
                        "title": f"Pexels: {clean.title()}",
                        "thumbnail": vid.get("image", ""),
                        "download_url": mp4_url,
                        "clip_width": chosen.get("width", 1280),
                        "clip_height": chosen.get("height", 720),
                        "duration": vid.get("duration", 10),
                        "attribution": f"Pexels Video by {user_name}: {clean}",
                    })
                    if len(results) >= max_results:
                        break
    except Exception as e:
        logger.warning(f"Pexels search error for '{clean}': {e}")
    return results


def score_video_candidate(cand: Dict[str, Any], visual_intent: str, negative_keywords: Optional[List[str]] = None) -> float:
    """Scores a video candidate 0-10 based on text relevance, resolution, and duration."""
    score = 5.0
    tags_text = f"{cand.get('title', '')} {cand.get('attribution', '')}".lower()
    intent_words = [w.lower() for w in re.findall(r'[a-zA-Z]{3,}', visual_intent or "")]
    if intent_words:
        matches = sum(1 for w in intent_words if w in tags_text)
        score += min(3.5, (matches / len(intent_words)) * 3.5)
    if negative_keywords:
        for neg in negative_keywords:
            if neg.lower() in tags_text:
                score -= 3.0
    w = cand.get("clip_width", 1280)
    if w >= 1280:
        score += 1.0
    elif w < 720:
        score -= 1.0
    dur = cand.get("duration", 10)
    if 4 <= dur <= 30:
        score += 0.5
    return max(0.0, min(10.0, round(score, 2)))


async def search_documentary_video_clips(query: str, max_results: int = 8, orientation: str = "horizontal") -> List[Dict[str, Any]]:
    """
    Finds real HD MP4 video clips matching the query.
    Priority: Pexels + Pixabay → Mixkit → YouTube B-Roll
    """
    clean = re.sub(r'[^a-zA-Z0-9\s]', ' ', query).strip()
    results = []
    pexels_orient = "portrait" if orientation == "vertical" else ("square" if orientation == "square" else "landscape")

    # 1. Pexels + Pixabay concurrently
    try:
        pex_task = search_pexels_videos(clean, max_results=max_results, orientation=pexels_orient)
        pix_task = search_pixabay_videos(clean, max_results=max_results, orientation=orientation)
        pex_res, pix_res = await asyncio.gather(pex_task, pix_task, return_exceptions=True)
        if isinstance(pex_res, list):
            results.extend(pex_res)
        if isinstance(pix_res, list):
            results.extend(pix_res)
        if results:
            for r in results:
                r["match_score"] = score_video_candidate(r, clean)
            results.sort(key=lambda x: x.get("match_score", 5.0), reverse=True)
            return results[:max_results * 2]
    except Exception as e:
        logger.warning(f"Pexels/Pixabay search failed: {e}")

    # 2. Mixkit
    try:
        mixkit_results = await search_mixkit_videos(clean, max_results=max_results)
        if mixkit_results:
            results.extend(mixkit_results)
            logger.info(f"Mixkit returned {len(mixkit_results)} clips for '{clean}'")
            return results
    except Exception as e:
        logger.warning(f"Mixkit search failed: {e}")

    # 3. YouTube B-Roll via yt-dlp
    if not results:
        try:
            import yt_dlp
            loop = asyncio.get_event_loop()

            def _yt_broll_search():
                broll_list = []
                ydl_opts = {'quiet': True, 'extract_flat': True, 'noplaylist': True}
                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        negatives = (
                            "-music -song -lyrics -album -concert -vevo "
                            "-news -aajtak -ndtv -wion -bollywood "
                            "-cooking -food -gaming -vlog -reaction -unboxing -review "
                            "-disney -movie -trailer -asmr -tiktok -shorts "
                            "-\"green screen\" -watermark"
                        )
                        yt_q = f"ytsearch10:{clean} 4k b roll footage no copyright {negatives}".strip()
                        info = ydl.extract_info(yt_q, download=False)
                        words = [w.lower() for w in clean.split() if len(w) > 3]
                        for e in (info.get("entries") or []):
                            vid_id = e.get("id")
                            title = e.get("title", "Documentary Clip")
                            dur = e.get("duration", 60) or 60
                            tl = title.lower()
                            bad_tags = ["song", "music", "lyrics", "reaction", "vlog",
                                        "green screen", "template", "meme", "shorts",
                                        "unboxing", "review", "trailer", "asmr", "gameplay"]
                            if any(b in tl for b in bad_tags):
                                continue
                            if words and not any(w in tl for w in words):
                                continue
                            broll_list.append({
                                "id": f"broll_{vid_id}",
                                "source": "Documentary Video Footage",
                                "media_type": "video",
                                "title": title,
                                "download_url": f"https://www.youtube.com/watch?v={vid_id}",
                                "duration": float(min(dur, 20)),
                                "attribution": f"Footage: {title}"
                            })
                except Exception as err:
                    logger.warning(f"B-roll search error: {err}")
                return broll_list

            results = await loop.run_in_executor(None, _yt_broll_search)
        except Exception as e:
            logger.warning(f"YouTube B-roll failed: {e}")

    return results


async def search_stock_media(query: str, source: str = "pexels", media_type: str = "videos",
                             orientation: str = None, page: int = 1) -> List[Dict[str, Any]]:
    """Primary stock media gateway."""
    return await search_documentary_video_clips(query, max_results=4)


async def download_and_cache_media(url: str, media_id: str, is_photo: bool = False,
                                   max_clip_sec: float = 15.0) -> str:
    """
    Downloads an MP4 video clip or photo to local cache.

    Key improvements:
    - Uses streaming chunked download (no RAM overflow)
    - 90s timeout for large files
    - Portrait guard: rejects clips where width < height
    - FFmpeg trim at target 1920x1080 (or pad if 720p source)
    - Returns "" on failure so caller can try next candidate
    """
    ext = ".jpg" if is_photo else ".mp4"
    cache_path = settings.CACHE_DIR / f"{media_id}{ext}"

    # Return cached version immediately
    if cache_path.exists() and cache_path.stat().st_size > 10000:
        return str(cache_path)

    from app.services.video_engine import get_ffmpeg_bin, get_media_dimensions
    ffmpeg = get_ffmpeg_bin()

    # ── Branch 0: Direct CDN (Pixabay / Mixkit / Pexels) ────────────────────
    is_direct_cdn = (
        "pixabay.com" in url or
        "cdn.pixabay.com" in url or
        "mixkit.co" in url or
        "assets.mixkit.co" in url or
        "videos.pexels.com" in url
    )
    if is_direct_cdn:
        raw_tmp = cache_path.with_suffix(".raw.mp4")
        try:
            ok = await _stream_download_to_file(url, raw_tmp, timeout=90.0)
            if not ok:
                raw_tmp.unlink(missing_ok=True)
                return ""

            # Portrait guard: reject if width < height
            try:
                raw_w, raw_h = await get_media_dimensions(str(raw_tmp))
                if raw_w > 0 and raw_h > 0 and raw_w < raw_h:
                    logger.warning(f"PORTRAIT CLIP REJECTED: {raw_w}x{raw_h} — {url}")
                    raw_tmp.unlink(missing_ok=True)
                    return ""
            except Exception:
                pass  # Safe to continue if probe fails

            # Trim + scale to 1920x1080, pad black bars if 4:3 or 1:1 source
            trim_cmd = [
                ffmpeg, "-y",
                "-t", str(max_clip_sec),
                "-i", str(raw_tmp),
                "-c:v", "libx264",
                "-crf", "22",
                "-preset", "ultrafast",
                "-pix_fmt", "yuv420p",
                "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black,setsar=1",
                "-an",
                str(cache_path)
            ]
            proc = subprocess.run(trim_cmd, capture_output=True, timeout=60)
            raw_tmp.unlink(missing_ok=True)

            if cache_path.exists() and cache_path.stat().st_size > 10000:
                logger.info(f"CDN download+trim OK: {media_id} ({cache_path.stat().st_size} bytes)")
                return str(cache_path)
            else:
                logger.warning(f"FFmpeg trim failed (code {proc.returncode}) for {media_id}")
                return ""
        except Exception as e:
            logger.warning(f"CDN download failed for {url}: {e}")
            raw_tmp.unlink(missing_ok=True)
            return ""

    # ── Branch 1: YouTube B-Roll via yt-dlp ─────────────────────────────────
    if "youtube.com" in url or "youtu.be" in url:
        try:
            import yt_dlp
            loop = asyncio.get_event_loop()
            raw_tmp = cache_path.with_suffix(".tmp.mp4")
            clip_dur = min(max_clip_sec + 3.0, 15.0)
            ydl_opts = {
                'format': 'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=720]+bestaudio/best[height<=720]/best',
                'outtmpl': str(raw_tmp),
                'quiet': True,
                'noplaylist': True,
                'overwrites': True,
                'download_ranges': yt_dlp.utils.download_range_func(None, [(0, int(clip_dur))]),
                'force_keyframes_at_cuts': False,
                'socket_timeout': 20,
                'retries': 2,
            }

            def _dl():
                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        ydl.download([url])
                except Exception as ex:
                    logger.error(f"yt-dlp error: {ex}")

            await loop.run_in_executor(None, _dl)

            if raw_tmp.exists() and raw_tmp.stat().st_size > 10000:
                trim_cmd = [
                    ffmpeg, "-y",
                    "-ss", "3.0",
                    "-t", str(max_clip_sec),
                    "-i", str(raw_tmp),
                    "-c:v", "libx264",
                    "-crf", "22",
                    "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p",
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black,setsar=1",
                    "-an",
                    str(cache_path)
                ]
                subprocess.run(trim_cmd, capture_output=True, timeout=30)
                raw_tmp.unlink(missing_ok=True)
        except Exception as e:
            logger.error(f"YouTube download error for {url}: {e}")

        return str(cache_path) if cache_path.exists() and cache_path.stat().st_size > 10000 else ""

    # ── Branch 2: Generic HTTP download (Wikimedia, photos, etc.) ───────────
    try:
        req_headers = dict(COMMON_HEADERS)
        if "wikimedia.org" in url or "wikipedia.org" in url:
            req_headers["User-Agent"] = "AutoCutStudio/2.0 (educational research)"
        ok = await _stream_download_to_file(url, cache_path, timeout=35.0)
        if ok:
            logger.info(f"Generic download OK: {media_id}")
            return str(cache_path)
    except Exception as e:
        logger.warning(f"Generic download failed for {url}: {e}")

    return ""
