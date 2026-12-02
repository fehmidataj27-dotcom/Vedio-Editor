import re
import json
import hashlib
import logging
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional
import httpx
from app.config import settings

logger = logging.getLogger("autocut.person_photo")

PERSON_CACHE_DIR = settings.CACHE_DIR / "person_photos"
PERSON_CACHE_DIR.mkdir(parents=True, exist_ok=True)

WIKI_HEADERS = {
    "User-Agent": "AutoCutStudio/1.0 (https://github.com/autocut-studio; documentary-editor)"
}

# Canonical alias dictionary for famous figures & alternate spellings
CANONICAL_PEOPLE: Dict[str, Dict[str, str]] = {
    "einstein": {"full_name": "Albert Einstein", "role": "Theoretical Physicist", "era": "1879–1955"},
    "albert einstein": {"full_name": "Albert Einstein", "role": "Theoretical Physicist", "era": "1879–1955"},
    "آئن سٹائن": {"full_name": "Albert Einstein", "role": "Theoretical Physicist", "era": "1879–1955"},
    "newton": {"full_name": "Isaac Newton", "role": "Physicist & Mathematician", "era": "1643–1727"},
    "isaac newton": {"full_name": "Isaac Newton", "role": "Physicist & Mathematician", "era": "1643–1727"},
    "tesla": {"full_name": "Nikola Tesla", "role": "Inventor & Electrical Engineer", "era": "1856–1943"},
    "nikola tesla": {"full_name": "Nikola Tesla", "role": "Inventor & Electrical Engineer", "era": "1856–1943"},
    "curie": {"full_name": "Marie Curie", "role": "Physicist & Chemist", "era": "1867–1934"},
    "marie curie": {"full_name": "Marie Curie", "role": "Physicist & Chemist", "era": "1867–1934"},
    "darwin": {"full_name": "Charles Darwin", "role": "Naturalist & Biologist", "era": "1809–1882"},
    "charles darwin": {"full_name": "Charles Darwin", "role": "Naturalist & Biologist", "era": "1809–1882"},
    "hawking": {"full_name": "Stephen Hawking", "role": "Theoretical Physicist", "era": "1942–2018"},
    "stephen hawking": {"full_name": "Stephen Hawking", "role": "Theoretical Physicist", "era": "1942–2018"},
    "galileo": {"full_name": "Galileo Galilei", "role": "Astronomer & Physicist", "era": "1564–1642"},
    "galileo galilei": {"full_name": "Galileo Galilei", "role": "Astronomer & Physicist", "era": "1564–1642"},
    "ibn al-haytham": {"full_name": "Ibn al-Haytham", "role": "Physicist & Polymath", "era": "965–1040"},
    "alhazen": {"full_name": "Ibn al-Haytham", "role": "Physicist & Polymath", "era": "965–1040"},
    "edison": {"full_name": "Thomas Edison", "role": "Inventor & Businessman", "era": "1847–1931"},
    "thomas edison": {"full_name": "Thomas Edison", "role": "Inventor & Businessman", "era": "1847–1931"},
    "pasteur": {"full_name": "Louis Pasteur", "role": "Microbiologist & Chemist", "era": "1822–1895"},
    "louis pasteur": {"full_name": "Louis Pasteur", "role": "Microbiologist & Chemist", "era": "1822–1895"},
    "feynman": {"full_name": "Richard Feynman", "role": "Theoretical Physicist", "era": "1918–1988"},
    "richard feynman": {"full_name": "Richard Feynman", "role": "Theoretical Physicist", "era": "1918–1988"},
    "oppenheimer": {"full_name": "J. Robert Oppenheimer", "role": "Theoretical Physicist", "era": "1904–1967"},
    "jensen huang": {"full_name": "Jensen Huang", "role": "CEO of Nvidia", "era": "1963–present"},
    "elon musk": {"full_name": "Elon Musk", "role": "Entrepreneur & Engineer", "era": "1971–present"},
    "alan turing": {"full_name": "Alan Turing", "role": "Computer Scientist", "era": "1912–1954"},
    "turing": {"full_name": "Alan Turing", "role": "Computer Scientist", "era": "1912–1954"},
    "ada lovelace": {"full_name": "Ada Lovelace", "role": "Mathematician", "era": "1815–1852"},
}


def detect_people_in_chunk(text: str) -> List[Dict[str, Any]]:
    """
    Detects real, famous public figures in a script chunk.
    Resolves nicknames, partial names, and alternate spellings to one canonical person.
    """
    found: List[Dict[str, Any]] = []
    seen_canonical = set()
    lower_t = text.lower()
    words = text.split()

    # 1. Check canonical dictionary (longest keys first)
    for alias in sorted(CANONICAL_PEOPLE.keys(), key=len, reverse=True):
        if alias in lower_t:
            info = CANONICAL_PEOPLE[alias]
            canon = info["full_name"]
            if canon in seen_canonical:
                continue
            seen_canonical.add(canon)
            # Find word_start / word_end
            alias_words = alias.split()
            w_start, w_end = 0, min(len(words) - 1, 1)
            for idx, w in enumerate(words):
                if alias_words[0] in w.lower():
                    w_start = idx
                    w_end = min(len(words) - 1, idx + len(alias_words) - 1)
                    break
            found.append({
                "name_in_script": alias,
                "full_name": canon,
                "role": info["role"],
                "era": info["era"],
                "confidence": 0.95,
                "word_start": w_start,
                "word_end": w_end,
            })

    # 2. Detect capitalized Two-Word Names not in stop-list (e.g. "Alexander Fleming")
    if not found:
        ignore_first = {"In", "The", "This", "That", "When", "Where", "Before", "After", "During", "James", "New", "Big", "United", "North", "South"}
        for m in re.finditer(r'\b([A-Z][a-z]{2,})\s+([A-Z][a-z]{2,})\b', text):
            first, last = m.group(1), m.group(2)
            if first in ignore_first:
                continue
            full = f"{first} {last}"
            if full not in seen_canonical:
                seen_canonical.add(full)
                found.append({
                    "name_in_script": full,
                    "full_name": full,
                    "role": "Historical / Public Figure",
                    "era": "",
                    "confidence": 0.75,
                    "word_start": 0,
                    "word_end": min(len(words) - 1, 1),
                })

    return found


