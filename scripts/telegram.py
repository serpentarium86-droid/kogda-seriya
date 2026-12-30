#!/usr/bin/env python3
"""Пост в Telegram-канал: что выходит сегодня (по Москве).
Берёт data.json, публикует альбом постеров с подписью-списком и ссылками на страницы сайта.
Секреты: TG_TOKEN (токен бота от @BotFather), TG_CHAT (@имя_канала).
Запуск без TG_TOKEN или с --dry печатает пост, ничего не отправляя."""
import html, json, os, re, sys, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

MSK = timezone(timedelta(hours=3))
MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля',
          'августа', 'сентября', 'октября', 'ноября', 'декабря']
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


def build(base, items, day):
    head = f'<b>Сегодня выходят</b> · {day.day} {MONTHS[day.month - 1]}, {WD[day.weekday()]}\n\n'
    tail = f'\n\nВсё расписание на неделю: <a href="{base}">{base.split("//")[1].rstrip("/")}</a>'
    lines = [line(base, *r) for r in items]
    # Telegram считает длину в UTF-16 (эмодзи = 2) и без HTML-тегов
    vis = lambda s: len(html.unescape(re.sub(r'<[^>]+>', '', s)).encode('utf-16-le')) // 2
    shown = []
    for i, ln in enumerate(lines):
        rest = len(lines) - i - 1
        more = f'\n…и ещё {rest}' if rest else ''
        if vis(head + '\n'.join(shown + [ln]) + more + tail) > CAPTION_MAX:
            shown.append(f'…и ещё {len(lines) - i}')
            break
        shown.append(ln)
    return head + '\n'.join(shown) + tail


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


def main():
    dry = '--dry' in sys.argv or not os.environ.get('TG_TOKEN')
    chat = os.environ.get('TG_CHAT', '').strip()
    if chat and not chat.startswith('@') and not chat.lstrip('-').isdigit():
        chat = '@' + chat
    base = site_url()
    day = datetime.now(MSK).date()
    items = today_items(load('data.json', {}), set(load('hide.json', [])), day)
    if not items:
        print('Сегодня ничего не выходит, пост не нужен')
        return
    caption = build(base, items, day)
    posters = [x['poster'] for _, x, _ in items][:10]
    if dry:
        print(caption)
        print('\nпостеры:', *posters, sep='\n')
        return
    if len(posters) == 1:
        tg('sendPhoto', {'chat_id': chat, 'photo': posters[0], 'caption': caption, 'parse_mode': 'HTML'})
    else:
        media = [{'type': 'photo', 'media': p} for p in posters]
        media[0].update(caption=caption, parse_mode='HTML')
        try:
            tg('sendMediaGroup', {'chat_id': chat, 'media': media})
        except SystemExit as e:
            # если Telegram не смог скачать какой-то постер, публикуем текст с превью сайта
            print(e, '\n→ публикую текстом')
            tg('sendMessage', {'chat_id': chat, 'text': caption, 'parse_mode': 'HTML'})
    print(f'Опубликовано: {len(items)} шт.')


if __name__ == '__main__':
    main()
