import sqlite3
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from app.config import settings

DB_PATH = settings.BACKEND_DIR / "autocut.db"

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            aspect_ratio TEXT DEFAULT '16:9',
            media_type TEXT DEFAULT 'mixed',
            working_mode TEXT DEFAULT 'auto',
            voice TEXT DEFAULT 'en-US-ChristopherNeural',
            caption_style TEXT DEFAULT 'tiktok_highlight',
            music TEXT DEFAULT 'lofi_ambient',
            transition_style TEXT DEFAULT 'fade',
            color_grade TEXT DEFAULT 'cinematic',
            script TEXT DEFAULT '',
            scenes TEXT DEFAULT '[]',
            timeline TEXT DEFAULT '[]',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assets_cache (
            id TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            original_url TEXT,
            local_path TEXT NOT NULL,
            media_type TEXT NOT NULL,
            duration REAL DEFAULT 0,
            width INTEGER DEFAULT 0,
            height INTEGER DEFAULT 0,
            attribution TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

init_db()
