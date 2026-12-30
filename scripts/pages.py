#!/usr/bin/env python3
"""Собирает статические страницы для поисковиков из data.json:
s/<id>/index.html — страница каждого сериала и фильма,
podborki/<имя>/index.html — подборки (неделя, новые сезоны, кино по месяцам),
s/index.html — каталог, sitemap.xml и robots.txt.
Запускается в GitHub Action после update.py. Только стандартная библиотека."""
import html, json, os, shutil
from urllib.parse import urlencode
from datetime import datetime, timedelta, timezone

MSK = timezone(timedelta(hours=3))
MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля',
          'августа', 'сентября', 'октября', 'ноября', 'декабря']
WD = ['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс']
OUT = 's'
POD = 'podborki'


def site_url():
    if os.path.exists('CNAME'):
        return 'https://' + open('CNAME').read().strip().strip('/') + '/'
    repo = os.environ.get('GITHUB_REPOSITORY', 'serpentarium86-droid/kogda-seriya')
    owner, name = repo.split('/')
    return f'https://{owner.lower()}.github.io/{name}/'


def load(path, default):
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return default


e = lambda v: html.escape(str(v or ''), quote=True)


def day(dt):
    return f'{dt.day} {MONTHS[dt.month - 1]} {dt.year}'


def when(ep):
    dt = datetime.fromisoformat(ep['at']).astimezone(MSK)
    s = f'{WD[dt.weekday()]}, {day(dt)}'
    return s if ep.get('nt') else f'{s}, {dt:%H:%M} МСК'


def is_movie(x):
    return x['type'] == 'Кино'


def kind_ru(x):
    return {'Сериал': 'сериал', 'Мультсериал': 'мультсериал', 'Аниме': 'аниме',
            'Дунхуа': 'дунхуа', 'Кино': 'фильм'}.get(x['type'], 'сериал')


CSS = """:root{color-scheme:light dark;--bg:light-dark(#fff,#111418);--bg2:light-dark(#f3f4f6,#1b1f25);--ink:light-dark(#111418,#f2f3f5);--mute:light-dark(#646b78,#9aa3b2);--line:light-dark(#e6e8ec,#272c34);--acc:#e8173f}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Manrope,system-ui,sans-serif}
a{color:inherit}.wrap{max-width:760px;margin:0 auto;padding:0 16px}
header{border-bottom:1px solid var(--line);padding:14px 0}.logo{font-weight:800;font-size:20px;text-decoration:none}.logo b{color:var(--acc)}
h1{font-size:26px;line-height:1.2;margin:20px 0 6px}h2{font-size:19px;margin:26px 0 10px}
.sub,.note{color:var(--mute)}.note{font-size:13px}
.top{display:flex;gap:16px;align-items:flex-start}.top img{width:130px;aspect-ratio:2/3;object-fit:cover;border-radius:12px;flex:none;background:var(--bg2)}
.next{background:var(--bg2);border-radius:14px;padding:14px 16px;margin:16px 0}.next b{color:var(--acc)}
.eps{list-style:none;padding:0;margin:0}.eps li{display:flex;justify-content:space-between;gap:12px;padding:10px 0;border-bottom:1px solid var(--line)}.eps .past{color:var(--mute)}
.btn{display:inline-block;background:var(--acc);color:#fff;font-weight:800;text-decoration:none;border-radius:10px;padding:12px 18px;margin:6px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:12px}.grid a{text-decoration:none;font-size:14px;font-weight:600}.grid img{width:100%;aspect-ratio:2/3;object-fit:cover;border-radius:10px;background:var(--bg2);display:block;margin-bottom:4px}
.list a{display:block;padding:9px 0;border-bottom:1px solid var(--line);text-decoration:none}.list span{color:var(--mute);font-size:14px}
.acts{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}.acts button{flex:1;min-height:44px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--ink);font:inherit;font-weight:700;padding:0 14px;cursor:pointer;white-space:nowrap}.cd{font-weight:800;margin-top:4px}
.rows h3{font-size:16px;margin:18px 0 4px}.rows a,.rows .r{display:flex;gap:12px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line);text-decoration:none}.rows img{width:48px;height:72px;object-fit:cover;border-radius:7px;background:var(--bg2);flex:none}.rows span{color:var(--mute);font-size:14px;min-width:0}.rows b{display:block;color:var(--ink);font-size:16px;line-height:1.3}
.links{display:flex;flex-wrap:wrap;gap:8px}.links a{background:var(--bg2);border-radius:10px;padding:10px 14px;text-decoration:none;font-weight:600}
footer{border-top:1px solid var(--line);margin-top:30px;padding:20px 0;color:var(--mute);font-size:13px}
.tgb{display:flex;align-items:center;justify-content:center;gap:10px;min-height:48px;margin:0 0 14px;padding:8px 16px;border-radius:10px;background:#1b75a8;color:#fff;font-size:15px;font-weight:700;text-decoration:none}.tgb svg{flex:none}"""

