# Собирает data.json с датами серий из TVmaze (tvmaze.com, данные CC BY-SA).
#   python scripts/update.py             — обновить даты
#   python scripts/update.py --discover  — ещё и подобрать новые сериалы на ближайшую неделю (auto.json)
import json, os, re, sys, time, html, datetime, urllib.request, urllib.parse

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
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': WUA, 'Accept': 'application/sparql-results+json, application/json'})
            with urllib.request.urlopen(req, timeout=70) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            time.sleep(min(max(int(e.headers.get('retry-after') or 0), 65 if e.code == 429 else 10), 120))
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

DATES_Q = '''SELECT ?film ?date ?place WHERE {
  VALUES ?film { %s }
  ?film p:P577 ?st . ?st ps:P577 ?date .
  OPTIONAL { ?st pq:P291 ?place }
}'''

def all_dates(qids):
    # Все даты выхода фильмов (не только в окне), чтобы не выдать поздний прокат в одной стране за премьеру
    out = {}
    for i in range(0, len(qids), 150):
        for b in sparql(DATES_Q % ' '.join('wd:' + q for q in qids[i:i+150])) or []:
            q = b['film']['value'].rsplit('/', 1)[-1]
            out.setdefault(q, []).append((b['date']['value'][:10], b.get('place', {}).get('value', '').rsplit('/', 1)[-1]))
    return out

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
    full = all_dates(list(films))
    start = (today - datetime.timedelta(days=14)).isoformat()
    links = [l for f in films.values() for l in (f['enwiki'], f['ruwiki']) if l]
    posters = wiki_posters(links)
    out = []
    for f in films.values():
        poster = posters.get(f['enwiki']) or posters.get(f['ruwiki'])
        title = f['ru'] or f['en']
        if not poster or not title: continue  # без обложки не показываем
        ds = sorted(f['dates'])
        rus = [d for d, p in ds if p == 'Q159']
        if rus:
            date, where = rus[0], 'в России'
        else:
            # мировая премьера = самый ранний выход в США или без страны (иначе самый ранний вообще) за всю историю фильма
            allds = sorted(full.get(f['q']) or ds)
            world = [d for d, p in allds if p in ('Q30', '')] or [d for d, p in allds]
            if world[0] < start: continue  # фильм уже вышел раньше, а в окне только прокат в отдельной стране
            date, where = world[0], 'мировая премьера'
        out.append({'id': 'film-' + f['q'].lower(), 'title': title, 'orig': f['en'] or '', 'type': 'Кино',
                    'platform': where, 'season': 0, 'poster': poster, 'about': '', 'ru': bool(rus),
                    'url': f['link'] or f'https://www.wikidata.org/wiki/{f["q"]}',
                    'eps': [{'n': 0, 'at': date + 'T09:00:00+00:00', 'nt': 1}]})
    json.dump(out, open('movies.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('movies:', len(out))

def wiki_extracts(host, titles):
    # Первые 2-3 предложения статьи Википедии (CC BY-SA)
    out = {}
    for i in range(0, len(titles), 20):
        d = wget(f'https://{host}/w/api.php', {'action': 'query', 'prop': 'extracts', 'exintro': 1, 'explaintext': 1,
                 'exsentences': 3, 'exlimit': 20, 'titles': '|'.join(titles[i:i+20]), 'format': 'json', 'redirects': 1, 'formatversion': 2})
        if not d: continue
        back = {}
        for n in d['query'].get('normalized', []) + d['query'].get('redirects', []):
            back[n['to']] = back.get(n['from'], n['from'])
        for pg in d['query']['pages']:
            t = re.sub(r'\s*\([^()]*\)', '', (pg.get('extract') or '')).strip()
            t = re.sub(r'\s+', ' ', t)
            if len(t) > 40: out[back.get(pg['title'], pg['title'])] = t[:600]
        time.sleep(1)
    return out

def ru_list(qids_by_key):
    return ', '.join(qids_by_key[:4])

DESC_Q = '''SELECT ?item ?key ?ruwiki ?desc WHERE {
  %s
  OPTIONAL { ?ruwiki schema:about ?item ; schema:isPartOf <https://ru.wikipedia.org/> }
  OPTIONAL { ?item schema:description ?desc FILTER(lang(?desc)="ru") }
}'''

FACTS_Q = '''SELECT ?item ?p ?l WHERE {
  VALUES ?item { %s }
  VALUES ?p { wdt:P136 wdt:P57 wdt:P161 }
  ?item ?p ?v . ?v rdfs:label ?l FILTER(lang(?l)="ru")
}'''

def describe(keys):
    # keys: ['tv:123', 'film:Q42'] -> {key: русское описание}. Сначала Википедия, иначе собираем из Викиданных.
    tv = [k[3:] for k in keys if k.startswith('tv:')]
    films = [k[5:] for k in keys if k.startswith('film:')]
    kps = [k[3:] for k in keys if k.startswith('kp:')]
    parts = []
    if tv: parts.append('{ VALUES ?key { %s } ?item wdt:P8600 ?key . }' % ' '.join(f'"{x}"' for x in tv))
    if kps: parts.append('{ VALUES ?kp { %s } ?item wdt:P2603 ?kp . BIND(CONCAT("kp", ?kp) AS ?key) }' % ' '.join(f'"{x}"' for x in kps))
    if films: parts.append('{ VALUES ?item { %s } BIND(STRAFTER(STR(?item), "entity/") AS ?key) }' % ' '.join(f'wd:{x}' for x in films))
    rows = sparql(DESC_Q % ' UNION '.join(parts)) if parts else []
    info = {}
    for b in rows:
        v = b['key']['value']
        k = 'kp:' + v[2:] if v.startswith('kp') else ('tv:' if v.isdigit() else 'film:') + v
        info[k] = b
    titles = {urllib.parse.unquote(b['ruwiki']['value'].split('/wiki/')[1]).replace('_', ' '): k for k, b in info.items() if 'ruwiki' in b}
    ext = wiki_extracts('ru.wikipedia.org', list(titles))
    out = {}
    for t, k in titles.items():
        if t in ext: out[k] = {'text': ext[t], 'src': 'https://ru.wikipedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_'))}
    rest = [k for k in info if k not in out]
    facts = {}
    if rest:
        items = ' '.join('wd:' + info[k]['item']['value'].rsplit('/', 1)[-1] for k in rest)
        for r in sparql(FACTS_Q % items):
            f = facts.setdefault(r['item']['value'], {})
            f.setdefault(r['p']['value'].rsplit('/', 1)[-1], []).append(r['l']['value'])
    for k in rest:
        b = info[k]; f = facts.get(b['item']['value'], {})
        g, d, a = f.get('P136', [])[:3], f.get('P57', [])[:2], f.get('P161', [])[:4]
        parts = []
        desc = b.get('desc', {}).get('value', '')
        if desc: parts.append(desc[0].upper() + desc[1:] + '.')
        if g: parts.append('Жанр: ' + ', '.join(g) + '.')
        if d: parts.append('Режиссёр: ' + ', '.join(d) + '.')
        if a: parts.append('В ролях: ' + ', '.join(a) + '.')
        if len(parts) >= 2 or (parts and len(parts[0]) > 40):
            out[k] = {'text': ' '.join(parts), 'src': b['item']['value'].replace('http://', 'https://')}
    return out

