import sys
import asyncio
import logging
from pathlib import Path

# Fix Windows asyncio NotImplementedError for create_subprocess_exec
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.api.routes import router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("autocut.main")

app = FastAPI(
    title="AutoCut Studio API",
    description="Professional AI Video Editing Platform",
    version="1.0.0"
)

# CORS config
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static file mounts
app.mount("/cache", StaticFiles(directory=str(settings.CACHE_DIR)), name="cache")
app.mount("/exports", StaticFiles(directory=str(settings.EXPORTS_DIR)), name="exports")
app.mount("/projects", StaticFiles(directory=str(settings.PROJECTS_DIR)), name="projects")

# Register routes
app.include_router(router, prefix="/api")

from fastapi.responses import FileResponse

@app.api_route("/api/video-stream/{filename}", methods=["GET", "HEAD"])
async def stream_video(filename: str):
    path = settings.EXPORTS_DIR / filename
    if not path.exists():
        path = settings.CACHE_DIR / filename
    if not path.exists():
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Video file not found")
    return FileResponse(
        path=str(path),
        media_type="video/mp4",
        filename=filename,
        headers={"Accept-Ranges": "bytes"}
    )

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "ffmpeg": Path(settings.FFMPEG_PATH).exists(),
        "backend_dir": str(settings.BACKEND_DIR)
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=settings.PORT, reload=True)
