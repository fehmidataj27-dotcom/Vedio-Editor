import os
import json
import logging
import asyncio
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple
from app.config import settings

logger = logging.getLogger("autocut.subtitles")

def format_timestamp(seconds: float) -> str:
    """Converts seconds into SubRip timestamp format 00:00:00,000."""
    seconds = max(0.0, seconds)
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        millis = 999
    total_seconds = int(seconds)
    secs = total_seconds % 60
    total_minutes = total_seconds // 60
    mins = total_minutes % 60
    hours = total_minutes // 60
    return f"{hours:02d}:{mins:02d}:{secs:02d},{millis:03d}"

def split_text_into_chunks(text: str, max_words: int = 5) -> List[str]:
    """Splits a long sentence into short, natural speech chunks (3 to 6 words each)."""
    words = text.strip().split()
    if not words:
        return []
    
    chunks = []
    current = []
    
    for w in words:
        current.append(w)
        # End chunk if punctuation or length exceeded
        if len(current) >= max_words or (len(current) >= 3 and w.endswith((',', '.', ';', ':', '!', '?'))):
            chunks.append(" ".join(current))
            current = []
            
    if current:
        if chunks and len(current) <= 2:
            # Merge tiny remainder into previous chunk
            chunks[-1] = chunks[-1] + " " + " ".join(current)
        else:
            chunks.append(" ".join(current))
            
    return chunks

def generate_srt_from_scenes(scenes: List[Dict[str, Any]], output_srt_path: Path) -> Path:
    """
    Generates dynamic word/phrase-by-phrase synchronized captions.
    Instead of dumping an entire 15-word block on the screen for 7 seconds,
    it breaks each sentence into 3-5 word rhythmic chunks that appear exactly as spoken!
    """
    lines = []
    current_time = 0.0
    subtitle_index = 1

    for sc in scenes:
        scene_duration = float(sc.get("duration", 3.0))
        text = sc.get("text", "").strip()
        
        chunks = split_text_into_chunks(text, max_words=5)
        if not chunks:
            current_time += scene_duration
            continue

        # Distribute scene duration proportionately across word counts
        total_words = sum(len(c.split()) for c in chunks)
        time_per_word = scene_duration / max(total_words, 1)

        chunk_start = current_time
        for i, chunk in enumerate(chunks):
            chunk_word_count = len(chunk.split())
            chunk_duration = chunk_word_count * time_per_word
            
            # Ensure last chunk closes exactly at scene end
            if i == len(chunks) - 1:
                chunk_end = current_time + scene_duration
            else:
                chunk_end = chunk_start + chunk_duration

            start_ts = format_timestamp(chunk_start)
            end_ts = format_timestamp(chunk_end)

            lines.append(str(subtitle_index))
            lines.append(f"{start_ts} --> {end_ts}")
            lines.append(chunk)
            lines.append("") # Blank line separator

            subtitle_index += 1
            chunk_start = chunk_end

        current_time += scene_duration

    output_srt_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_srt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return output_srt_path
