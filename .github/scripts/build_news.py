"""
Генерує з content/news.json:
  • n/<адреса-новини>.html — окрема сторінка кожної новини з картками
    попереднього перегляду для Facebook/Telegram/Viber (Open Graph).
    Людину вона одразу перенаправляє на новину на сайті.
  • feed.xml — RSS-стрічка новин.

Запускається автоматично (GitHub Actions) після кожної зміни новин.
"""
import html
import json
import os
import re
import sys
from datetime import datetime, timezone
from email.utils import format_datetime

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."

TR = {"а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e", "є": "ie", "ж": "zh", "з": "z",
      "и": "y", "і": "i", "ї": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p",
      "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh",
      "щ": "shch", "ь": "", "ю": "iu", "я": "ia", "'": "", "’": ""}


def slugify(s):
    s = "".join(TR.get(c, c) for c in str(s or "").lower())
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60]
    return s or "storinka"


def iso(v):
    v = str(v or "").strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", v)
    if m:
        return f"{m[1]}-{m[2]}-{m[3]}"
    m = re.match(r"^(\d{1,2})[./](\d{1,2})[./](\d{4})", v)
    if m:
        return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    return v


def news_slug(n):
    return (iso(n.get("date"))[:10] + "-" + slugify(n.get("title"))).lstrip("-")


def assign_slugs(news_sorted):
    """Однакові адреси (той самий день і заголовок) отримують -2, -3…
    Та сама логіка є в assets/app.js — змінювати разом."""
    seen = {}
    for n in news_sorted:
        base = news_slug(n)
        k = seen.get(base, 0) + 1
        seen[base] = k
        n["_slug"] = base if k == 1 else f"{base}-{k}"
    return news_sorted


def load(name, default):
    try:
        with open(os.path.join(ROOT, "content", name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def items(x):
    return x if isinstance(x, list) else (x or {}).get("items", []) or []


def abs_url(base, path):
    if not path:
        return ""
    if re.match(r"^(https?:)?//", path):
        return path
    return base + path.lstrip("/")


settings = load("settings.json", {})
BASE = (settings.get("site_url") or "").strip()
if BASE and not BASE.endswith("/"):
    BASE += "/"
SITE = settings.get("site_name") or "Сайт лікарні"
DEFAULT_IMG = abs_url(BASE, settings.get("share_image") or "assets/share.png")

def main():
    news = [n for n in items(load("news.json", {})) if n.get("title") and not n.get("hidden")]
    news.sort(key=lambda n: iso(n.get("date")), reverse=True)
    assign_slugs(news)

    out_dir = os.path.join(ROOT, "n")
    os.makedirs(out_dir, exist_ok=True)
    wanted = set()

    PAGE = """<!DOCTYPE html>
    <html lang="uk">
    <head>
    <meta charset="UTF-8">
    <title>{title} — {site}</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description" content="{desc}">
    <meta property="og:type" content="article">
    <meta property="og:site_name" content="{site}">
    <meta property="og:title" content="{title}">
    <meta property="og:description" content="{desc}">
    <meta property="og:url" content="{share}">
    <meta property="og:image" content="{image}">
    <meta property="og:locale" content="uk_UA">
    <meta name="twitter:card" content="summary_large_image">
    <link rel="canonical" href="{share}">
    <meta http-equiv="refresh" content="0; url={target}">
    <script>location.replace({target_js});</script>
    </head>
    <body style="font-family:sans-serif;padding:40px;text-align:center">
    <p><a href="{target}">{title}</a></p>
    </body>
    </html>
    """

    for n in news:
        slug = n["_slug"]
        wanted.add(slug + ".html")
        has_body = bool(str(n.get("body") or "").strip())
        if has_body:
            target = "../#news/" + slug
        elif n.get("link"):
            target = n["link"]
        else:
            target = "../#news"
        desc = re.sub(r"\s+", " ", str(n.get("summary") or "")).strip()[:300]
        image = abs_url(BASE, n.get("image")) or DEFAULT_IMG
        page = PAGE.format(
            title=html.escape(n["title"]), site=html.escape(SITE), desc=html.escape(desc),
            share=html.escape(BASE + "n/" + slug + ".html"), image=html.escape(image),
            target=html.escape(target), target_js=json.dumps(target),
        )
        path = os.path.join(out_dir, slug + ".html")
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old != page:
            with open(path, "w", encoding="utf-8") as f:
                f.write(page)

    # прибрати сторінки видалених новин
    for name in os.listdir(out_dir):
        if name.endswith(".html") and name not in wanted:
            os.remove(os.path.join(out_dir, name))

    # RSS
    def rfc822(d):
        try:
            dt = datetime.strptime(iso(d)[:10], "%Y-%m-%d").replace(hour=9, tzinfo=timezone.utc)
        except ValueError:
            dt = datetime.now(timezone.utc)
        return format_datetime(dt)


    rss_items = []
    for n in news[:30]:
        slug = n["_slug"]
        link = BASE + "n/" + slug + ".html"
        img = abs_url(BASE, n.get("image"))
        enclosure = f'\n      <enclosure url="{html.escape(img)}" type="image/jpeg" length="0"/>' if img else ""
        rss_items.append(f"""    <item>
          <title>{html.escape(n["title"])}</title>
          <link>{html.escape(link)}</link>
          <guid isPermaLink="false">{html.escape(slug)}</guid>
          <pubDate>{rfc822(n.get("date"))}</pubDate>
          <category>{html.escape(n.get("category") or "Новина")}</category>
          <description>{html.escape(str(n.get("summary") or ""))}</description>{enclosure}
        </item>""")

    rss = f"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <title>{html.escape(SITE)} — новини</title>
        <link>{html.escape(BASE)}</link>
        <description>Новини та оголошення</description>
        <language>uk</language>
    {chr(10).join(rss_items)}
      </channel>
    </rss>
    """
    old = open(os.path.join(ROOT, "feed.xml"), encoding="utf-8").read() if os.path.exists(os.path.join(ROOT, "feed.xml")) else None
    if old != rss:
        with open(os.path.join(ROOT, "feed.xml"), "w", encoding="utf-8") as f:
            f.write(rss)

    print(f"Новин: {len(news)}; сторінок у n/: {len(wanted)}")


if __name__ == "__main__":
    main()
