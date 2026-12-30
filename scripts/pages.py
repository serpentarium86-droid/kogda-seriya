#!/usr/bin/env python3
"""Собирает статические страницы для поисковиков из data.json:
s/<id>/index.html — страница каждого сериала и фильма,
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
footer{border-top:1px solid var(--line);margin-top:30px;padding:20px 0;color:var(--mute);font-size:13px}"""

LOCAL_JS = """<script>for(const el of document.querySelectorAll('[data-at]')){const d=new Date(el.dataset.at);if(isNaN(d))continue;
const o={weekday:'short',day:'numeric',month:'long'};if(!el.dataset.nt)Object.assign(o,{hour:'2-digit',minute:'2-digit'});
el.textContent=d.toLocaleString('ru-RU',o)}
const cd=document.querySelector('[data-cd]');if(cd){const f=()=>{const m=Math.floor((new Date(cd.dataset.cd)-Date.now())/6e4);cd.hidden=m<0;
cd.textContent='Осталось: '+[[Math.floor(m/1440),'дн'],[Math.floor(m/60)%24,'ч'],[m%60,'мин']].filter((x,i)=>x[0]||i===2).map(x=>x.join(' ')).join(' ')};f();setInterval(f,3e4)}</script>"""


def page(base, path, title, desc, body, image='', ld=None, depth=2):
    up = '../' * depth
    canon = base + path
    ldj = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else ''
    img = f'<meta property="og:image" content="{e(image or base + "icons/og.png")}">'
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{e(canon)}">
<meta property="og:type" content="website"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(canon)}">{img}
<meta property="og:site_name" content="Когда серия"><link rel="icon" href="{up}favicon.ico" sizes="48x48"><link rel="icon" href="{up}favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="{up}icons/apple-180.png"><link rel="manifest" href="{up}manifest.webmanifest"><style>{CSS}</style>{ldj}</head>
<body><header><div class="wrap"><a class="logo" href="{up}">Когда <b>серия</b></a></div></header>
<main class="wrap">{body}</main>
<footer><div class="wrap">Когда серия · даты выхода серий сериалов, аниме и премьер фильмов. <a href="{up}">Расписание на неделю</a> · <a href="{up}s/">Все сериалы и фильмы</a> · <a href="{up}privacy.html">Политика конфиденциальности</a><br>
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
            f'data-u="./">Поделиться</button></div>')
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
    urls = [base, base + f'{OUT}/'] + [base + f'{OUT}/{x["id"]}/' for x in items]
    open('sitemap.xml', 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + ''.join(f'<url><loc>{e(u)}</loc><lastmod>{lm}</lastmod></url>\n' for u in urls) + '</urlset>\n')
    open('robots.txt', 'w', encoding='utf-8').write(
        f'User-agent: *\nDisallow: /admin.html\nAllow: /\n\nSitemap: {base}sitemap.xml\n')
    print(f'pages: {len(items)}, base {base}')


if __name__ == '__main__':
    main()
