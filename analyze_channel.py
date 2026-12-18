# -*- coding: utf-8 -*-
"""analyze_channel.py — бесплатный анализ открытого Telegram-канала.

Запуск:
    python analyze_channel.py tochkabis
    python analyze_channel.py https://t.me/TrueBusines
    python analyze_channel.py tochkabis --posts 100

Что считает: подписчиков, число постов, частоту публикаций, просмотры
(средние, медиану, ER), топ-3 поста, лучший час для поста и частые слова.
Нужен только Python 3 — никаких библиотек ставить не надо.
"""

import re
import sys
import html
from urllib.request import Request, urlopen
from collections import Counter
from datetime import datetime
from statistics import median

UA = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
    )
}

STOP = set(
    """это этот эта эти этого этой этом чтобы как что когда если так там тут вот уже
    еще ещё или для при без над под про через после перед между тоже также только даже
    ведь либо хотя пока потому поэтому значит просто очень можно нужно надо есть был
    была было были будет будут они оно она его ему её их нам вас тебя меня мой моя моё
    мои твой свой своя свои наш наша наши ваш ваша ваши кто где куда откуда зачем почему
    какой какая какие какое который которая которые которых сам сама сами себе себя весь
    вся всё все всего всех один одна одно одни два три дня день году год лет раз больше
    меньше лучше хуже много мало сейчас теперь сегодня вчера завтра всегда никогда иногда
    обычно конечно кстати именно почти совсем тебе вам нас них ним ней ему того тому тем
    чем кого чего кому чему этом этой этих такие такая такое таких""".split()
)


def fetch(url):
    """Скачать страницу как текст."""
    req = Request(url, headers=UA)
    with urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "ignore")


def parse_views(s):
    """'17K' -> 17000, '1.2M' -> 1200000, '342' -> 342."""
    s = s.strip().replace(",", ".").upper()
    mult = 1
    if s.endswith("K"):
        mult, s = 1000, s[:-1]
    elif s.endswith("M"):
        mult, s = 1000000, s[:-1]
    try:
        return int(float(s) * mult)
    except ValueError:
        return 0


def parse_posts(page):
    """Достать посты из HTML страницы t.me/s/<канал>."""
    posts = []
    chunks = page.split('data-post="')[1:]
    for ch in chunks:
        post_id = ch.split('"', 1)[0]
        m = re.search(r'tgme_widget_message_views">([^<]+)<', ch)
        views = parse_views(m.group(1)) if m else 0
        d = re.search(r'<time datetime="([^"]+)"', ch)
        dt = datetime.fromisoformat(d.group(1)) if d else None
        t = re.search(r'js-message_text[^>]*>(.*?)</div>', ch, re.S)
        text = ""
        if t:
            text = re.sub(r"<br\s*/?>", "\n", t.group(1))
            text = re.sub(r"<[^>]+>", "", text)
            text = html.unescape(text).strip()
        posts.append({"id": post_id, "views": views, "dt": dt, "text": text})
    return posts


def more_link(page):
    """Ссылка на следующую (более старую) страницу постов."""
    m = re.search(r'href="(/s/[^"]+\?before=\d+)"', page)
    return "https://t.me" + m.group(1) if m else None


def parse_subscribers(page):
    m = re.search(r'tgme_page_extra">([^<]+)<', page)
    if not m:
        return None
    digits = re.sub(r"\D", "", m.group(1))
    return int(digits) if digits else None


def channel_name(page):
    m = re.search(r'<meta property="og:title" content="([^"]*)"', page)
    return html.unescape(m.group(1)) if m else None


def channel_title(page):
    m = re.search(r'tgme_page_extra">([^<]+)<', page)
    return m.group(1).strip() if m else ""


def collect(username, max_posts):
    """Собрать до max_posts постов, листая страницы назад."""
    base = f"https://t.me/{username}"
    main = fetch(base)
    name = channel_name(main) or username
    subs = parse_subscribers(main)

    url = f"https://t.me/s/{username}"
    seen, posts = set(), []
    while url and len(posts) < max_posts:
        page = fetch(url)
        for p in parse_posts(page):
            if p["id"] in seen:
                continue
            seen.add(p["id"])
            posts.append(p)
        url = more_link(page) if len(posts) < max_posts else None

    posts = [p for p in posts if p["dt"]][:max_posts]
    posts.sort(key=lambda p: p["dt"])
    return {"username": username, "name": name, "subs": subs,
            "subs_line": channel_title(main), "posts": posts}


