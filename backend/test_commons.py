import urllib.request
import urllib.parse
import json

def test_commons(query):
    endpoint = 'https://commons.wikimedia.org/w/api.php'
    params = {
        'action': 'query',
        'generator': 'search',
        'gsrsearch': f'{query} filetype:bitmap',
        'gsrlimit': 5,
        'prop': 'imageinfo',
        'iiprop': 'url|size|extmetadata',
        'iiurlwidth': 1920,
        'format': 'json'
    }
    url = f"{endpoint}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={'User-Agent': 'AutoCutStudio/1.0 (contact@autocut.ai)'})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
            pages = data.get('query', {}).get('pages', {})
            print(f"Commons Query '{query}': found {len(pages)} files")
            for pid, page in list(pages.items())[:2]:
                ii = page.get('imageinfo', [{}])[0]
                print('  Title:', page.get('title'))
                print('  URL:', ii.get('thumburl') or ii.get('url'))
                print('  Size:', f"{ii.get('thumbwidth')}x{ii.get('thumbheight')}")
    except Exception as e:
        print('Error:', e)

if __name__ == '__main__':
    test_commons('Finland Russia border map')
    test_commons('Saint Petersburg Winter Palace')
    test_commons('NATO soldiers military training')
