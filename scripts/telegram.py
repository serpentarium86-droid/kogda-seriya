#!/usr/bin/env python3
"""Посты в Telegram-канал: что выходит сегодня (по Москве), с --week — главное на неделе,
с --premiere — отдельный пост о громкой премьере дня. --date=ГГГГ-ММ-ДД вместе с --dry показывает другой день.
Берёт data.json, публикует альбом постеров с подписью-списком и ссылками на страницы сайта.
Секреты: TG_TOKEN (токен бота от @BotFather), TG_CHAT (@имя_канала).
Запуск без TG_TOKEN или с --dry печатает пост, ничего не отправляя."""
import html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

MSK = timezone(timedelta(hours=3))
MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля',
          'августа', 'сентября', 'октября', 'ноября', 'декабря']
WD2 = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']
WD = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']
CAPTION_MAX = 1024  # лимит подписи к альбому в Telegram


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


def today_items(data, hidden, day):
    """Список (время или None, сериал, номера серий) на дату day по Москве."""
    out = []
    for x in data.get('series', []):
        if x['id'] in hidden or not x.get('poster'):
            continue
        eps = [ep for ep in x.get('eps', [])
               if datetime.fromisoformat(ep['at']).astimezone(MSK).date() == day]
        if not eps:
            continue
        first = min(eps, key=lambda ep: ep['at'])
        t = None if first.get('nt') else datetime.fromisoformat(first['at']).astimezone(MSK).strftime('%H:%M')
        out.append((t, x, sorted(ep['n'] for ep in eps)))
    # сначала сериалы по времени, потом фильмы
    out.sort(key=lambda r: (r[1]['type'] == 'Кино', r[0] or '99', r[1]['title'].lower()))
    return out


def ep_text(nums):
    if not nums or nums == [0]:
        return ''
    if len(nums) == 1:
        return f'{nums[0]} серия'
    if nums == list(range(nums[0], nums[-1] + 1)):
        return f'{nums[0]}–{nums[-1]} серии'
    return ', '.join(map(str, nums)) + ' серии'


def line(base, t, x, nums):
    url = base + 's/' + urllib.parse.quote(x['id']) + '/'
    name = f'<a href="{html.escape(url)}">{html.escape(x["title"])}</a>'
    if x['type'] == 'Кино':
        return f'🎬 {name}' + (f' — {html.escape(x["platform"])}' if x.get('platform') else '')
    bits = [b for b in [ep_text(nums), f'{t} МСК' if t else '', x.get('platform')] if b]
    return f'📺 {name} — ' + html.escape(', '.join(bits))


def vis(s):
    """Длина, как её считает Telegram: UTF-16 (эмодзи = 2), без HTML-тегов."""
    return len(html.unescape(re.sub(r'<[^>]+>', '', s)).encode('utf-16-le')) // 2


def build(base, items, day):
    head = f'<b>Сегодня выходят</b> · {day.day} {MONTHS[day.month - 1]}, {WD[day.weekday()]}\n\n'
    tail = f'\n\nВсё расписание на неделю: <a href="{base}">{base.split("//")[1].rstrip("/")}</a>'
    lines = [line(base, *r) for r in items]
    shown = []
    for i, ln in enumerate(lines):
        rest = len(lines) - i - 1
        more = f'\n…и ещё {rest}' if rest else ''
        if vis(head + '\n'.join(shown + [ln]) + more + tail) > CAPTION_MAX:
            shown.append(f'…и ещё {len(lines) - i}')
            break
        shown.append(ln)
    return head + '\n'.join(shown) + tail


# ---- Главное на неделе ----

def fetch(url, headers=None):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'kogda-seriya-site', **(headers or {})})
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)
    except Exception as e:
        print('нет данных о популярности:', url, e, file=sys.stderr)
        return {}


def show_score(x, picked):
    """Популярность на TVmaze с поправкой на русскоязычного зрителя."""
    j = fetch(f'https://api.tvmaze.com/shows/{x["tvmaze"]}') if x.get('tvmaze') else {}
    time.sleep(0.5)  # TVmaze: не больше 20 запросов за 10 секунд
    score = j.get('weight') or 50
    score += ((j.get('rating') or {}).get('average') or 6) - 6
    if str(x.get('tvmaze')) in picked:
        score += 6      # выбран вручную в shows.json
    if x.get('ru'):
        score += 20     # российские сериалы TVmaze недооценивает
    if not re.search('[а-яё]', x['title'], re.I):
        score -= 5      # нет русского названия
    return score


