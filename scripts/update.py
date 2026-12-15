# Собирает data.json с датами серий из TVmaze (tvmaze.com, данные CC BY-SA).
#   python scripts/update.py             — обновить даты
#   python scripts/update.py --discover  — ещё и подобрать новые сериалы на ближайшую неделю (auto.json)
import json, re, sys, time, html, datetime, urllib.request, urllib.parse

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

WUA = 'KogdaSeriyaBuild/1.0 (https://www.mediawiki.org/wiki/API:Etiquette)'

def wget(url, params):
    url = url + '?' + urllib.parse.urlencode(params)
    for i in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': WUA, 'Accept': 'application/sparql-results+json, application/json'})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            time.sleep(int(e.headers.get('retry-after') or 10 * (i + 1)))
        except Exception:
            time.sleep(10 * (i + 1))
    return None

def sparql(q):
    d = wget('https://query.wikidata.org/sparql', {'query': q, 'format': 'json'})
    return d['results']['bindings'] if d else []

def wiki_posters(links):
    # links: список ссылок на статьи Википедии -> {ссылка: картинка}
    out = {}
    for host in ('en.wikipedia.org', 'ru.wikipedia.org'):
        titles = {urllib.parse.unquote(l.split('/wiki/')[1]).replace('_', ' '): l for l in links if f'//{host}/' in l}
        names = list(titles)
        for i in range(0, len(names), 40):
            d = wget(f'https://{host}/w/api.php', {'action': 'query', 'prop': 'pageimages', 'titles': '|'.join(names[i:i+40]),
                     'pithumbsize': 400, 'pilicense': 'any', 'format': 'json', 'redirects': 1, 'formatversion': 2})
            if not d: continue
            back = {}
            for n in d['query'].get('normalized', []) + d['query'].get('redirects', []):
                back[n['to']] = back.get(n['from'], n['from'])
            for pg in d['query']['pages']:
                src = (pg.get('thumbnail') or {}).get('source')
                if src: out[titles.get(back.get(pg['title'], pg['title']))] = src.split('?')[0]
            time.sleep(1)
    return out

FILMS_Q = '''SELECT ?film ?date ?place ?ru ?en ?ruwiki ?enwiki WHERE {
  VALUES ?type { wd:Q11424 wd:Q202866 wd:Q29168811 }
  ?film wdt:P31 ?type ; wikibase:sitelinks ?links .
  ?film p:P577 ?st . ?st ps:P577 ?date .
  FILTER(?date >= "%s"^^xsd:dateTime && ?date < "%s"^^xsd:dateTime)
  OPTIONAL { ?st pq:P291 ?place }
  BIND(EXISTS { ?film wdt:P495 wd:Q159 } AS ?rus)
  FILTER(?links >= 12 || (?rus && ?links >= 2))
  OPTIONAL { ?film rdfs:label ?ru FILTER(lang(?ru)="ru") }
  OPTIONAL { ?film rdfs:label ?en FILTER(lang(?en)="en") }
  OPTIONAL { ?ruwiki schema:about ?film ; schema:isPartOf <https://ru.wikipedia.org/> }
  OPTIONAL { ?enwiki schema:about ?film ; schema:isPartOf <https://en.wikipedia.org/> }
}'''

def movies():
    # Фильмы с премьерой от «2 недели назад» до «+3 месяца» (Викиданные, CC0), постеры из Википедии.
    today = datetime.date.today()
    rows = sparql(FILMS_Q % ((today - datetime.timedelta(days=14)).isoformat() + 'T00:00:00Z',
                             (today + datetime.timedelta(days=92)).isoformat() + 'T00:00:00Z'))
    films = {}
    for b in rows:
        q = b['film']['value'].rsplit('/', 1)[-1]
        f = films.setdefault(q, {'q': q, 'ru': b.get('ru', {}).get('value'), 'en': b.get('en', {}).get('value'),
                                 'link': b.get('ruwiki', {}).get('value') or b.get('enwiki', {}).get('value'),
                                 'enwiki': b.get('enwiki', {}).get('value'), 'ruwiki': b.get('ruwiki', {}).get('value'), 'dates': []})
        f['dates'].append((b['date']['value'][:10], b.get('place', {}).get('value', '').rsplit('/', 1)[-1]))
    links = [l for f in films.values() for l in (f['enwiki'], f['ruwiki']) if l]
    posters = wiki_posters(links)
    out = []
    for f in films.values():
        poster = posters.get(f['enwiki']) or posters.get(f['ruwiki'])
        title = f['ru'] or f['en']
        if not poster or not title: continue  # без обложки не показываем
        ds = sorted(f['dates'])
        rus = [d for d, p in ds if p == 'Q159']
        world = [d for d, p in ds if p in ('Q30', '')] or [d for d, p in ds]
        date, where = (rus[0], 'в России') if rus else (world[0], 'мировая премьера')
        out.append({'id': 'film-' + f['q'].lower(), 'title': title, 'orig': f['en'] or '', 'type': 'Кино',
                    'platform': where, 'season': 0, 'poster': poster, 'about': '', 'ru': bool(rus),
                    'url': f['link'] or f'https://www.wikidata.org/wiki/{f["q"]}',
                    'eps': [{'n': 0, 'at': date + 'T09:00:00+00:00', 'nt': 1}]})
    json.dump(out, open('movies.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('movies:', len(out))

def ru_labels(tvmaze_ids):
    # Русские названия сериалов из Викиданных по коду TVmaze (P8600)
    if not tvmaze_ids: return {}
    vals = ' '.join(f'"{i}"' for i in tvmaze_ids)
    rows = sparql('SELECT ?id ?ru WHERE { VALUES ?id { %s } ?s wdt:P8600 ?id ; rdfs:label ?ru FILTER(lang(?ru)="ru") }' % vals)
    return {int(b['id']['value']): b['ru']['value'] for b in rows}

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
        auto.append({'tvmaze': s['id'], 'title': title, 'type': kind(s), 'orig': s['name']})
    wd = ru_labels([a['tvmaze'] for a in auto if a['title'] == a['orig']])
    for a in auto:
        if a['tvmaze'] in wd: a['title'] = wd[a['tvmaze']]
    json.dump(auto, open('auto.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('auto:', len(auto))

manual = load('shows.json', [])
if '--discover' in sys.argv:
    discover({m['tvmaze'] for m in manual})
    movies()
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
    if not (cfg.get('poster') or s.get('image')):
        continue  # без обложки не показываем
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
out += [m for m in load('movies.json', []) if m['eps'][0]['at'] >= cutoff]
json.dump({'updated': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'series': out},
          open('data.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('series:', len(out))