MONTHS = ['JANUARY', 'FEBRUARY', 'MARCH', 'APRIL', 'MAY', 'JUNE', 'JULY', 'AUGUST', 'SEPTEMBER', 'OCTOBER', 'NOVEMBER', 'DECEMBER']

def kp_premieres():
    # Премьеры в кинотеатрах России (kinopoiskapiunofficial.tech). Ключ берётся из секрета KP_API_KEY.
    key = os.environ.get('KP_API_KEY')
    if not key:
        return None
    today = datetime.date.today()
    lo, hi = (today - datetime.timedelta(days=14)).isoformat(), (today + datetime.timedelta(days=92)).isoformat()
    out, seen = [], set()
    for m in range(-1, 3):
        y, mo = today.year + (today.month - 1 + m) // 12, (today.month - 1 + m) % 12
        req = urllib.request.Request(f'https://kinopoiskapiunofficial.tech/api/v2.2/films/premieres?year={y}&month={MONTHS[mo]}',
                                     headers={'X-API-KEY': key, 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                items = json.load(r).get('items', [])
        except Exception as e:
            print('kinopoisk error:', e); return None
        for x in items:
            d = x.get('premiereRu') or ''
            if not (lo <= d <= hi) or not x.get('posterUrlPreview') or x['kinopoiskId'] in seen:
                continue
            seen.add(x['kinopoiskId'])
            genres = [g['genre'] for g in x.get('genres', [])]
            out.append({'id': f"kp-{x['kinopoiskId']}", 'kp': x['kinopoiskId'], 'title': x.get('nameRu') or x.get('nameEn'),
                        'orig': x.get('nameEn') or '', 'type': 'Кино', 'platform': 'в кинотеатрах России', 'season': 0,
                        'poster': x['posterUrlPreview'], 'about': '', 'ru': True, 'genres': genres[:3],
                        'url': f"https://www.kinopoisk.ru/film/{x['kinopoiskId']}/",
                        'eps': [{'n': 0, 'at': d + 'T09:00:00+00:00', 'nt': 1}]})
        time.sleep(0.5)
    return out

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
        'title': re.sub(r'\s*\((теле|мульт)?сериал[^)]*\)$', '', cfg.get('title') or s['name']), 'orig': s['name'],
        'type': cfg.get('type') or kind(s), 'platform': cfg.get('platform') or ch.get('name', ''),
        'season': season, 'poster': cfg.get('poster') or (s.get('image') or {}).get('medium') or '',
        'about': cfg.get('about', ''),
        'ru': bool(cfg.get('dub')) or s.get('language') == 'Russian',
        'eps': [dict({'n': e['number'] or i + 1, 'at': e['airstamp']},
                     **({} if (e.get('airtime') or has_time) else {'nt': 1}))
                for i, e in enumerate(eps)],
    })
