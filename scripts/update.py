# Собирает data.json из shows.json, беря даты серий с TVmaze (tvmaze.com, CC BY-SA).
import json, re, time, urllib.request, html

def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'kogda-seriya'}), timeout=30) as r:
                return json.load(r)
        except Exception as e:
            if i == 3: raise
            time.sleep(3)

shows = json.load(open('shows.json', encoding='utf-8'))
out = []
for cfg in shows:
    s = get(f"https://api.tvmaze.com/shows/{cfg['tvmaze']}?embed=episodes")
    time.sleep(0.6)
    eps = [e for e in s['_embedded']['episodes'] if e.get('airstamp')]
    if not eps: continue
    now = time.strftime('%Y-%m-%dT%H:%M:%S')
    upcoming = [e for e in eps if e['airstamp'][:19] > now]
    season = (upcoming[0] if upcoming else eps[-1])['season']
    eps = [e for e in eps if e['season'] == season]
    ch = s.get('network') or s.get('webChannel') or {}
    about = cfg.get('about') or html.unescape(re.sub('<[^>]+>', '', s.get('summary') or '')).strip()
    out.append({
        'id': re.sub('[^a-z0-9]+', '-', s['name'].lower()).strip('-') or str(s['id']),
        'tvmaze': s['id'], 'title': cfg.get('title') or s['name'], 'orig': s['name'],
        'type': cfg.get('type', 'Сериал'), 'platform': cfg.get('platform') or ch.get('name', ''),
        'season': season, 'poster': cfg.get('poster') or ((s.get('image') or {}).get('medium') or ''),
        'about': about, 'lang': s.get('language'),
        'eps': [dict({'n': e['number'] or i + 1, 'at': e['airstamp']}, **({} if (e.get('airtime') or s.get('schedule', {}).get('time')) else {'nt': 1})) for i, e in enumerate(eps)],
    })
json.dump({'updated': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'series': out},
          open('data.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('series:', len(out))
