import json
import asyncio
import hashlib
import logging
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from app.config import settings
from app.services.video_engine import get_ffmpeg_bin

logger = logging.getLogger("autocut.zero_repeat")

_PHASH_CACHE: Dict[str, List[int]] = {}


def hamming_distance(h1: int, h2: int) -> int:
    return (h1 ^ h2).bit_count()


def compute_dhash_from_bytes(raw_gray_9x8: bytes) -> int:
    """Computes a 64-bit dHash from 9x8 (72 bytes) grayscale pixels."""
    if len(raw_gray_9x8) < 72:
        return 0
    h = 0
    bit = 0
    for row in range(8):
        base = row * 9
        for col in range(8):
            if raw_gray_9x8[base + col] > raw_gray_9x8[base + col + 1]:
                h |= (1 << bit)
            bit += 1
    return h


def compute_media_dhashes_sync(media_path: str) -> List[int]:
    """Extracts up to 3 frames (or 1 for photo) at 9x8 grayscale via ffmpeg and computes 64-bit dHashes."""
    if media_path in _PHASH_CACHE:
        return _PHASH_CACHE[media_path]

    p = Path(media_path)
    if not p.exists() or p.stat().st_size < 1000:
        return []

    ffmpeg_bin = get_ffmpeg_bin()
    hashes: List[int] = []
    try:
        # Extract 1-3 frames scaled to 9x8 gray rawvideo
        cmd = [
            ffmpeg_bin, "-v", "error", "-i", str(p),
            "-vf", "fps=0.5,scale=9:8,format=gray",
            "-vframes", "3", "-f", "rawvideo", "pipe:1"
        ]
        res = subprocess.run(cmd, capture_output=True, timeout=8)
        data = res.stdout
        for i in range(0, len(data) - 71, 72):
            hashes.append(compute_dhash_from_bytes(data[i:i + 72]))
    except Exception as e:
        logger.debug(f"dHash computation skipped for {p.name}: {e}")

    _PHASH_CACHE[media_path] = hashes
    return hashes


class ZeroRepeatRegistry:
    """
    Thread-safe / asyncio-locked per-project registry enforcing strict zero-repeat rules:
      - No source video/photo ID or URL used twice
      - No overlapping time ranges (min 10s gap if same source ever reused)
      - No same source within 5-scene window
      - Near-duplicate detection via 64-bit dHash (Hamming distance <= 8)
    """

    def __init__(self, project_id: str, persist_dir: Optional[Path] = None):
        self.project_id = project_id
        self._lock = asyncio.Lock()
        self.persist_path = (persist_dir or (settings.PROJECTS_DIR / project_id)) / "used_clips_registry.json"
        self.used_source_ids: set = set()
        self.used_urls: set = set()
        self.used_ranges: Dict[str, List[Tuple[int, int]]] = {}
        self.used_phashes: List[int] = []
        self.scene_sources: Dict[int, str] = {}
        self.person_photos_used: Dict[str, List[str]] = {}
        self.rejection_log: List[str] = []
        self.load()

    def load(self):
        if self.persist_path.exists():
            try:
                data = json.loads(self.persist_path.read_text(encoding="utf-8"))
                self.used_source_ids = set(data.get("used_source_ids", []))
                self.used_urls = set(data.get("used_urls", []))
                self.used_ranges = {k: [tuple(r) for r in v] for k, v in data.get("used_ranges", {}).items()}
                self.used_phashes = list(data.get("used_phashes", []))
                self.scene_sources = {int(k): v for k, v in data.get("scene_sources", {}).items()}
                self.person_photos_used = data.get("person_photos_used", {})
            except Exception as e:
                logger.warning(f"Could not load registry: {e}")

    def save(self):
        try:
            self.persist_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "used_source_ids": list(self.used_source_ids),
                "used_urls": list(self.used_urls),
                "used_ranges": {k: [list(r) for r in v] for k, v in self.used_ranges.items()},
                "used_phashes": self.used_phashes,
                "scene_sources": {str(k): v for k, v in self.scene_sources.items()},
                "person_photos_used": self.person_photos_used,
            }
            self.persist_path.write_text(json.dumps(data), encoding="utf-8")
        except Exception as e:
            logger.warning(f"Could not save registry: {e}")

    async def reserve_clip(
        self,
        scene_idx: int,
        source_id: str,
        url: str,
        start_ms: int = 0,
        end_ms: int = 5000,
        phashes: Optional[List[int]] = None,
        person_name: Optional[str] = None,
    ) -> Tuple[bool, str]:
        """Atomically checks all zero-repeat rules and reserves the clip if unique."""
        async with self._lock:
            if url and url in self.used_urls:
                reason = f"Scene {scene_idx}: rejected: URL already used ({url[:50]})"
                self.rejection_log.append(reason)
                return False, reason

            if source_id and source_id in self.used_source_ids:
                reason = f"Scene {scene_idx}: rejected: source already used ({source_id})"
                self.rejection_log.append(reason)
                return False, reason

            # Check 5-scene adjacency window
            if source_id:
                for adj in range(max(0, scene_idx - 5), scene_idx + 6):
                    if adj != scene_idx and self.scene_sources.get(adj) == source_id:
                        reason = f"Scene {scene_idx}: rejected: source {source_id} used in nearby scene {adj}"
                        self.rejection_log.append(reason)
                        return False, reason

            # Check person photo repeat
            if person_name and url:
                used_for_person = self.person_photos_used.get(person_name, [])
                if url in used_for_person:
                    reason = f"Scene {scene_idx}: rejected: identical photo already used for {person_name}"
                    self.rejection_log.append(reason)
                    return False, reason

            # Check perceptual hash (dHash) near-duplicate across different source IDs
            if phashes:
                for nh in phashes:
                    for eh in self.used_phashes:
                        if hamming_distance(nh, eh) <= 8:
                            reason = f"Scene {scene_idx}: rejected: similar frame (dHash distance <= 8)"
                            self.rejection_log.append(reason)
                            return False, reason

            # Reserve atomically
            if url:
                self.used_urls.add(url)
            if source_id:
                self.used_source_ids.add(source_id)
                self.used_ranges.setdefault(source_id, []).append((start_ms, end_ms))
                self.scene_sources[scene_idx] = source_id
            if phashes:
                self.used_phashes.extend(phashes)
            if person_name and url:
                self.person_photos_used.setdefault(person_name, []).append(url)

            self.save()
            return True, "reserved"

    def generate_uniqueness_report(self, scenes: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Scans final timeline and produces a Uniqueness Report."""
        total = len(scenes)
        seen_ids = set()
        duplicates = 0
        repeat_risk = 0
        for sc in scenes:
            vid = sc.get("visual_id") or sc.get("local_media_path") or ""
            if vid in seen_ids:
                duplicates += 1
                sc["repeat_risk"] = True
                repeat_risk += 1
            else:
                seen_ids.add(vid)
                sc["repeat_risk"] = False
        unique_count = len(seen_ids)
        pct = round((unique_count / total) * 100.0, 1) if total > 0 else 100.0
        return {
            "total_clips": total,
            "unique_clips": unique_count,
            "duplicates_found": duplicates,
            "repeat_risk_scenes": repeat_risk,
            "uniqueness_pct": pct,
            "rejections_logged": len(self.rejection_log),
        }
