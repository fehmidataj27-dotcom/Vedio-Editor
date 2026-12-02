# AutoCut Studio

Automated documentary-grade video editor with AI/rule-based script chunking, ElevenLabs & Edge-TTS voiceover, real person photo framing, Urdu/RTL & English yellow-box typewriter overlays, halal-only background ambience, and strict zero-repeat stock footage matching.

## Features
- **1.5-Line Script Chunking & Scene Matching**: Pexels & Pixabay stock video matching with strict zero-repeat registry and perceptual dHash deduplication.
- **ElevenLabs Voice & Speed Control**: Searchable voice library, favorites, add-by-ID, native `0.7x–1.2x` + pitch-preserving `ffmpeg atempo` (`0.5x–2.0x`), per-chunk overrides, and speaker tags.
- **Documentary Editing**: Real person photos from Wikimedia/Wikidata in animated frames (`Vintage print`, `Polaroid`, `Old paper`, `Torn paper`), plus 2x crisp yellow-box typewriter overlays with full Urdu RTL shaping.
- **Typing Sound Sync**: Frame-accurate key-click sync (`soft_keyboard`, `typewriter`, `mechanical`) at -25 dB.
- **Halal-Only Background Sound**: Strict `halal_ok` whitelist, mood-based auto-selection, -29 dB default, EQ carving, `sidechaincompress` auto-ducking, and `-16 LUFS` normalization.

## Setup
1. Copy `.env.example` to `.env` and add your API keys.
2. **Backend**:
   ```bash
   cd backend
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
3. **Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev -- --host 0.0.0.0 --port 5173
   ```

## Deployment Architecture (Vercel + Worker)
Vercel serverless functions have execution time limits and no persistent disk/native FFmpeg.
- **Frontend & Light API**: Deploy `frontend/` to Vercel.
- **Heavy FFmpeg Rendering Worker**: Run `backend/` on a persistent container host (Railway / Render / Fly.io) and point `VITE_API_URL` to the worker URL.