KP_API = 'https://kinopoiskapiunofficial.tech/api/v2.2/films/'


def kp_popular(key):
    """Место фильма в списке популярного на Кинопоиске: {id: место}."""
    rank = {}
    for page in range(1, 6):
        j = fetch(f'{KP_API}collections?type=TOP_POPULAR_ALL&page={page}', {'X-API-KEY': key})
        for f in j.get('items') or []:
            rank.setdefault(f.get('kinopoiskId'), len(rank) + 1)
        time.sleep(0.2)
        if page >= (j.get('totalPages') or 0):
            break
    return rank


def film_scores(films):
    """Популярность фильмов: место в популярном Кинопоиска, затем число ожидающих.
    Для громких российских премьер Кинопоиск часто не отдаёт ни того ни другого,
    поэтому российские фильмы (без оригинального названия) получают запас."""
    key = os.environ.get('KP_API_KEY')
    rank = kp_popular(key) if key and films else {}
    out = []
    for x in films:
        score, why = (0 if x.get('orig') else 1000), []
        if key and x.get('kp'):
            j = fetch(f'{KP_API}{x["kp"]}', {'X-API-KEY': key})
            time.sleep(0.2)
            wait, votes = j.get('ratingAwaitCount') or 0, j.get('ratingKinopoiskVoteCount') or 0
            score += wait + votes / 10
            why = [f'ждут {wait}', f'оценок {votes}']
        if x.get('kp') in rank:
            score += 1_000_000 - rank[x['kp']] * 1000
            why.append(f'популярное: {rank[x["kp"]]} место')
        out.append(score)
        print('кино:', round(score), x['title'], *why, sep=' | ', file=sys.stderr)
    return out


def week_items(data, hidden, picked, start):
    """(новые сезоны, продолжения, кино) на 7 дней с даты start; каждый: (дата, сериал, номера серий)."""
    end = start + timedelta(days=7)
    new, more, films = [], [], []
    for x in data.get('series', []):
        if x['id'] in hidden or not x.get('poster'):
            continue
        eps = [(datetime.fromisoformat(ep['at']).astimezone(MSK).date(), ep['n']) for ep in x.get('eps', [])]
        eps = sorted(ep for ep in eps if start <= ep[0] < end)
        if not eps:
            continue
        row = (eps[0][0], x, sorted(n for _, n in eps))
        if x['type'] == 'Кино':
            if 'TheatreHD' not in x['title'] and not x['title'].startswith('Театр в кино'):
                films.append(row)
        else:
            (new if 1 in row[2] else more).append((show_score(x, picked), row))
    films = list(zip(film_scores([r[1] for r in films]), films))

    def top(rows, n):
        best = sorted(rows, key=lambda r: (-r[0], r[1][0]))[:n]
        return sorted((r[1] for r in best), key=lambda r: r[0])
    # сначала показываем то, что идёт в кинотеатрах России, мировые премьеры — если осталось место
    ru = [f for f in films if f[1][1].get('ru')]
    picked_films = top(ru, 5) or top(films, 3)
    return top(new, 5), top(more, 5), picked_films


def week_line(base, d, x, nums):
    url = base + 's/' + urllib.parse.quote(x['id']) + '/'
    name = f'<a href="{html.escape(url)}">{html.escape(x["title"])}</a>'
    bits = []
    if x['type'] != 'Кино':
        try:
            season = int(x.get('season') or 0)
        except ValueError:
            season = 0
        if 1 in nums and 1 < season < 1900:  # у дунхуа вместо сезона бывает год
            bits.append(f'{season} сезон')
        elif 1 in nums and season == 1:
            bits.append('новый сериал')
        elif 1 not in nums:
            bits.append(ep_text(nums))
    tail = html.escape(', '.join(bits))
    return f'{WD2[d.weekday()]} {d.day} · {name}' + (f' — {tail}' if tail else '')