LOCAL_JS = """<script>for(const el of document.querySelectorAll('[data-at]')){const d=new Date(el.dataset.at);if(isNaN(d))continue;
const o={weekday:'short',day:'numeric',month:'long'};if(!el.dataset.nt)Object.assign(o,{hour:'2-digit',minute:'2-digit'});
el.textContent=d.toLocaleString('ru-RU',o)}
const cd=document.querySelector('[data-cd]');if(cd){const f=()=>{const m=Math.floor((new Date(cd.dataset.cd)-Date.now())/6e4);cd.hidden=m<0;
cd.textContent='Осталось: '+[[Math.floor(m/1440),'дн'],[Math.floor(m/60)%24,'ч'],[m%60,'мин']].filter((x,i)=>x[0]||i===2).map(x=>x.join(' ')).join(' ')};f();setInterval(f,3e4)}</script>"""


def page(base, path, title, desc, body, image='', ld=None, depth=2, noindex=False):
    up = '../' * depth
    canon = base + path
    robots = '<meta name="robots" content="noindex,follow">' if noindex else ''
    ldj = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else ''
    img = f'<meta property="og:image" content="{e(image or base + "icons/og.png")}">'
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(canon)}">{robots}
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(canon)}">{img}
<meta property="og:site_name" content="Когда серия"><link rel="icon" href="{up}favicon.ico" sizes="48x48"><link rel="icon" href="{up}favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="{up}icons/apple-180.png"><link rel="manifest" href="{up}manifest.webmanifest"><style>{CSS}</style>{ldj}</head>
<body><header><div class="wrap"><a class="logo" href="{up}">Когда <b>серия</b></a></div></header>
<main class="wrap">{body}</main>
<footer><div class="wrap"><a class="tgb" href="https://t.me/kogdaseriya" target="_blank" rel="noopener"><svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true"><path d="M21.9 4.1 18.7 19c-.2 1-.9 1.300-1.700.8l-4.800-3.500-2.300 2.200c-.3.3-.5.5-1 .5l.3-4.900 8.900-8c.4-.3-.1-.5-.6-.2L6.500 12.800l-4.700-1.500c-1-.3-1-1 .2-1.500L20.500 2.700c.9-.3 1.600.2 1.400 1.400z"/></svg><span>Новые серии каждое утро в Telegram</span></a>Когда серия · даты выхода серий сериалов, аниме и премьер фильмов. <a href="{up}">Расписание на неделю</a> · <a href="{up}s/">Все сериалы и фильмы</a> · <a href="{up}podborki/">Подборки</a> · <a href="{up}privacy.html">Политика конфиденциальности</a><br>
Данные: TVmaze (CC BY-SA), Викиданные и Википедия (CC BY-SA), премьеры в России: Кинопоиск.</div></footer>
{LOCAL_JS}<script src="{up}actions.js"></script>
<script>if(!/^(localhost|127\\.)/.test(location.hostname)){{const s=screen;new Image().src='https://counter.yadro.ru/hit?r'+escape(document.referrer)+(s?';s'+s.width+'*'+s.height+'*'+(s.colorDepth||s.pixelDepth):'')+';u'+escape(location.href)+';h'+escape(document.title.substring(0,150))+';'+Math.random()}}</script>
</body></html>"""


def moment(ep):
    """Начало и конец события: на весь день, если точное время неизвестно, иначе час."""
    dt = datetime.fromisoformat(ep['at'])
    if ep.get('nt'):
        d = dt.astimezone(MSK).date()
        return f'{d:%Y%m%d}', f'{d + timedelta(days=1):%Y%m%d}'
    u = dt.astimezone(timezone.utc)
    return f'{u:%Y%m%dT%H%M%SZ}', f'{u + timedelta(hours=1):%Y%m%dT%H%M%SZ}'


def ev_name(x, ep):
    return f'{x["title"]}: премьера' if is_movie(x) else f'{x["title"]}: {ep["n"]} серия'


def ics(base, x, eps):
    esc = lambda s: s.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\n', ' ')
    out = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//kogdaseriya.ru//RU', 'CALSCALE:GREGORIAN']
    for i, ep in enumerate(eps):
        a, b = moment(ep)
        day_ev = ';VALUE=DATE' if ep.get('nt') else ''
        out += ['BEGIN:VEVENT', f'UID:{x["id"]}-{x.get("season") or 0}-{ep["n"]}-{i if is_movie(x) else ""}@kogdaseriya.ru',
                f'DTSTAMP:{a[:8]}T000000Z', f'DTSTART{day_ev}:{a}', f'DTEND{day_ev}:{b}', f'SUMMARY:{esc(ev_name(x, ep))}',
                f'URL:{base}{OUT}/{x["id"]}/', 'BEGIN:VALARM', 'ACTION:DISPLAY', f'DESCRIPTION:{esc(ev_name(x, ep))}',
                'TRIGGER:' + ('PT10H' if ep.get('nt') else 'PT0M'), 'END:VALARM', 'END:VEVENT']
    out.append('END:VCALENDAR')
    res = []
    for line in out:  # строки длиннее 75 байт переносятся с пробелом
        cur = ''
        for ch in line:
            if len((cur + ch).encode()) > 73:
                res.append(cur)
                cur = ' '
            cur += ch
        res.append(cur)
    return '\r\n'.join(res) + '\r\n'


def show_page(base, x, now, others):
    movie = is_movie(x)
    eps = sorted(x['eps'], key=lambda ep: ep['at'])
    fut = [ep for ep in eps if datetime.fromisoformat(ep['at']) > now - timedelta(hours=3)]
    nxt = fut[0] if fut else None
    t = x['title']
    orig = f' ({x["orig"]})' if x.get('orig') and x['orig'] != t else ''
    season = x.get('season') or 0
    if movie:
        d = day(datetime.fromisoformat(eps[0]['at']).astimezone(MSK)) if eps else ''
        title = f'«{t}» — дата выхода фильма{" в России" if x.get("kp") else ""}'
        desc = f'Фильм «{t}»{orig}: премьера {d}, {x.get("platform") or ""}. ' + (x.get('about') or '')[:120]
        h1 = f'«{t}»: дата выхода'
    else:
        ss = f' {season} сезона' if season else ''
        title = f'«{t}» — когда выйдет новая серия, даты выхода серий{ss}'
        if nxt:
            desc = f'{nxt["n"]} серия «{t}»{orig} выходит {day(datetime.fromisoformat(nxt["at"]).astimezone(MSK))}. Расписание всех серий{ss} и описание.'
        else:
            desc = f'Даты выхода серий «{t}»{orig}{ss}: расписание и описание.'
        h1 = f'«{t}»: когда выйдет новая серия'
    meta = ' · '.join(v for v in [x['type'], x.get('platform'), f'{season} сезон' if season and not movie else '',
                                    ', '.join(x.get('genres') or [])] if v)
    img = f'<img src="{e(x["poster"])}" alt="Постер «{e(t)}»" width="130" height="195">' if x.get('poster') else ''
    top = f'<div class="top">{img}<div><p class="sub" style="margin-top:0">{e(t + orig)}</p><p class="sub">{e(meta)}</p></div></div>'
    if movie:
        info = f'<div class="next">Премьера: <b>{e(when(eps[0]))}</b>{", " + e(x["platform"]) if x.get("platform") else ""}</div>' if eps else ''
        lst = ''
    else:
        if nxt:
            info = (f'<div class="next">Следующая серия: <b>{nxt["n"]} серия</b> — '
                    f'<span data-at="{e(nxt["at"])}"{" data-nt=1" if nxt.get("nt") else ""}>{e(when(nxt))}</span></div>')
        else:
            info = '<div class="next">Все объявленные серии сезона уже вышли.</div>'
        rows = ''.join(
            f'<li class="{"past" if datetime.fromisoformat(ep["at"]) < now else ""}"><span>{ep["n"]} серия</span>'
            f'<span data-at="{e(ep["at"])}"{" data-nt=1" if ep.get("nt") else ""}>{e(when(ep))}</span></li>' for ep in eps)
        lst = f'<h2>Расписание серий{f" {season} сезона" if season else ""}</h2><ul class="eps">{rows}</ul><p class="note">Время указано по Москве, а если открыть страницу в браузере — по вашему часовому поясу.</p>'
    up = [ep for ep in eps if datetime.fromisoformat(ep['at']) > now]
    if up:
        info = info[:-len('</div>')] + (f'<div class="cd" data-cd="{e(up[0]["at"])}" hidden></div></div>' if not up[0].get('nt') else '</div>')
    cal = ''
    if up:
        g = 'https://calendar.google.com/calendar/render?' + urlencode({
            'action': 'TEMPLATE', 'text': ev_name(x, up[0]), 'dates': '/'.join(moment(up[0])), 'details': f'{base}{OUT}/{x["id"]}/'})
        cal = f'<button type="button" data-cal="cal.ics" data-g="{e(g)}" data-film="{int(movie)}">В календарь</button>'
    acts = (f'<div class="acts">{cal}<button type="button" data-share="{e(t)}: {"дата выхода" if movie else "когда новая серия"}" '
            f'data-u="./">Поделиться</button>'
            f'<button type="button" data-watch="{e(t)}" data-kp="{x.get("kp") or ""}">Где смотреть</button></div>')
    k = kind_ru(x)
    what = 'фильме' if movie else {'сериал': 'сериале', 'мультсериал': 'мультсериале'}.get(k, k)
    about = f'<h2>О {what}</h2><p>{e(x["about"])}</p>' if x.get('about') else ''
    src = []
    if x.get('about_src'):
        src.append(f'<a href="{e(x["about_src"])}" rel="nofollow">{"Википедия" if "wikipedia" in x["about_src"] else "Викиданные"}</a>')
    if x.get('url'):
        src.append(f'<a href="{e(x["url"])}" rel="nofollow">{"Кинопоиск" if x.get("kp") else "TVmaze" if "tvmaze" in x["url"] else "Википедия"}</a>')
    srcs = f'<p class="note">Источники: {", ".join(src)}</p>' if src else ''
    app = f'<p><a class="btn" href="../../#s-{e(x["id"])}">Следить в «Когда серия»</a></p>'
    def card(o):
        im = f'<img src="{e(o["poster"])}" alt="" loading="lazy">' if o.get('poster') else ''
        return f'<a href="../{e(o["id"])}/">{im}{e(o["title"])}</a>'
    rel = ''.join(card(o) for o in others)
    rel = f'<h2>Также выходят на этой неделе</h2><div class="grid">{rel}</div>' if rel else ''
    ym = f'{msk(eps[0]):%Y-%m}' if movie and eps else ''
    if movie:
        more = (month_slug(ym), f'Все премьеры кино в {MON_IN[int(ym[5:]) - 1]} {ym[:4]}') if ym >= KINO_FROM else None
    else:
        more = ('anime-na-nedele', 'Все аниме на этой неделе') if x['type'] in ('Аниме', 'Дунхуа') else ('serialy-na-nedele', 'Все сериалы на этой неделе')
    if more:
        rel += f'<div class="links" style="margin-top:18px"><a href="../../{POD}/{more[0]}/">{more[1]}</a></div>'
    body = f'<h1>{e(h1)}</h1>{top}{info}{acts}{app}{lst}{about}{srcs}{rel}'
    if movie:
        ld = {'@context': 'https://schema.org', '@type': 'Movie', 'name': t, 'image': x.get('poster'),
              'description': x.get('about') or None, 'dateCreated': eps[0]['at'][:10] if eps else None}
    else:
        ld = {'@context': 'https://schema.org', '@type': 'TVSeries', 'name': t, 'alternateName': x.get('orig') or None,
              'image': x.get('poster'), 'description': x.get('about') or None,
              'containsSeason': {'@type': 'TVSeason', 'seasonNumber': season or None,
                                 'episode': [{'@type': 'TVEpisode', 'episodeNumber': ep['n'], 'datePublished': ep['at'][:10]} for ep in eps]}}
    ld = {k: v for k, v in ld.items() if v}
    return page(base, f'{OUT}/{x["id"]}/', title, desc.strip(), body, x.get('poster'), ld)


def sub(x):
    o = x.get('orig') if x.get('orig') and x['orig'] != x['title'] else ''
    return ' · '.join(v for v in [o, x.get('platform')] if v)


# ---------- подборки: podborki/<имя>/ ----------
MON_NOM = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь']
MON_IN = ['январе', 'феврале', 'марте', 'апреле', 'мае', 'июне', 'июле', 'августе', 'сентябре', 'октябре', 'ноябре', 'декабре']
MON_LAT = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentyabr', 'oktyabr', 'noyabr', 'dekabr']
WD_FULL = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']
KINO_FROM = '2027-01'  # с этого месяца список премьер полный


def plural(n, one, few, many):
    if n % 10 == 1 and n % 100 != 11:
        return f'{n} {one}'
    return f'{n} {few}' if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else f'{n} {many}'


def msk(ep):
    return datetime.fromisoformat(ep['at']).astimezone(MSK)


def d_m(d):
    return f'{d.day} {MONTHS[d.month - 1]}'


def pick(items, types, a, b):
    """Серии с датой от a до b (не включая b): [(день, запись, [серии этого дня])]"""
    out = {}
    for x in items:
        if x['type'] in types:
            for ep in x['eps']:
                if a <= msk(ep).date() < b:
                    out.setdefault((msk(ep).date(), x['id']), (x, []))[1].append(ep)
    return sorted(((d, x, sorted(eps, key=lambda ep: ep['at'])) for (d, _), (x, eps) in out.items()),
                  key=lambda r: (r[0], r[2][0]['at'], r[1]['title']))


def rows_html(rows, live, note=None):
    """Список по дням. note(x) — своя подпись вместо номера серии."""
    out, last = '', None
    for d, x, eps in rows:
        if d != last:
            out += f'<h3>{d_m(d)}, {WD_FULL[d.weekday()]}</h3>'
            last = d
        if is_movie(x):
            what = ', '.join((x.get('genres') or [])[:3]) or x.get('platform') or 'фильм'
        elif note:
            what = note(x)
        else:
            n = f'{eps[0]["n"]}–{eps[-1]["n"]} серии' if len(eps) > 1 else f'{eps[0]["n"]} серия'
            what = (f'{x["season"]} сезон, ' if x.get('season') else '') + n
        if not is_movie(x):
            what += '' if eps[0].get('nt') else f', {msk(eps[0]):%H:%M} МСК'
            what += f' · {x["platform"]}' if x.get('platform') else ''
        inner = f'<img src="{e(x["poster"])}" alt="" loading="lazy" width="48" height="72"><span><b>{e(x["title"])}</b>{e(what)}</span>'
        out += f'<a href="../../{OUT}/{e(x["id"])}/">{inner}</a>' if x['id'] in live else f'<div class="r">{inner}</div>'
    return f'<div class="rows">{out}</div>'


def names(rows, n=4):
    seen = list(dict.fromkeys(f'«{x["title"]}»' for _, x, _ in rows))
    return ', '.join(seen[:n]) + (' и другие' if len(seen) > n else '')


def shows_n(rows):
    return len({x['id'] for _, x, _ in rows})


def eps_n(rows):
    return sum(len(eps) for _, _, eps in rows)


def kino_archive(items, hidden, now):
    """Премьеры за все месяцы. С сайта фильм уходит через две недели, а в списке месяца остаётся."""
    old = load(f'{POD}/kino.json', {})
    cur = {x['id']: {k: x.get(k) for k in ('id', 'title', 'type', 'platform', 'poster', 'ru', 'genres', 'eps')} for x in items if is_movie(x)}
    gone = (now - timedelta(days=12)).isoformat()
    keep = {k: v for k, v in old.items() if k not in hidden and v['eps'][0]['at'] < gone}
    return {k: v for k, v in {**keep, **cur}.items() if f'{msk(v["eps"][0]):%Y-%m}' >= KINO_FROM}


def month_slug(ym):
    return f'kino-{MON_LAT[int(ym[5:]) - 1]}-{ym[:4]}'


def collections(items, archive, now):
    """[(имя, короткое название, title, h1, описание, html, число записей)]"""
    live = {x['id'] for x in items}
    today = now.astimezone(MSK).date()
    mon = today - timedelta(days=today.weekday())
    week, two = mon + timedelta(days=7), mon + timedelta(days=14)
    far = today + timedelta(days=400)
    tv, anime = ['Сериал', 'Мультсериал'], ['Аниме', 'Дунхуа']
    res = []

    r = pick(items, tv + anime, today, today + timedelta(days=3))
    text = f'С {d_m(today)} по {d_m(today + timedelta(days=2))} выходят {names(r)}. Всего {plural(eps_n(r), "серия", "серии", "серий")}.' if r else ''
    res.append(('segodnya', 'Серии сегодня и завтра', 'Какие серии выходят сегодня и завтра: сериалы и аниме',
                'Какие серии выходят сегодня и завтра', text, rows_html(r, live), len(r)))

    for slug, short, types, gen in (('serialy-na-nedele', 'Сериалы на этой неделе', tv, 'сериалов'), ('anime-na-nedele', 'Аниме на этой неделе', anime, 'аниме')):
        r1, r2 = pick(items, types, mon, week), pick(items, types, week, two)
        text = (f'На неделе с {d_m(mon)} по {d_m(week - timedelta(days=1))} выходят {names(r1)}. Всего {plural(eps_n(r1), "серия", "серии", "серий")} {gen}.'
                if r1 else 'На этой неделе новых серий нет.')
        html_ = (f'<h2>С {d_m(mon)} по {d_m(week - timedelta(days=1))}</h2>{rows_html(r1, live)}' if r1 else '')
        html_ += f'<h2>На следующей неделе, с {d_m(week)} по {d_m(two - timedelta(days=1))}</h2>{rows_html(r2, live)}' if r2 else ''
        res.append((slug, short, f'{short}: какие новые серии выходят, расписание', short, text, html_, len(r1) + len(r2)))

    r = [(msk(ep).date(), x, [ep]) for x in items if x['type'] in tv + anime
         for ep in [min(x['eps'], key=lambda p: p['at'])] if ep['n'] == 1 and today <= msk(ep).date() < far]
    r.sort(key=lambda t: (t[0], t[1]['title']))
    text = f'Скоро выходят первые серии {plural(shows_n(r), "сезона", "сезонов", "сезонов")}: {names(r)}.' if r else ''
    season = lambda x: 'новый сериал' if x.get('season') == 1 else f'{x["season"]} сезон' if 1 < (x.get('season') or 0) < 1900 else 'новый сезон'
    res.append(('novye-sezony', 'Новые сериалы и сезоны', 'Новые сериалы и новые сезоны: даты выхода первых серий',
                'Новые сериалы и новые сезоны', text, rows_html(r, live, season), len(r)))

    dub = {m['tvmaze'] for m in load('shows.json', []) if m.get('dub')}
    dub_ids = {k for k, v in load('edits.json', {}).items() if v.get('ru')}
    rus = [x for x in items if x['type'] in tv and x.get('ru') and x.get('tvmaze') not in dub and x['id'] not in dub_ids]
    r = pick(rus, tv, today, far)
    text = f'Ближайшие серии российских сериалов: {names(r)}.' if r else ''
    res.append(('rossiyskie-serialy', 'Российские сериалы', 'Российские сериалы: когда выйдут новые серии, расписание',
                'Российские сериалы: даты выхода новых серий', text, rows_html(r, live), len(r)))

    films = [x for x in items if is_movie(x)]
    for slug, short, genre, gen in (('multfilmy-v-kino', 'Мультфильмы в кино', 'мультфильм', 'мультфильмов'), ('uzhasy-v-kino', 'Ужасы в кино', 'ужасы', 'фильмов ужасов')):
        r = pick([x for x in films if genre in (x.get('genres') or [])], ['Кино'], today, far)
        text = f'Ближайшие премьеры {gen} в кинотеатрах России: {names(r)}.' if r else ''
        res.append((slug, short, f'Премьеры {gen} в кинотеатрах: даты выхода', f'Премьеры {gen} в кинотеатрах', text, rows_html(r, live), len(r)))

    for ym in sorted({f'{msk(v["eps"][0]):%Y-%m}' for v in archive.values()}):
        y, m = int(ym[:4]), int(ym[5:])
        a, b = datetime(y, m, 1).date(), datetime(y + m // 12, m % 12 + 1, 1).date()
        r = pick(archive.values(), ['Кино'], a, b)
        ru, world = [t for t in r if t[1].get('ru')], [t for t in r if not t[1].get('ru')]
        text = f'{MON_NOM[m - 1].capitalize()} {y} года, {plural(len(r), "премьера", "премьеры", "премьер")}: {names(ru or r)}.'
        html_ = (f'<h2>В кинотеатрах России</h2>{rows_html(ru, live)}' if ru else '') + (f'<h2>Мировые премьеры</h2>{rows_html(world, live)}' if world else '')
        res.append((month_slug(ym), f'Кино: {MON_NOM[m - 1]} {y}', f'Премьеры кино в {MON_IN[m - 1]} {y}: какие фильмы выходят',
                    f'Премьеры кино в {MON_IN[m - 1]} {y}', text, html_, len(r)))
    return res


def write_collections(base, items, hidden, now):
    """Пишет страницы подборок и возвращает адреса для sitemap. Почти пустые подборки в поиск не отдаём."""
    arch = kino_archive(items, hidden, now)
    cols = collections(items, arch, now)
    if os.path.isdir(POD):
        shutil.rmtree(POD)
    os.makedirs(POD)
    json.dump(arch, open(f'{POD}/kino.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    good = [c for c in cols if c[6] >= 3]
    for slug, short, title, h1, text, html_, n in cols:
        links = ''.join(f'<a href="../{c[0]}/">{e(c[1])}</a>' for c in good if c[0] != slug)
        body = (f'<h1>{e(h1)}</h1><p class="sub">{e(text or "Пока ничего не объявлено. Загляните позже.")}</p>'
                f'<p class="note">Список обновляется каждые 6 часов. Даты и время по Москве.</p>{html_ if n else ""}'
                f'<h2>Другие подборки</h2><div class="links">{links}</div>')
        os.makedirs(f'{POD}/{slug}')
        open(f'{POD}/{slug}/index.html', 'w', encoding='utf-8').write(
            page(base, f'{POD}/{slug}/', title, text[:300] or title, body, noindex=n < 3))
    body = ('<h1>Подборки</h1><p class="sub">Что выходит на этой неделе, новые сезоны и премьеры кино по месяцам.</p><div class="list">'
            + ''.join(f'<a href="{c[0]}/">{e(c[1])}<br><span>{e(c[4][:110])}{"…" if len(c[4]) > 110 else ""}</span></a>' for c in good) + '</div>')
    open(f'{POD}/index.html', 'w', encoding='utf-8').write(
        page(base, f'{POD}/', 'Подборки: сериалы, аниме и премьеры кино по датам | Когда серия',
             'Подборки по датам выхода: сериалы и аниме на этой неделе, новые сезоны, премьеры кино по месяцам.', body, depth=1))
    return [f'{POD}/'] + [f'{POD}/{c[0]}/' for c in good]


def main():
    base = site_url()
    data = load('data.json', {'series': []})
    hidden = set(load('hide.json', []))
    items = [x for x in data['series'] if x['id'] not in hidden and x.get('eps')]
    now = datetime.now(timezone.utc)
    week = now + timedelta(days=7)
    soon = [x for x in items if any(now <= datetime.fromisoformat(ep['at']) <= week for ep in x['eps'])]
    soon.sort(key=lambda x: (is_movie(x), x['title']))

    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    for x in items:
        others = [o for o in soon if o['id'] != x['id'] and is_movie(o) == is_movie(x)][:8]
        os.makedirs(f'{OUT}/{x["id"]}', exist_ok=True)
        open(f'{OUT}/{x["id"]}/index.html', 'w', encoding='utf-8').write(show_page(base, x, now, others))
        coming = [ep for ep in sorted(x['eps'], key=lambda ep: ep['at']) if datetime.fromisoformat(ep['at']) > now - timedelta(days=2)]
        if coming:
            open(f'{OUT}/{x["id"]}/cal.ics', 'w', encoding='utf-8', newline='').write(ics(base, x, coming))

    groups = [('Сериалы', ['Сериал']), ('Мультсериалы', ['Мультсериал']), ('Аниме и дунхуа', ['Аниме', 'Дунхуа']), ('Фильмы', ['Кино'])]
    body = '<h1>Все сериалы, аниме и фильмы</h1><p class="sub">Даты выхода новых серий и премьер. Обновляется автоматически.</p>'
    for name, types in groups:
        g = sorted([x for x in items if x['type'] in types], key=lambda x: x['title'].lower())
        if not g:
            continue
        rows = ''.join(f'<a href="{e(x["id"])}/">{e(x["title"])}<br><span>{e(sub(x))}</span></a>' for x in g)
        body += f'<h2>{name}</h2><div class="list">{rows}</div>'
    open(f'{OUT}/index.html', 'w', encoding='utf-8').write(
        page(base, f'{OUT}/', 'Все сериалы, аниме и фильмы — даты выхода | Когда серия',
             'Каталог сериалов, аниме и фильмов с датами выхода новых серий и премьер.', body, depth=1))

    lm = now.strftime('%Y-%m-%d')
    pods = write_collections(base, items, hidden, now)
    urls = [base, base + f'{OUT}/'] + [base + u for u in pods] + [base + f'{OUT}/{x["id"]}/' for x in items]
    open('sitemap.xml', 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + ''.join(f'<url><loc>{e(u)}</loc><lastmod>{lm}</lastmod></url>\n' for u in urls) + '</urlset>\n')
    open('robots.txt', 'w', encoding='utf-8').write(
        f'User-agent: *\nDisallow: /admin.html\nAllow: /\n\nSitemap: {base}sitemap.xml\n')
    print(f'pages: {len(items)}, base {base}')


if __name__ == '__main__':
    main()
