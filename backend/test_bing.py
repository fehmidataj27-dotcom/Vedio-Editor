import urllib.request
import urllib.parse
import re

def test_bing_images(query):
    url = f"https://www.bing.com/images/search?q={urllib.parse.quote(query)}&form=HDRSC2&first=1"
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            html = r.read().decode('utf-8', errors='ignore')
            murls = re.findall(r'murl&quot;:&quot;(http[^&]+)&quot;', html)
            print(f"Bing images for '{query}': found {len(murls)} direct HD URLs")
            for u in murls[:3]:
                print('  Direct HD Image:', u)
    except Exception as e:
        print('Bing error:', e)

if __name__ == '__main__':
    test_bing_images('Finland Russia border detailed political map National Geographic')
    test_bing_images('Saint Petersburg Russia Winter Palace aerial 4k')
    test_bing_images('Sweden Russia war 1808 history battle Finland')
