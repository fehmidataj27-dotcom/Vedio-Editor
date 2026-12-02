import urllib.request
import urllib.parse
import json
import re

def search_ddg_images(query: str, max_results: int = 5):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Referer': 'https://duckduckgo.com/'
    }
    encoded = urllib.parse.quote(query)
    token_url = f"https://duckduckgo.com/?q={encoded}"
    req1 = urllib.request.Request(token_url, headers=headers)
    with urllib.request.urlopen(req1, timeout=8) as r:
        html = r.read().decode('utf-8', errors='ignore')
    
    m = re.search(r'vqd=([0-9-]+)', html) or re.search(r'vqd="([^"]+)"', html)
    if not m:
        print("No vqd found")
        return []
    vqd = m.group(1)
    
    api_url = f"https://duckduckgo.com/i.js?l=us-en&o=json&q={encoded}&vqd={vqd}&f=,,,&p=1"
    req2 = urllib.request.Request(api_url, headers=headers)
    with urllib.request.urlopen(req2, timeout=8) as r:
        data = json.loads(r.read().decode('utf-8'))
        results = data.get("results", [])
        print(f"Query: {query} -> Found {len(results)} images")
        for i, res in enumerate(results[:max_results]):
            print(f"[{i+1}] Title: {res.get('title')[:60]}")
            print(f"    Image: {res.get('image')}")
            print(f"    Dimensions: {res.get('width')}x{res.get('height')}")
        return results

if __name__ == "__main__":
    search_ddg_images("detailed political map Finland Russia border National Geographic high resolution", 3)
    search_ddg_images("Saint Petersburg Russia Winter Palace Hermitage documentary 4k", 3)