def short(text, n=90):
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def analyze(ch, max_posts):
    posts = ch["posts"]
    if not posts:
        print("Не нашла постов. Проверь, что канал открытый и ссылка верная.")
        return

    views = [p["views"] for p in posts if p["views"] > 0]
    avg = round(sum(views) / len(views)) if views else 0
    med = round(median(views)) if views else 0
    days = max((posts[-1]["dt"] - posts[0]["dt"]).days, 1)
    per_week = len(posts) / days * 7
    subs = ch["subs"]
    er = round(avg / subs * 100, 1) if subs else None

    top = sorted([p for p in posts if p["views"] > 0],
                 key=lambda p: p["views"], reverse=True)[:3]

    by_hour = {}
    for p in posts:
        if p["views"] > 0:
            by_hour.setdefault(p["dt"].hour, []).append(p["views"])
    best_hour = None
    if by_hour:
        best_hour = max(by_hour.items(), key=lambda kv: sum(kv[1]) / len(kv[1]))

    words = Counter()
    for p in posts:
        for w in re.findall(r"[а-яёa-z]{4,}", p["text"].lower()):
            if w not in STOP:
                words[w] += 1
    common = words.most_common(12)

    lines = []
    add = lines.append
    add("=" * 52)
    add(f"КАНАЛ: {ch['name']} (@{ch['username']})")
    add(f"Ссылка: https://t.me/{ch['username']}")
    if subs:
        add(f"Подписчиков: {subs:,}".replace(",", " "))
    add(f"Дата анализа: {datetime.now().strftime('%d.%m.%Y')}")
    add("=" * 52)
    add(f"Постов в выборке: {len(posts)} ({posts[0]['dt']:%d.%m.%Y} — {posts[-1]['dt']:%d.%m.%Y})")
    add(f"Частота: {per_week:.1f} постов в неделю")
    add(f"Средние просмотры: {avg:,}".replace(",", " "))
    add(f"Медиана просмотров: {med:,}".replace(",", " "))
    if er is not None:
        add(f"ER (средние просмотры / подписчики): {er}%")
    if best_hour:
        add(f"Лучший час публикации (UTC): {best_hour[0]:02d}:00, "
            f"в среднем {round(sum(best_hour[1]) / len(best_hour[1]))} просмотров")
    add("")
    add("ТОП-3 ПОСТА ПО ПРОСМОТРАМ")
    for i, p in enumerate(top, 1):
        add(f"  {i}. {p['views']:,}".replace(",", " ") + f" просмотров, {p['dt']:%d.%m.%Y}")
        add(f"     {short(p['text'], 110)}")
        add(f"     https://t.me/{p['id']}")
    add("")
    add("ЧАСТЫЕ СЛОВА")
    add("  " + ", ".join(f"{w} ({n})" for w, n in common))
    add("=" * 52)

    report = "\n".join(lines)
    print(report)

    fname = f"report_{ch['username']}.txt"
    with open(fname, "w", encoding="utf-8") as f:
        f.write(report + "\n")
    print(f"Отчёт сохранён в файл: {fname}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    max_posts = 50
    if "--posts" in sys.argv:
        try:
            max_posts = int(sys.argv[sys.argv.index("--posts") + 1])
        except (IndexError, ValueError):
            pass
        args = [a for a in args if not a.isdigit()]

    if not args:
        print("Как пользоваться:")
        print("  python analyze_channel.py tochkabis")
        print("  python analyze_channel.py https://t.me/TrueBusines")
        print("  python analyze_channel.py tochkabis --posts 100")
        return

    raw = args[0].strip().rstrip("/")
    username = raw.split("/")[-1].lstrip("@")
    if "t.me/" in raw:
        username = raw.split("t.me/")[-1].split("?")[0].strip("/")
    if username.startswith("s/"):
        username = username[2:]

    print(f"Смотрю канал @{username}...")
    try:
        ch = collect(username, max_posts)
    except Exception as e:
        print(f"Не получилось: {e}")
        print("Проверь интернет и ссылку на канал. Канал должен быть открытым.")
        return
    analyze(ch, max_posts)


if __name__ == "__main__":
    main()