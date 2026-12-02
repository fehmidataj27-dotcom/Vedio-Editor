import os
from pathlib import Path
from pydantic import BaseModel
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BACKEND_DIR / ".env"
load_dotenv(dotenv_path=ENV_PATH)

class Settings(BaseModel):
    PORT: int = int(os.getenv("PORT", "8000"))
    FRONTEND_PORT: int = int(os.getenv("FRONTEND_PORT", "5173"))
    
    # Paths
    BACKEND_DIR: Path = BACKEND_DIR
    PROJECTS_DIR: Path = BACKEND_DIR / "projects"
    CACHE_DIR: Path = BACKEND_DIR / "cache"
    EXPORTS_DIR: Path = BACKEND_DIR / "exports"
    ASSETS_DIR: Path = BACKEND_DIR / "assets"
    
    FFMPEG_PATH: str = os.getenv("FFMPEG_PATH", "bin/ffmpeg.exe")
    FFPROBE_PATH: str = os.getenv("FFPROBE_PATH", "bin/ffprobe.exe")
    
    # API Keys
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    ELEVENLABS_API_KEY: str = os.getenv("ELEVENLABS_API_KEY", "")
    PEXELS_API_KEY: str = os.getenv("PEXELS_API_KEY", "")
    PIXABAY_API_KEY: str = os.getenv("PIXABAY_API_KEY", "")
    YOUTUBE_API_KEY: str = os.getenv("YOUTUBE_API_KEY", "")
    FAL_KEY: str = os.getenv("FAL_KEY", "")
    REPLICATE_API_TOKEN: str = os.getenv("REPLICATE_API_TOKEN", "")
    BYTEPLUS_API_KEY: str = os.getenv("BYTEPLUS_API_KEY", "")
    HUGGINGFACE_API_KEY: str = os.getenv("HUGGINGFACE_API_KEY", "")
    
    # Defaults
    DEFAULT_CLIP_DURATION: float = float(os.getenv("DEFAULT_CLIP_DURATION", "2.0"))
    USE_GPU: bool = os.getenv("USE_GPU", "false").lower() in ("true", "1", "yes")
    AI_IMAGE_PROVIDER: str = os.getenv("AI_IMAGE_PROVIDER", "pollinations")
    AI_VIDEO_PROVIDER: str = os.getenv("AI_VIDEO_PROVIDER", "seedance")
    ENABLE_ROYALTY_FREE_ONLY: bool = os.getenv("ENABLE_ROYALTY_FREE_ONLY", "true").lower() in ("true", "1", "yes")

    def reload(self):
        load_dotenv(dotenv_path=ENV_PATH, override=True)
        self.GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
        self.ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "")
        self.PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")
        self.PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "")
        self.YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")
        self.FAL_KEY = os.getenv("FAL_KEY", "")
        self.REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN", "")
        self.BYTEPLUS_API_KEY = os.getenv("BYTEPLUS_API_KEY", "")
        self.HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY", "")
        self.DEFAULT_CLIP_DURATION = float(os.getenv("DEFAULT_CLIP_DURATION", "2.0"))
        self.USE_GPU = os.getenv("USE_GPU", "false").lower() in ("true", "1", "yes")
        self.AI_IMAGE_PROVIDER = os.getenv("AI_IMAGE_PROVIDER", "pollinations")
        self.AI_VIDEO_PROVIDER = os.getenv("AI_VIDEO_PROVIDER", "seedance")
        self.ENABLE_ROYALTY_FREE_ONLY = os.getenv("ENABLE_ROYALTY_FREE_ONLY", "true").lower() in ("true", "1", "yes")

settings = Settings()

# Ensure directories exist
for p in [settings.PROJECTS_DIR, settings.CACHE_DIR, settings.EXPORTS_DIR, settings.ASSETS_DIR]:
    p.mkdir(parents=True, exist_ok=True)
