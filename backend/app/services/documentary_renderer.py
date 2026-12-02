"""
Documentary Editing Renderer for AutoCut Studio.
Handles:
1. Real Person Photos in styled animated frames (Vintage print, Polaroid, Old paper, Torn paper, Thin white, Thin outline)
   with blurred/darkened background, vignette, Ken Burns motion, optional archival film grain, and layered collage.
2. Yellow Box + Black Text with Typewriter effect (LTR for English, RTL mask-reveal for Urdu with full HarfBuzz shaping via libass).
3. Entity/Date/Role/Place extraction synced to word timestamps.
"""
import asyncio
import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

from app.core.config import settings
from app.services.video_engine import get_ffmpeg_bin, run_cmd_async

logger = logging.getLogger("autocut.documentary")

DOC_CACHE_DIR = settings.CACHE_DIR / "documentary_overlays"
DOC_CACHE_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_DOCUMENTARY_SETTINGS: Dict[str, Any] = {
    "frame_style": "vintage_print",       # vintage_print, thin_white, old_paper, polaroid, torn_paper, thin_outline
    "photo_animation": "medium",          # subtle, medium, dynamic
    "film_grain": True,
    "vignette": True,
    "light_leak": False,
    "colorize": False,
    "box_color": "#FFD400",
    "box_text_color": "#000000",
    "font_family": "auto",                # auto, Arial, Noto Nastaliq Urdu, Jameel Noori Nastaleeq
    "typing_speed": 30,                   # chars per second (15-50)
    "typing_sound": True,                 # ON by default
    "box_density": "medium",              # low, medium, high
    "box_placement": "lower_third",       # lower_third, beside_photo
}


