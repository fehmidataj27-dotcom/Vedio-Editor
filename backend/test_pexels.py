import urllib.request
import urllib.parse
import json
import re

def test_pexels_public(query):
    url = f"https://www.pexels.com/search/videos/{urllib.parse.quote(query)}/"
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            html = r.read().decode('utf-8', errors='ignore')
            # Extract video card links or direct mp4 links
            video_matches = re.findall(r'href="(/video/[^"]+)"', html)
            print(f"Pexels '{query}': found {len(video_matches)} video links")
            for v in list(dict.fromkeys(video_matches))[:3]:
                print('  Video Page:', f"https://www.pexels.com{v}")
    except Exception as e:
        print('Pexels error:', e)

if __name__ == '__main__':
    test_pexels_public('snow forest aerial')
    test_pexels_public('military soldiers')