def build_week(base, groups, start):
    end = start + timedelta(days=6)
    a = f'{start.day}' + (f' {MONTHS[start.month - 1]}' if start.month != end.month else '')
    head = f'<b>Главное на неделе</b> · {a} – {end.day} {MONTHS[end.month - 1]}'
    tail = f'\n\nВсё расписание: <a href="{base}">{base.split("//")[1].rstrip("/")}</a>'
    names = ['🆕 <b>Премьеры и новые сезоны</b>', '📺 <b>Новые серии</b>', '🎬 <b>В кино</b>']
    groups = [list(g) for g in groups]
    while True:
        text = head + ''.join(f'\n\n{n}\n' + '\n'.join(week_line(base, *r) for r in g)
                              for n, g in zip(names, groups) if g) + tail
        if vis(text) <= CAPTION_MAX or not any(groups):
            return text, groups
        max(groups, key=len).pop()


# ---- Премьера дня ----

LOUD_SHOW = 101      # порог show_score для сериала; выбранные вручную в shows.json проходят всегда


def premieres(data, hidden, picked, day):
    """Громкие премьеры дня: не больше одного сериала и одного фильма. [(сериал, сколько серий сегодня)]"""
    shows, films = [], []
    for _, x, nums in today_items(data, hidden, day):
        if x['type'] == 'Кино':
            # только прокат в России: «мировые» даты из Викиданных бывают датой проката в одной из стран
            if x.get('kp'):
                films.append(x)
        elif 1 in nums and x.get('about') and re.search('[а-яё]', x['title'], re.I):
            score = show_score(x, picked)
            print('сериал:', round(score, 1), x['title'], sep=' | ', file=sys.stderr)
            if score >= LOUD_SHOW or str(x.get('tvmaze')) in picked:
                shows.append((score, x, len(nums)))
    key = os.environ.get('KP_API_KEY')
    rank = kp_popular(key) if key and films else {}
    loud = []
    for x in films:
        place = rank.get(x['kp'])
        print('кино:', x['title'], f'популярное: {place or "нет"}', sep=' | ', file=sys.stderr)
        if place:
            loud.append((-place, x, 0))
    best = lambda rows: [max(rows, key=lambda r: r[0])[1:]] if rows else []
    return best(shows) + best(loud)


def film_facts(x):
    """Возраст и длительность с Кинопоиска, если есть."""
    key = os.environ.get('KP_API_KEY')
    if not key or not x.get('kp'):
        return []
    j = fetch(f'{KP_API}{x["kp"]}', {'X-API-KEY': key})
    out = []
    age = re.search(r'\d+', j.get('ratingAgeLimits') or '')
    if age:
        out.append(age[0] + '+')
    n = j.get('filmLength') or 0
    if n:
        out.append(' '.join(b for b in (f'{n // 60} ч' if n >= 60 else '', f'{n % 60} мин' if n % 60 else '') if b))
    return out


def build_premiere(base, x, count):
    """(подпись, кнопки, варианты постера от большого к маленькому)"""
    url = base + 's/' + urllib.parse.quote(x['id']) + '/'
    if x['type'] == 'Кино':
        icon, sub = '🎬', 'Сегодня в кинотеатрах России'
        facts = [g for g in [', '.join(x.get('genres') or []).capitalize(), *film_facts(x)] if g]
    else:
        season = int(x['season']) if str(x.get('season')).isdigit() else 0
        icon = '🍿'
        if 1 < season < 1900:
            sub = f'Сегодня выходит {season}-й сезон'
        elif season == 1 and x['type'] == 'Сериал':
            sub = 'Сегодня выходит новый сериал'
        else:
            sub = 'Сегодня премьера ' + {'Аниме': 'аниме', 'Дунхуа': 'дунхуа', 'Мультсериал': 'мультсериала'}.get(x['type'], 'сезона')
        n = count % 100
        word = 'серий' if 11 <= n <= 14 else {1: 'серия', 2: 'серии', 3: 'серии', 4: 'серии'}.get(n % 10, 'серий')
        facts = [b for b in [x.get('platform'), f'сразу {count} {word}' if count > 1 else ''] if b]
    head = f'{icon} <b>{html.escape(x["title"])}</b>\n{sub}'
    if facts:
        head += '\n' + html.escape(' · '.join(facts))
    about = (x.get('about') or '').replace('\u0301', '')
    room = CAPTION_MAX - vis(head) - 2
    if len(about.encode('utf-16-le')) // 2 > room:
        about = about[:room - 40].rsplit(' ', 1)[0] + '…'
    text = head + (f'\n\n{html.escape(about)}' if about else '')
    share = 'https://t.me/share/url?' + urllib.parse.urlencode({'url': url, 'text': f'{x["title"]}: {sub[0].lower()}{sub[1:]}'},
                                                              quote_via=urllib.parse.quote)
    buttons = {'inline_keyboard': [[{'text': 'Подробнее и где смотреть', 'url': url}], [{'text': 'Поделиться', 'url': share}]]}
    big = x['poster'].replace('/medium_portrait/', '/original_untouched/').replace('/posters/kp_small/', '/posters/kp/')
    return text, buttons, list(dict.fromkeys([big, x['poster']]))


