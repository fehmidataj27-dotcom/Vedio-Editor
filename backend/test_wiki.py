import urllib.request
import urllib.parse
import json

def search_wiki(query):
    search_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query)}&format=json&srlimit=3"
    headers = {'User-Agent': 'AutoCutStudio/1.0 (contact@autocut.ai)'}
    req = urllib.request.Request(search_url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read().decode('utf-8'))
        hits = data.get('query', {}).get('search', [])
        if not hits:
            print('No hits for:', query)
            return []
        titles = '|'.join([h['title'] for h in hits])
        print(f"Query '{query}' matched:", [h['title'] for h in hits])

    img_url = f"https://en.wikipedia.org/w/api.php?action=query&titles={urllib.parse.quote(titles)}&prop=pageimages&format=json&pithumbsize=1920"
    req2 = urllib.request.Request(img_url, headers=headers)
    with urllib.request.urlopen(req2, timeout=10) as r:
        img_data = json.loads(r.read().decode('utf-8'))
        pages = img_data.get('query', {}).get('pages', {})
        results = []
        for pid, p in pages.items():
            thumb = p.get('thumbnail', {}).get('source')
            if thumb:
                print('  Found HD image for', p.get('title'), ':', thumb[:80])
                results.append({'title': p.get('title'), 'url': thumb})
        return results

if __name__ == '__main__':
    search_wiki('Finland Russia border map geography')
    search_wiki('Saint Petersburg city population')
    search_wiki('Sweden Russia 1808 invaded Finland ports')
    search_wiki('Napoleon Tsar Alexander treaty alliance')
