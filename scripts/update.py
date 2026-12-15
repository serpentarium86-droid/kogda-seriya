# Собирает data.json с датами серий из TVmaze (tvmaze.com, данные CC BY-SA).
#   python scripts/update.py             — обновить даты
#   python scripts/update.py --discover  — ещё и подобрать новые сериалы на ближайшую неделю (auto.json)
import json, re, sys, time, html, datetime, urllib.request

def get(url):
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'kogda-seriya-site'})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            time.sleep(0.6)  # TVmaze: не больше 20 запросов за 10 секунд
            return data
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(5 * (i + 1))
        except Exception:
            time.sleep(5 * (i + 1))
    return None

def load(path, default):
    try: return json.load(open(path, encoding='utf-8'))
    except FileNotFoundError: return default

def kind(s):
    if s.get('type') == 'Animation':
        return {'Japanese': 'Аниме', 'Chinese': 'Дунхуа'}.get(s.get('language'), 'Мультсериал')
    return 'Сериал'

def ru_title(sid, fallback):
    for a in get(f'https://api.tvmaze.com/shows/{sid}/akas') or []:
        if (a.get('country') or {}).get('code') == 'RU':
            return a['name']
    return fallback

def popular_enough(s):
    if s.get('type') not in ('Scripted', 'Animation') or not s.get('image'):
        return False
    if s.get('name') in ('EastEnders', 'Coronation Street', 'Emmerdale', 'Hollyoaks', 'Neighbours'):
        return False
    if len((s.get('schedule') or {}).get('days') or []) >= 5:
        return False  # ежедневные мыльные оперы и ток-шоу пропускаем
    w, lang = s.get('weight') or 0, s.get('language')
    if lang == 'Russian': return w >= 30
    if lang == 'Japanese': return s['type'] == 'Animation' and w >= 70
    if lang == 'Chinese': return s['type'] == 'Animation' and w >= 60
    if lang == 'Korean': return w >= 90
    if lang == 'English': return w >= 95
    return w >= 97

def discover(manual_ids, limit=45):
    today = datetime.date.today()
    found = {}
    for d in range(8):
        day = (today + datetime.timedelta(days=d)).isoformat()
        for url in (f'https://api.tvmaze.com/schedule/web?date={day}',
                    f'https://api.tvmaze.com/schedule?country=US&date={day}',
                    f'https://api.tvmaze.com/schedule?country=GB&date={day}',
                    f'https://api.tvmaze.com/schedule?country=RU&date={day}',
                    f'https://api.tvmaze.com/schedule?country=JP&date={day}',
                    f'https://api.tvmaze.com/schedule?country=CN&date={day}'):
            for e in get(url) or []:
                s = e.get('show') or (e.get('_embedded') or {}).get('show')
                if s and s['id'] not in manual_ids and popular_enough(s):
                    found[s['id']] = s
    best = sorted(found.values(), key=lambda s: -(s.get('weight') or 0))[:limit]
    old = {a['tvmaze']: a for a in load('auto.json', [])}
    auto = []
    for s in best:
        title = old[s['id']]['title'] if s['id'] in old else ru_title(s['id'], s['name'])
        auto.append({'tvmaze': s['id'], 'title': title, 'type': kind(s)})
    json.dump(auto, open('auto.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('auto:', len(auto))

manual = load('shows.json', [])
if '--discover' in sys.argv:
    discover({m['tvmaze'] for m in manual})
cfgs, seen = [], set()
for c in manual + load('auto.json', []):
    if c['tvmaze'] not in seen:
        seen.add(c['tvmaze']); cfgs.append(c)

now = datetime.datetime.now(datetime.timezone.utc)
cutoff = (now - datetime.timedelta(days=14)).isoformat()
out = []
for cfg in cfgs:
    s = get(f"https://api.tvmaze.com/shows/{cfg['tvmaze']}?embed=episodes")
    if not s: continue
    eps = [e for e in s['_embedded']['episodes'] if e.get('airstamp')]
    if not eps: continue
    upcoming = [e for e in eps if e['airstamp'] > now.isoformat()]
    season = (upcoming[0] if upcoming else eps[-1])['season']
    eps = [e for e in eps if e['season'] == season]
    if not upcoming and eps[-1]['airstamp'] < cutoff:
        continue  # сезон давно закончился — не показываем
    ch = s.get('network') or s.get('webChannel') or {}
    has_time = bool((s.get('schedule') or {}).get('time'))
    out.append({
        'id': re.sub('[^a-z0-9]+', '-', s['name'].lower()).strip('-') or str(s['id']),
        'tvmaze': s['id'], 'url': s.get('url', ''),
        'title': cfg.get('title') or s['name'], 'orig': s['name'],
        'type': cfg.get('type') or kind(s), 'platform': cfg.get('platform') or ch.get('name', ''),
        'season': season, 'poster': cfg.get('poster') or (s.get('image') or {}).get('medium') or '',
        'about': cfg.get('about', ''),
        'ru': bool(cfg.get('dub')) or s.get('language') == 'Russian',
        'eps': [dict({'n': e['number'] or i + 1, 'at': e['airstamp']},
                     **({} if (e.get('airtime') or has_time) else {'nt': 1}))
                for i, e in enumerate(eps)],
    })
json.dump({'updated': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'series': out},
          open('data.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('series:', len(out))