def publish_premiere(chat, text, buttons, posters):
    common = {'chat_id': chat, 'parse_mode': 'HTML', 'reply_markup': buttons}
    for p in posters:
        try:
            return tg('sendPhoto', {**common, 'photo': p, 'caption': text})
        except SystemExit as e:
            print(e, '\n→ пробую другой вариант')
    tg('sendMessage', {**common, 'text': text})


def tg(method, payload):
    token = os.environ['TG_TOKEN']
    req = urllib.request.Request(f'https://api.telegram.org/bot{token}/{method}',
                                 data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', 'replace')
        raise SystemExit(f'Telegram {method}: {e.code} {body}')


def publish(chat, caption, posters):
    if len(posters) == 1:
        tg('sendPhoto', {'chat_id': chat, 'photo': posters[0], 'caption': caption, 'parse_mode': 'HTML'})
        return
    media = [{'type': 'photo', 'media': p} for p in posters]
    media[0].update(caption=caption, parse_mode='HTML')
    try:
        tg('sendMediaGroup', {'chat_id': chat, 'media': media})
    except SystemExit as e:
        # если Telegram не смог скачать какой-то постер, публикуем текст с превью сайта
        print(e, '\n→ публикую текстом')
        tg('sendMessage', {'chat_id': chat, 'text': caption, 'parse_mode': 'HTML'})


def main():
    dry = '--dry' in sys.argv or not os.environ.get('TG_TOKEN')
    chat = os.environ.get('TG_CHAT', '').strip()
    if chat and not chat.startswith('@') and not chat.lstrip('-').isdigit():
        chat = '@' + chat
    base = site_url()
    day = datetime.now(MSK).date()
    other = [a[7:] for a in sys.argv if a.startswith('--date=') and len(a) > 7]
    if other and dry:
        day = datetime.strptime(other[0], '%Y-%m-%d').date()
    data, hidden = load('data.json', {}), set(load('hide.json', []))
    picked = {str(x.get('tvmaze')) for x in load('shows.json', [])}
    if '--premiere' in sys.argv:
        found = premieres(data, hidden, picked, day)
        if not found:
            print('Громких премьер сегодня нет, пост не нужен')
        for x, count in found:
            text, buttons, posters = build_premiere(base, x, count)
            if dry:
                print(text, buttons, *posters, '', sep='\n')
            else:
                publish_premiere(chat, text, buttons, posters)
                print('Опубликовано:', x['title'])
        return
    if '--week' in sys.argv:
        start = day + timedelta(days=1)
        groups = week_items(data, hidden, picked, start)
        if not any(groups):
            print('На неделе ничего не выходит, пост не нужен')
            return
        caption, groups = build_week(base, groups, start)
        # постеры по кругу: премьера, продолжение, кино
        rows = [g[i] for i in range(5) for g in groups if i < len(g)]
    else:
        rows = today_items(data, hidden, day)
        if not rows:
            print('Сегодня ничего не выходит, пост не нужен')
            return
        caption = build(base, rows, day)
    posters = [x['poster'] for _, x, _ in rows][:10]
    if dry:
        print(caption)
        print('\nпостеры:', *posters, sep='\n')
        return
    publish(chat, caption, posters)
    print(f'Опубликовано: {len(rows)} шт.')


if __name__ == '__main__':
    main()
