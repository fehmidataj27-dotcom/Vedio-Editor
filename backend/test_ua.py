import urllib.request
import re
import urllib.parse

def test_pexels_ua(query):
    clean = re.sub(r'[^a-zA-Z0-9\s]', ' ', query).strip()
    url = f"https://www.pexels.com/search/videos/{urllib.parse.quote(clean)}/"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            html = r.read().decode('utf-8', errors='ignore')
            links = re.findall(r'href="(/video/[^"]+)"', html)
            print(f"Pexels search for '{clean}': status={r.status}, found {len(links)} videos")
    except Exception as e:
        print('Pexels UA error:', e)

if __name__ == '__main__':
    test_pexels_ua('winter snow forest')
    test_pexels_ua('military soldiers')
