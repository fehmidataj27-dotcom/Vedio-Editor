import asyncio
import os
import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(backend_dir))

from app.services.auto_workflow import build_auto_project

async def run_acceptance_test():
    print("========================================")
    print("AutoCut Studio Acceptance Test")
    print("Testing 5-sentence Auto Mode Video Pipeline")
    print("========================================")

    test_project = {
        "id": "acceptance_test_01",
        "name": "Acceptance Test Project",
        "script": (
            "The future of visual media begins right here today. "
            "Artificial intelligence crafts moments never before imagined. "
            "Each frame unfolds with vibrant colors and cinematic wonder. "
            "Creators worldwide embrace the ultimate freedom of expression. "
            "Welcome to the next golden generation of autonomous cinema."
        ),
        "aspect_ratio": "16:9",
        "media_type": "mixed",
        "working_mode": "auto",
        "voice": "en-US-ChristopherNeural",
        "caption_style": "tiktok_highlight",
        "color_grade": "cinematic",
        "music": "lofi_ambient"
    }

    result = await build_auto_project(test_project)
    print("\n--- Pipeline Completed Successfully! ---")
    print(f"Master Video Path: {result['final_video_path']}")
    print(f"Video Exists: {Path(result['final_video_path']).exists()}")
    print(f"File Size: {Path(result['final_video_path']).stat().st_size} bytes")
    print(f"Scenes Produced: {len(result['scenes'])}")
    print(f"Total Duration: {result['duration']:.2f} seconds")
    print(f"Captions SRT: {result['srt_path']}")
    print(f"Credits File: {result['credits_path']}")
    print("========================================")

if __name__ == "__main__":
    asyncio.run(run_acceptance_test())