kp = kp_premieres()
if kp is not None:
    json.dump(kp, open('premieres.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
kp = [m for m in load('premieres.json', []) if m['eps'][0]['at'] >= cutoff]
norm = lambda t: re.sub(r'[^а-яёa-z0-9]', '', (t or '').lower())
# Фильмы, добавленные вручную через админку: они важнее найденных автоматически
films = [{'id': 'film-' + f['q'].lower(), 'title': f['title'], 'orig': f.get('orig', ''), 'type': 'Кино',
          'platform': 'в России' if f.get('ru') else 'мировая премьера', 'season': 0, 'poster': f['poster'],
          'about': f.get('about', ''), 'ru': bool(f.get('ru')), 'url': f.get('url') or f"https://www.wikidata.org/wiki/{f['q']}",
          'eps': [{'n': 0, 'at': f['date'] + 'T09:00:00+00:00', 'nt': 1}]} for f in load('films.json', [])]
film_ids = {f['id'] for f in films}
film_names = {norm(n) for f in films for n in (f['title'], f['orig'])} - {''}
is_new = lambda m: m['id'] not in film_ids and norm(m['title']) not in film_names and norm(m['orig']) not in film_names
kp = [m for m in kp if is_new(m)]
out += [f for f in films if f['eps'][0]['at'] >= cutoff]
kp_names = {norm(m['title']) for m in kp} | {norm(m['orig']) for m in kp if m['orig']}
out += kp + [m for m in load('movies.json', []) if m['eps'][0]['at'] >= cutoff
             and is_new(m) and norm(m['title']) not in kp_names and norm(m['orig']) not in kp_names]
# Описания на русском: кэш about.json, новые ищем в Википедии/Викиданных
cache = load('about.json', {})
need = [f"kp:{x['kp']}" if x.get('kp') else ('film:' + x['id'][5:].upper()) if x['type'] == 'Кино' else f"tv:{x['tvmaze']}" for x in out]
missing = [k for k in need if k not in cache or (cache[k] is None and '--discover' in sys.argv)]
if missing:
    found = describe(missing)
    for k in missing: cache[k] = found.get(k)
    json.dump(cache, open('about.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for x, k in zip(out, need):
    if not x.get('about') and cache.get(k):
        x['about'] = cache[k]['text']; x['about_src'] = cache[k]['src']
# Правки из админки для того, что сайт подобрал сам: {id: {title, type, about, ru, poster, platform, date}}
edits, manual_ids = load('edits.json', {}), {m['tvmaze'] for m in manual}
for x in out:
    ed = edits.get(x['id'])
    if not ed or x.get('tvmaze') in manual_ids or x['id'] in film_ids: continue
    x.update({k: ed[k] for k in ('title', 'type', 'about', 'ru', 'poster', 'platform') if k in ed})
    if ed.get('date') and x['type'] == 'Кино': x['eps'][0]['at'] = ed['date'] + 'T09:00:00+00:00'
    if ed.get('about_src') == '' or not x['about']: x.pop('about_src', None)
hidden = set(load('hide.json', []))  # скрытые через админку
out = [x for x in out if x['id'] not in hidden]
json.dump({'updated': now.strftime('%Y-%m-%dT%H:%M:%SZ'), 'series': out},
          open('data.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('series:', len(out))
