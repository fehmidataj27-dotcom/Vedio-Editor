import urllib.request
import re

url = "https://www.pexels.com/video/soldiers-marching-while-holding-gun-9466137/"
headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
req = urllib.request.Request(url, headers=headers)
with urllib.request.urlopen(req, timeout=10) as r:
    html = r.read().decode('utf-8', errors='ignore')
    # search for video files or download links
    mp4s = re.findall(r'https://[^"\'<>\s]+\.mp4[^"\'<>\s]*', html)
    print('Found mp4s:', len(mp4s))
    for m in list(dict.fromkeys(mp4s))[:4]:
        print('  MP4 URL:', m[:100])
