import urllib.request
import re
import urllib.parse
from pathlib import Path

def test_download_pexels(query):
    search_url = f"https://www.pexels.com/search/videos/{urllib.parse.quote(query)}/"
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
    req = urllib.request.Request(search_url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as r:
        html = r.read().decode('utf-8', errors='ignore')
        video_links = list(dict.fromkeys(re.findall(r'href="(/video/[^"]+)"', html)))
        if not video_links:
            print("No video links found for", query)
            return

    first_video = "https://www.pexels.com" + video_links[0]
    print("Top video page:", first_video)

    req2 = urllib.request.Request(first_video, headers=headers)
    with urllib.request.urlopen(req2, timeout=10) as r2:
        html2 = r2.read().decode('utf-8', errors='ignore')
        # find hd mp4 link
        mp4_links = re.findall(r'https://videos\.pexels\.com/video-files/[^\s"\'<>]+\.mp4', html2)
        hd_links = [m for m in mp4_links if '1080' in m or 'hd' in m or '720' in m]
        chosen = hd_links[0] if hd_links else (mp4_links[0] if mp4_links else None)
        print("Selected HD MP4:", chosen)
        
        if chosen:
            test_out = Path("test_pexels_clip.mp4")
            urllib.request.urlretrieve(chosen, str(test_out))
            print(f"Downloaded test clip! Size: {test_out.stat().st_size} bytes")

if __name__ == '__main__':
    test_download_pexels('snow forest aerial')
