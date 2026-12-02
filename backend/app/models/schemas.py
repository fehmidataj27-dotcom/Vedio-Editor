from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class Scene(BaseModel):
    id: str
    index: int
    text: str
    keywords: List[str] = []
    mood: str = "cinematic"
    visual_description: str = ""
    media_type: str = "video"  # "video" | "photo" | "ai"
    source: str = "auto"       # "pexels" | "pixabay" | "youtube" | "ai" | "manual"
    media_url: Optional[str] = None
    local_media_path: Optional[str] = None
    audio_path: Optional[str] = None
    duration: float = 2.0
    audio_duration: float = 2.0
    sync_status: str = "matched"  # "matched" | "gap" | "mismatch"
    attribution: Optional[str] = None

class TimelineClip(BaseModel):
    id: str
    scene_id: Optional[str] = None
    media_path: str
    media_type: str = "video"  # "video" | "photo"
    start_time: float = 0.0
    end_time: float = 2.0
    timeline_in: float = 0.0
    timeline_out: float = 2.0
    speed: float = 1.0
    volume: float = 1.0
    transition: str = "fade"   # "none" | "fade" | "crossfade" | "zoom" | "slide"
    attribution: Optional[str] = None

class ProjectCreate(BaseModel):
    name: str = "Untitled Project"
    script: str = ""
    aspect_ratio: str = "16:9"       # "16:9" | "9:16" | "1:1" | "4:5"
    media_type: str = "mixed"         # "videos" | "photos" | "mixed"
    working_mode: str = "auto"        # "auto" | "manual" | "ai"
    voice: str = "en-US-ChristopherNeural"
    caption_style: str = "tiktok_highlight" # "tiktok_highlight" | "minimal" | "bold_yellow" | "none"
    music: str = "lofi_ambient"
    transition_style: str = "fade"
    color_grade: str = "cinematic"    # "none" | "cinematic" | "vivid" | "warm" | "cool"
    language: str = "en"

class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    aspect_ratio: Optional[str] = None
    media_type: Optional[str] = None
    working_mode: Optional[str] = None
    voice: Optional[str] = None
    caption_style: Optional[str] = None
    music: Optional[str] = None
    transition_style: Optional[str] = None
    color_grade: Optional[str] = None
    script: Optional[str] = None
    scenes: Optional[List[Scene]] = None
    timeline: Optional[List[TimelineClip]] = None

class StockSearchQuery(BaseModel):
    query: str
    source: str = "pexels"      # "pexels" | "pixabay" | "youtube"
    media_type: str = "videos"  # "videos" | "photos"
    orientation: Optional[str] = None  # "landscape" | "portrait" | "square"
    page: int = 1
    per_page: int = 15

class AIGenerateRequest(BaseModel):
    type: str = "image"  # "image" | "video"
    prompt: str
    negative_prompt: Optional[str] = ""
    style: str = "cinematic"
    aspect_ratio: str = "16:9"
    duration: float = 4.0
    variations: int = 1
    seed: Optional[int] = None
    image_url: Optional[str] = None  # For image-to-video

class ExportRequest(BaseModel):
    project_id: str
    aspect_ratios: List[str] = ["16:9"] # Can pass ["16:9", "9:16", "1:1"]
    resolution: str = "1080p"          # "720p" | "1080p" | "4k"
    fps: int = 30
    quality: str = "high"              # "fast" | "balanced" | "high"
    include_captions_srt: bool = True
    include_credits: bool = True