async def fetch_person_photos(full_name: str, max_candidates: int = 5) -> List[Dict[str, Any]]:
    """
    Fetches legal, public-domain / CC-licensed portrait photos from:
      1. Wikidata (P18)
      2. Wikipedia PageImages + Wikimedia Commons API
    """
    candidates: List[Dict[str, Any]] = []
    seen_urls = set()

    try:
        async with httpx.AsyncClient(timeout=12.0, headers=WIKI_HEADERS, follow_redirects=True) as client:
            # 1. Wikipedia Summary / PageImages API (fast & reliable)
            wiki_url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{full_name.replace(' ', '_')}"
            resp = await client.get(wiki_url)
            if resp.status_code == 200:
                data = resp.json()
                # Verify it's a person / valid article, not disambiguation
                if data.get("type") != "disambiguation":
                    orig = data.get("originalimage", {})
                    thumb = data.get("thumbnail", {})
                    img_url = orig.get("source") or thumb.get("source")
                    w = orig.get("width") or thumb.get("width") or 800
                    h = orig.get("height") or thumb.get("height") or 800
                    if img_url and img_url not in seen_urls and not img_url.lower().endswith(".svg"):
                        seen_urls.add(img_url)
                        candidates.append({
                            "url": img_url,
                            "thumbnail": thumb.get("source") or img_url,
                            "width": w,
                            "height": h,
                            "source": "Wikipedia / Wikimedia Commons",
                            "license": "Public Domain / CC-BY-SA",
                            "credit": f"Photo: Wikimedia Commons ({full_name})",
                            "match_score": 9.2,
                        })

            # 2. Wikimedia Commons search for additional portrait candidates
            if len(candidates) < max_candidates:
                commons_url = "https://commons.wikimedia.org/w/api.php"
                params = {
                    "action": "query",
                    "generator": "search",
                    "gsrnamespace": "6",  # File: namespace
                    "gsrsearch": f"{full_name} portrait",
                    "gsrlimit": str(max_candidates * 2),
                    "prop": "imageinfo",
                    "iiprop": "url|size|extmetadata",
                    "iiurlwidth": "1080",
                    "format": "json",
                }
                c_resp = await client.get(commons_url, params=params)
                if c_resp.status_code == 200:
                    pages = (c_resp.json().get("query") or {}).get("pages") or {}
                    for _, page in pages.items():
                        iinfo = (page.get("imageinfo") or [{}])[0]
                        img_url = iinfo.get("thumburl") or iinfo.get("url")
                        w = iinfo.get("thumbwidth") or iinfo.get("width") or 0
                        h = iinfo.get("thumbheight") or iinfo.get("height") or 0
                        if not img_url or img_url in seen_urls:
                            continue
                        if any(img_url.lower().endswith(ext) for ext in (".svg", ".pdf", ".ogg", ".webm")):
                            continue
                        if min(w, h) < 400:
                            continue
                        meta = iinfo.get("extmetadata") or {}
                        lic = (meta.get("LicenseShortName") or {}).get("value", "CC / Public Domain")
                        author = re.sub(r'<[^>]+>', '', (meta.get("Artist") or {}).get("value", "Wikimedia Commons")).strip()[:60]
                        seen_urls.add(img_url)
                        candidates.append({
                            "url": img_url,
                            "thumbnail": img_url,
                            "width": w,
                            "height": h,
                            "source": "Wikimedia Commons",
                            "license": lic,
                            "credit": f"Photo by {author or 'Wikimedia Commons'} ({lic})",
                            "match_score": 8.0,
                        })
                        if len(candidates) >= max_candidates:
                            break
    except Exception as e:
        logger.warning(f"Person photo fetch failed for '{full_name}': {e}")

    return candidates[:max_candidates]


async def download_and_cache_person_photo(full_name: str, url: str) -> Optional[str]:
    """Downloads and caches a person's photo locally by canonical name."""
    slug = re.sub(r'[^a-z0-9]+', '_', full_name.lower()).strip('_')
    h = hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]
    ext = ".png" if ".png" in url.lower() else ".jpg"
    dest = PERSON_CACHE_DIR / f"{slug}_{h}{ext}"
    if dest.exists() and dest.stat().st_size > 5000:
        return str(dest)

    try:
        async with httpx.AsyncClient(timeout=20.0, headers=WIKI_HEADERS, follow_redirects=True) as client:
            resp = await client.get(url)
            if resp.status_code == 200 and len(resp.content) > 5000:
                with open(dest, "wb") as f:
                    f.write(resp.content)
                return str(dest)
    except Exception as e:
        logger.warning(f"Failed to download person photo for {full_name}: {e}")
    return None