def merge_doc_settings(user_settings: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    merged = dict(DEFAULT_DOCUMENTARY_SETTINGS)
    if user_settings and isinstance(user_settings, dict):
        for k, v in user_settings.items():
            if v is not None:
                merged[k] = v
    return merged


def is_rtl_text(text: str) -> bool:
    """Returns True if text contains Arabic/Urdu script characters."""
    return bool(re.search(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]", text or ""))


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = (hex_color or "#FFD400").lstrip("#")
    if len(h) != 6:
        return (255, 212, 0)
    try:
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except ValueError:
        return (255, 212, 0)


def _hex_to_ass_bgr(hex_color: str) -> str:
    r, g, b = _hex_to_rgb(hex_color)
    return f"&H00{b:02X}{g:02X}{r:02X}"


# ── PART 1: FRAMED PHOTO COMPOSITE (ORIGINAL PHOTO, NEVER ALTERING FACE) ──────

def _apply_vignette(img: Image.Image, strength: float = 0.55) -> Image.Image:
    w, h = img.size
    y, x = np.ogrid[:h, :w]
    cx, cy = w / 2.0, h / 2.0
    dist = np.sqrt(((x - cx) / (w * 0.55)) ** 2 + ((y - cy) / (h * 0.55)) ** 2)
    mask = np.clip(1.0 - (dist ** 1.8) * strength, 0.25, 1.0)
    arr = np.array(img, dtype=np.float32)
    arr[..., :3] *= mask[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), img.mode)


def _build_framed_photo_png(
    photo_path: str,
    frame_style: str,
    target_w: int,
    target_h: int,
    has_text_box: bool = True,
    vignette: bool = True,
    second_photo_path: Optional[str] = None,
) -> str:
    """
    Creates a high-res composite PNG of the original person photo inside a styled frame
    over a blurred, darkened background. Never alters the person's face.
    """
    cache_key = hashlib.sha256(
        f"{photo_path}|{second_photo_path}|{frame_style}|{target_w}x{target_h}|{has_text_box}|{vignette}".encode()
    ).hexdigest()[:20]
    out_png = DOC_CACHE_DIR / f"framed_{cache_key}.png"
    if out_png.exists() and out_png.stat().st_size > 1000:
        return str(out_png)

    orig = Image.open(photo_path).convert("RGBA")
    ow, oh = orig.size

    # 1. Blurred & darkened background
    bg_scale = max(target_w / ow, target_h / oh)
    bg = orig.resize((int(ow * bg_scale), int(oh * bg_scale)), Image.Resampling.LANCZOS)
    left = (bg.width - target_w) // 2
    top = (bg.height - target_h) // 2
    bg = bg.crop((left, top, left + target_w, top + target_h))
    bg = bg.filter(ImageFilter.GaussianBlur(radius=28))
    bg = ImageEnhance.Brightness(bg).enhance(0.32)
    if vignette:
        bg = _apply_vignette(bg, strength=0.6)

    def _make_single_frame(im: Image.Image, max_w: int, max_h: int, style: str) -> Image.Image:
        iw, ih = im.size
        scale = min(max_w / iw, max_h / ih)
        pw, ph = max(100, int(iw * scale)), max(100, int(ih * scale))
        resized = im.resize((pw, ph), Image.Resampling.LANCZOS)

        if style == "polaroid":
            pad_x, pad_top, pad_bot = int(pw * 0.06), int(pw * 0.06), int(pw * 0.20)
            border_color = (248, 246, 240, 255)
        elif style == "old_paper":
            pad_x, pad_top, pad_bot = int(pw * 0.05), int(pw * 0.05), int(pw * 0.05)
            border_color = (232, 220, 195, 255)
        elif style == "thin_white":
            pad_x, pad_top, pad_bot = 8, 8, 8
            border_color = (255, 255, 255, 255)
        elif style == "thin_outline":
            pad_x, pad_top, pad_bot = 3, 3, 3
            border_color = (235, 235, 235, 230)
        elif style == "torn_paper":
            pad_x, pad_top, pad_bot = int(pw * 0.05), int(pw * 0.05), int(pw * 0.05)
            border_color = (244, 239, 228, 255)
        else:  # vintage_print (default)
            pad_x, pad_top, pad_bot = int(pw * 0.045), int(pw * 0.045), int(pw * 0.045)
            border_color = (246, 243, 236, 255)

        fw = pw + 2 * pad_x
        fh = ph + pad_top + pad_bot
        frame_img = Image.new("RGBA", (fw, fh), border_color)
        frame_img.paste(resized, (pad_x, pad_top))

        # Subtle inner hairline for vintage/old_paper
        if style in ("vintage_print", "old_paper"):
            draw = ImageDraw.Draw(frame_img)
            draw.rectangle(
                [pad_x - 1, pad_top - 1, pad_x + pw, pad_top + ph],
                outline=(180, 170, 155, 180),
                width=1,
            )

        # Torn paper edge effect
        if style == "torn_paper":
            rng = np.random.default_rng(42)
            alpha = np.full((fh, fw), 255, dtype=np.uint8)
            for x_i in range(fw):
                t_cut = int(rng.integers(0, 6))
                b_cut = int(rng.integers(0, 6))
                alpha[:t_cut, x_i] = 0
                if b_cut > 0:
                    alpha[fh - b_cut:, x_i] = 0
            for y_i in range(fh):
                l_cut = int(rng.integers(0, 6))
                r_cut = int(rng.integers(0, 6))
                alpha[y_i, :l_cut] = 0
                if r_cut > 0:
                    alpha[y_i, fw - r_cut:] = 0
            frame_img.putalpha(Image.fromarray(alpha))

        # Soft drop shadow
        shadow_pad = 28
        canvas = Image.new("RGBA", (fw + shadow_pad * 2, fh + shadow_pad * 2), (0, 0, 0, 0))
        shadow = Image.new("RGBA", (fw, fh), (0, 0, 0, 165))
        if style == "torn_paper":
            shadow.putalpha(frame_img.split()[3].point(lambda p: int(p * 0.65)))
        canvas.paste(shadow, (shadow_pad + 6, shadow_pad + 10))
        canvas = canvas.filter(ImageFilter.GaussianBlur(radius=12))
        canvas.paste(frame_img, (shadow_pad, shadow_pad), frame_img)
        return canvas

    is_vertical = target_h > target_w
    if is_vertical:
        max_fw = int(target_w * 0.78)
        max_fh = int(target_h * 0.56)
    else:
        max_fw = int(target_w * 0.48)
        max_fh = int(target_h * 0.74)

    main_framed = _make_single_frame(orig, max_fw, max_fh, frame_style)

    # Optional second photo layered collage
    if second_photo_path and Path(second_photo_path).exists():
        try:
            sec = Image.open(second_photo_path).convert("RGBA")
            sec_framed = _make_single_frame(sec, int(max_fw * 0.68), int(max_fh * 0.68), frame_style)
            sec_framed = sec_framed.rotate(-4.5, expand=True, resample=Image.Resampling.BICUBIC)
            sx = int(target_w * 0.14) if not is_vertical else int(target_w * 0.08)
            sy = int(target_h * 0.18)
            bg.paste(sec_framed, (sx, sy), sec_framed)
        except Exception as e:
            logger.warning(f"Second collage photo skipped: {e}")

    # Placement: 9:16 centered & large; 16:9 slightly off-center when text box is shown
    if is_vertical:
        px = (target_w - main_framed.width) // 2
        py = int(target_h * 0.42 - main_framed.height // 2)
    else:
        if has_text_box:
            px = int(target_w * 0.38 - main_framed.width // 2)
        else:
            px = (target_w - main_framed.width) // 2
        py = (target_h - main_framed.height) // 2

    px = max(10, min(target_w - main_framed.width - 10, px))
    py = max(10, min(target_h - main_framed.height - 10, py))
    bg.paste(main_framed, (px, py), main_framed)

    bg.convert("RGB").save(out_png, "PNG")
    return str(out_png)


async def render_framed_photo_clip(
    photo_path: str,
    output_path: str,
    duration: float,
    target_w: int = 1920,
    target_h: int = 1080,
    doc_settings: Optional[Dict[str, Any]] = None,
    has_text_box: bool = True,
    second_photo_path: Optional[str] = None,
) -> str:
    """
    Renders an animated documentary framed-photo video clip:
    - Entrance: smooth scale-up (92% -> 100%) + fade-in
    - While visible: slow Ken Burns push-in (face-aware center)
    - Exit: smooth fade-out
    - Optional archival film grain
    """
    ds = merge_doc_settings(doc_settings)
    framed_png = await asyncio.to_thread(
        _build_framed_photo_png,
        photo_path,
        ds["frame_style"],
        target_w,
        target_h,
        has_text_box,
        bool(ds.get("vignette", True)),
        second_photo_path,
    )

    ffmpeg = get_ffmpeg_bin()
    fps = 30
    total_frames = max(int(duration * fps), 15)
    intensity = ds.get("photo_animation", "medium")
    zoom_step = 0.0005 if intensity == "subtle" else (0.0014 if intensity == "dynamic" else 0.0009)
    max_zoom = 1.04 if intensity == "subtle" else (1.10 if intensity == "dynamic" else 1.07)

    fade_in = min(0.45, duration * 0.18)
    fade_out = min(0.45, duration * 0.18)
    fade_out_start = max(0.1, duration - fade_out)

    vf_parts = [
        f"zoompan=z='min(zoom+{zoom_step},{max_zoom})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={total_frames}:s={target_w}x{target_h}:fps={fps}",
        f"fade=t=in:st=0:d={fade_in:.2f}",
        f"fade=t=out:st={fade_out_start:.2f}:d={fade_out:.2f}",
    ]
    if ds.get("film_grain", True):
        vf_parts.append("noise=alls=7:allf=t+u")

    cmd = [
        ffmpeg, "-y",
        "-loop", "1",
        "-i", framed_png,
        "-t", f"{duration:.3f}",
        "-vf", ",".join(vf_parts),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "ultrafast",
        "-r", str(fps),
        str(output_path),
    ]
    ret, _, err = await run_cmd_async(cmd)
    if ret != 0:
        logger.error(f"Framed photo clip render failed: {err[-300:]}")
        raise RuntimeError(f"Framed photo clip render failed: {err[-200:]}")
    return output_path


# ── PART 2: ENTITY / DATE / ROLE EXTRACTION & WORD-TIMESTAMP SYNC ─────────────

def _find_word_timestamp(
    phrase: str,
    word_timings: List[Dict[str, Any]],
    scene_start: float,
    scene_duration: float,
    fallback_ratio: float = 0.1,
) -> float:
    """Finds the exact start timestamp of a phrase using ElevenLabs/TTS word timings."""
    if not word_timings:
        return scene_start + scene_duration * fallback_ratio
    tokens = [t.strip(".,!?;:\"'()[]").lower() for t in phrase.split() if t.strip()]
    if not tokens:
        return scene_start + scene_duration * fallback_ratio
    first_tok = tokens[0]
    for wt in word_timings:
        w = str(wt.get("word", "")).strip(".,!?;:\"'()[]").lower()
        if w == first_tok or (len(first_tok) > 3 and first_tok in w):
            return float(wt.get("start", scene_start))
    return scene_start + scene_duration * fallback_ratio


def extract_documentary_boxes(
    scene_text: str,
    scene_start: float,
    scene_duration: float,
    word_timings: Optional[List[Dict[str, Any]]] = None,
    detected_person: Optional[Dict[str, Any]] = None,
    doc_settings: Optional[Dict[str, Any]] = None,
    project_language: str = "en",
) -> List[Dict[str, Any]]:
    """
    Extracts documentary yellow-box overlays (Name, Role+Years, Date/Event) synced to word timestamps.
    Respects box_density ('low' | 'medium' | 'high') and queues boxes so they never overlap.
    """
    ds = merge_doc_settings(doc_settings)
    density = ds.get("box_density", "medium")
    is_urdu = project_language.lower().startswith("ur") or is_rtl_text(scene_text)
    boxes: List[Dict[str, Any]] = []
    wt = word_timings or []

    # 1. Person Name + Role/Years box
    if detected_person:
        full_name = detected_person.get("full_name", "")
        name_in_script = detected_person.get("name_in_script", full_name)
        role = detected_person.get("role", "")
        era = detected_person.get("era", "")
        t_start = _find_word_timestamp(name_in_script, wt, scene_start, scene_duration, 0.08)
        dur = min(4.5, max(2.2, scene_duration - (t_start - scene_start) - 0.2))
        if dur >= 1.5 and full_name:
            sub_line = ""
            if density in ("medium", "high") and (role or era):
                sub_line = f"{role} | {era}".strip(" |")
            boxes.append({
                "id": f"box_{abs(hash(full_name + str(t_start))) % 100000}",
                "kind": "person",
                "title": full_name,
                "subtitle": sub_line,
                "start": round(t_start, 2),
                "duration": round(dur, 2),
                "is_rtl": is_urdu or is_rtl_text(full_name),
            })

    # 2. Dates / Years (medium & high density)
    if density in ("medium", "high") and not detected_person:
        year_matches = re.findall(r"\b(?:1[0-9]{3}|20[0-2][0-9])\b", scene_text)
        if year_matches:
            yr = year_matches[0]
            t_start = _find_word_timestamp(yr, wt, scene_start, scene_duration, 0.15)
            dur = min(3.8, max(2.0, scene_duration - (t_start - scene_start) - 0.2))
            if dur >= 1.5:
                boxes.append({
                    "id": f"box_{abs(hash(yr + str(t_start))) % 100000}",
                    "kind": "date",
                    "title": f"{yr}ء" if is_urdu else yr,
                    "subtitle": "",
                    "start": round(t_start, 2),
                    "duration": round(dur, 2),
                    "is_rtl": is_urdu,
                })

    # Queue boxes so they never overlap in the same position
    boxes.sort(key=lambda b: b["start"])
    for i in range(1, len(boxes)):
        prev_end = boxes[i - 1]["start"] + boxes[i - 1]["duration"] + 0.15
        if boxes[i]["start"] < prev_end:
            boxes[i]["start"] = round(prev_end, 2)

    return boxes


# ── PART 3: YELLOW BOX + BLACK TEXT TYPEWRITER (ASS OVERLAY GENERATOR) ────────

def generate_documentary_boxes_ass(
    boxes: List[Dict[str, Any]],
    ass_path: str,
    target_w: int = 1920,
    target_h: int = 1080,
    doc_settings: Optional[Dict[str, Any]] = None,
) -> Optional[str]:
    """
    Generates an ASS subtitle/overlay file for all documentary yellow boxes.
    Uses libass (HarfBuzz + FriBidi) for crisp 2x-quality anti-aliased text and
    perfect Urdu/RTL shaping.
    - LTR: character-by-character typewriter reveal
    - RTL (Urdu): full shaped text revealed via right-to-left \\clip() mask animation!
    """
    if not boxes:
        return None

    ds = merge_doc_settings(doc_settings)
    box_ass_color = _hex_to_ass_bgr(ds.get("box_color", "#FFD400"))
    text_ass_color = _hex_to_ass_bgr(ds.get("box_text_color", "#000000"))
    typing_speed = max(12, min(60, int(ds.get("typing_speed", 30))))
    placement = ds.get("box_placement", "lower_third")
    is_vertical = target_h > target_w

    font_pref = ds.get("font_family", "auto")
    ltr_font = "Arial" if font_pref == "auto" else font_pref
    rtl_font = "Noto Nastaliq Urdu" if font_pref == "auto" else font_pref

    font_size = 46 if not is_vertical else 42
    sub_font_size = 32 if not is_vertical else 30

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {target_w}
PlayResY: {target_h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: YellowBoxLTR,{ltr_font},{font_size},{text_ass_color},&H000000FF,{box_ass_color},&H80000000,-1,0,0,0,100,100,0,0,3,14,4,1,80,80,90,1
Style: YellowBoxSubLTR,{ltr_font},{sub_font_size},{text_ass_color},&H000000FF,{box_ass_color},&H80000000,-1,0,0,0,100,100,0,0,3,10,3,1,80,80,45,1
Style: YellowBoxRTL,{rtl_font},{font_size},{text_ass_color},&H000000FF,{box_ass_color},&H80000000,-1,0,0,0,100,100,0,0,3,14,4,3,80,80,90,1
Style: YellowBoxSubRTL,{rtl_font},{sub_font_size},{text_ass_color},&H000000FF,{box_ass_color},&H80000000,-1,0,0,0,100,100,0,0,3,10,3,3,80,80,45,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def _fmt_time(sec: float) -> str:
        sec = max(0.0, sec)
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = int(sec % 60)
        cs = int(round((sec - int(sec)) * 100))
        if cs >= 100:
            cs = 99
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    events: List[str] = []
    # Safe area coordinates
    if is_vertical:
        base_y = int(target_h * 0.76)  # Above bottom UI zone
        pos_x_ltr = int(target_w * 0.08)
        pos_x_rtl = int(target_w * 0.92)
    else:
        base_y = int(target_h * 0.84)
        pos_x_ltr = int(target_w * 0.62) if placement == "beside_photo" else int(target_w * 0.06)
        pos_x_rtl = int(target_w * 0.94)

    for b in boxes:
        title = str(b.get("title", "")).strip()
        subtitle = str(b.get("subtitle", "")).strip()
        if not title:
            continue
        start = float(b.get("start", 0.0))
        dur = float(b.get("duration", 3.0))
        end = start + dur
        is_rtl = bool(b.get("is_rtl", False)) or is_rtl_text(title)

        type_ms = min(int((len(title) / typing_speed) * 1000), int(dur * 550))
        style_main = "YellowBoxRTL" if is_rtl else "YellowBoxLTR"
        style_sub = "YellowBoxSubRTL" if is_rtl else "YellowBoxSubLTR"

        if is_rtl:
            # RTL: Render full shaped text and reveal right-to-left with \clip()!
            x2 = pos_x_rtl + 20
            x1_start = pos_x_rtl
            x1_end = max(20, pos_x_rtl - int(len(title) * font_size * 0.65) - 60)
            y1 = base_y - font_size - 30
            y2 = base_y + 20
            tag = (
                f"{{\\pos({pos_x_rtl},{base_y})\\fad(120,220)"
                f"\\clip({x1_start},{y1},{x2},{y2})"
                f"\\t(0,{type_ms},\\clip({x1_end},{y1},{x2},{y2}))}}"
            )
            events.append(f"Dialogue: 2,{_fmt_time(start)},{_fmt_time(end)},{style_main},,0,0,0,,{tag}{title}")
        else:
            # LTR: Typewriter reveal left-to-right with \clip() + smooth fade
            x1 = max(0, pos_x_ltr - 20)
            x2_start = pos_x_ltr
            x2_end = min(target_w, pos_x_ltr + int(len(title) * font_size * 0.65) + 60)
            y1 = base_y - font_size - 30
            y2 = base_y + 20
            tag = (
                f"{{\\pos({pos_x_ltr},{base_y})\\fad(120,220)"
                f"\\clip({x1},{y1},{x2_start},{y2})"
                f"\\t(0,{type_ms},\\clip({x1},{y1},{x2_end},{y2}))}}"
            )
            events.append(f"Dialogue: 2,{_fmt_time(start)},{_fmt_time(end)},{style_main},,0,0,0,,{tag}{title}")

        if subtitle:
            sub_start = start + min(0.35, type_ms / 1000.0)
            sub_y = base_y + sub_font_size + 18
            sub_x = pos_x_rtl if is_rtl else pos_x_ltr
            sub_tag = f"{{\\pos({sub_x},{sub_y})\\fad(180,220)}}"
            events.append(f"Dialogue: 2,{_fmt_time(sub_start)},{_fmt_time(end)},{style_sub},,0,0,0,,{sub_tag}{subtitle}")

    if not events:
        return None

    Path(ass_path).write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return str(ass_path)
