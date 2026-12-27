"""
Генерує з content/news.json:
  • n/<адреса-новини>.html — окрема сторінка кожної новини: повний текст
    в оформленні сайту, картка попереднього перегляду для Facebook/Telegram/Viber
    (Open Graph) і розмітка для пошукових систем.
  • feed.xml — RSS-стрічка новин.
  • sitemap.xml і robots.txt — карта сайту для Google.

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


MONTHS = ["січня", "лютого", "березня", "квітня", "травня", "червня", "липня", "серпня",
          "вересня", "жовтня", "листопада", "грудня"]


def fmt_date(v):
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", iso(v))
    return f"{int(m[3])} {MONTHS[int(m[2]) - 1]} {m[1]}" if m else ""


from html.parser import HTMLParser

ALLOWED = {"p", "br", "b", "strong", "i", "em", "u", "s", "a", "ul", "ol", "li", "h2", "h3", "h4", "h5",
           "blockquote", "img", "figure", "figcaption", "table", "thead", "tbody", "tfoot", "tr", "th", "td",
           "span", "div", "hr", "sup", "sub", "small", "pre", "code"}
DROP = {"script", "style", "iframe", "object", "embed", "form", "noscript", "svg", "video", "audio"}
ATTRS = {"a": {"href", "title", "target", "rel"}, "img": {"src", "alt", "width", "height", "title"},
         "td": {"colspan", "rowspan"}, "th": {"colspan", "rowspan"}}
VOID = {"br", "img", "hr"}


class Clean(HTMLParser):
    """Пропускає лише безпечні теги й атрибути (як DOMPurify на сайті)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in DROP:
            self.skip += 1
            return
        if self.skip or tag not in ALLOWED:
            return
        keep = []
        for k, v in attrs:
            if k not in ATTRS.get(tag, set()) or v is None:
                continue
            if k in ("href", "src") and re.match(r"^\s*(javascript|data|vbscript):", v, re.I):
                continue
            keep.append(f' {k}="{html.escape(v, quote=True)}"')
        if tag == "a" and any(a.startswith(' href="http') for a in keep):
            keep += [' target="_blank"', ' rel="noopener"'] if not any("target=" in a for a in keep) else []
        if tag == "img":
            keep.append(' loading="lazy"')
        self.out.append(f"<{tag}{''.join(keep)}>")

    def handle_endtag(self, tag):
        if tag in DROP:
            self.skip = max(0, self.skip - 1)
            return
        if not self.skip and tag in ALLOWED and tag not in VOID:
            self.out.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data, quote=False))


def body_html(t):
    t = str(t or "").strip()
    if not t:
        return ""
    if not re.search(r"<[a-z][\s\S]*>", t, re.I):  # простий текст / markdown
        def inline(x):
            x = html.escape(x, quote=False)
            x = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", x)
            return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', x)
        t = "".join(f"<p>{inline(p).replace(chr(10), '<br>')}</p>" for p in re.split(r"\n\s*\n", t) if p.strip())
    c = Clean()
    c.feed(t)
    c.close()
    return "".join(c.out)


def plain(t, limit=300):
    x = re.sub(r"<[^>]+>", " ", str(t or ""))
    x = html.unescape(re.sub(r"\s+", " ", x)).strip()
    return x if len(x) <= limit else x[:limit].rsplit(" ", 1)[0] + "…"


def describe(n):
    d = plain(n.get("summary"))
    body = plain(n.get("body"))
    if not d or re.match(r"^https?://\S+$", d):
        d = body or n.get("title") or ""
    elif len(d) < 70 and body and not body.startswith(d[:40]):
        d = plain(d.rstrip(".…") + ". " + body, 220)   # закороткий опис доповнюємо текстом новини
    return d


def doc_title(n):
    t = str(n.get("title") or "").strip()
    if len(t) < 25 and fmt_date(n.get("date")):         # «ОГОЛОШЕННЯ» тощо: додаємо дату, щоб заголовки не повторювались
        t += " — " + fmt_date(n.get("date"))
    return t


settings = load("settings.json", {})
BASE = (settings.get("site_url") or "").strip()
if BASE and not BASE.endswith("/"):
    BASE += "/"
SITE = settings.get("site_name") or "Сайт лікарні"
DEFAULT_IMG = abs_url(BASE, settings.get("share_image") or "assets/share.png")
GC = re.sub(r"[^a-z0-9-]", "", str(settings.get("goatcounter") or "").strip().lower())


def asset_version():
    try:
        m = re.search(r'style\.css\?v=([\w-]+)', open(os.path.join(ROOT, "index.html"), encoding="utf-8").read())
        return m.group(1) if m else "1"
    except OSError:
        return "1"

def main():
    news = [n for n in items(load("news.json", {})) if n.get("title") and not n.get("hidden")]
    news.sort(key=lambda n: iso(n.get("date")), reverse=True)
    assign_slugs(news)

    # Легкий список новин для сайту (без повних текстів): сайт завантажує його одразу,
    # а повний news.json — лише коли відкривають саму новину.
    keep = ("title", "date", "category", "summary", "image", "link", "source", "video", "media")
    index = [dict({k: n[k] for k in keep if n.get(k) not in (None, "", False)},
                  **({"has_body": True} if str(n.get("body") or "").strip() else {})) for n in news]
    with open(os.path.join(ROOT, "content", "news-index.json"), "w", encoding="utf-8") as f:
        json.dump({"index": True, "items": index}, f, ensure_ascii=False, separators=(",", ":"))

    out_dir = os.path.join(ROOT, "n")
    os.makedirs(out_dir, exist_ok=True)
    wanted = set()

    ver = asset_version()
    addr = html.escape(settings.get("address") or "")
    phones = [p for p in (settings.get("phones") or []) if isinstance(p, dict) and p.get("number")]
    foot_phones = " · ".join(
        f'{html.escape(p.get("label") or "")}: <a href="tel:{re.sub(r"[^0-9+]", "", p["number"])}">{html.escape(p["number"])}</a>'
        for p in phones[:3])
    gc = (f'<script data-goatcounter="https://{GC}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>\n'
          if GC else "")

    PAGE = """<!DOCTYPE html>
<html lang="uk">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{doctitle} — {site}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{share}">
<base href="../">
<meta property="og:type" content="article">
<meta property="og:site_name" content="{site}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{share}">
<meta property="og:image" content="{image}">
<meta property="og:locale" content="uk_UA">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="assets/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/style.css?v={ver}">
<script type="application/ld+json">{ld}</script>
{gc}</head>
<body class="static-page">
<header class="main static-head"><div class="wrap">
  <a class="logo" href="./" aria-label="На головну">
    <svg width="44" height="44" viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="14" fill="#0b6e6e"/><path d="M20 10h8v10h10v8H28v10h-8V28H10v-8h10z" fill="#fff"/><circle cx="38" cy="10" r="5" fill="#e8573f"/></svg>
    <span><b>Бобровицька опорна лікарня</b><small>Комунальне некомерційне підприємство</small></span>
  </a>
  <nav class="static-nav" aria-label="Навігація"><a href="./">Головна</a><a href="novyny.html">Новини</a><a href="./#contacts">Контакти</a></nav>
</div></header>
<main><section><div class="wrap"><article class="article">
  <a class="back" href="./#news">← Свіжі новини</a> <a class="back" href="novyny.html" style="margin-left:14px">Усі новини</a>
  <div class="meta"><time datetime="{date_iso}">{date_h}</time>{cat}</div>
  <h1>{title}</h1>
  {cover}<div class="prose">{body}</div>
  {source}
  <div class="share"><span>Поділитися:</span>
    <a href="https://www.facebook.com/sharer/sharer.php?u={share_q}" target="_blank" rel="noopener">Facebook</a>
    <a href="https://t.me/share/url?url={share_q}&amp;text={title_q}" target="_blank" rel="noopener">Telegram</a>
    <a href="viber://forward?text={title_q}%20{share_q}">Viber</a></div>
  {pager}
</article></div></section></main>
<footer class="static-foot"><div class="wrap">
  <b>{site}</b><br>{addr}<br>{phones}<br>
  <a href="./">Головна</a> · <a href="./#news">Новини</a> · <a href="privacy.html">Політика конфіденційності</a>
</div></footer>
</body>
</html>
"""
    from urllib.parse import quote

    for i, n in enumerate(news):
        slug = n["_slug"]
        wanted.add(slug + ".html")
        newer, older = (news[i - 1] if i else None), (news[i + 1] if i + 1 < len(news) else None)
        cell = 'style="flex:1 1 240px;padding:14px 16px;border:1px solid var(--line,#d5e6e4);border-radius:12px;text-decoration:none"'
        pager = '<nav aria-label="Інші новини" style="display:flex;flex-wrap:wrap;gap:12px;margin-top:28px">' + "".join(
            f'<a {cell} href="n/{html.escape(x["_slug"])}.html"><small style="display:block;color:var(--muted,#4b6563)">{lab}</small>{html.escape(x["title"])}</a>'
            for x, lab in ((older, "← Попередня новина"), (newer, "Наступна новина →")) if x) + "</nav>"
        share = BASE + "n/" + slug + ".html"
        desc = describe(n)
        image = abs_url(BASE, n.get("image")) or DEFAULT_IMG
        body = body_html(n.get("body"))
        if not body:
            body = f"<p>{html.escape(plain(n.get('summary'), 2000))}</p>" if plain(n.get("summary")) and not re.match(r"^https?://\S+$", plain(n.get("summary"))) else ""
        link = str(n.get("link") or "").strip()
        source = (f'<p style="margin-top:20px"><a href="{html.escape(link)}" target="_blank" rel="noopener">'
                  f'{"Джерело / детальніше" if body else "Читати новину повністю"} →</a></p>') if re.match(r"^https?://", link) else ""
        if n.get("source") == "facebook" and re.match(r"^https?://", link):
            m = int(n.get("media") or 0)
            label = ("Дивитися відео у Facebook" if n.get("video") else
                     f"Усі фото ({m}) у Facebook" if m > 1 else "Допис у Facebook")
            source = (f'<p style="margin-top:20px"><a class="btn btn-line" href="{html.escape(link)}" '
                      f'target="_blank" rel="noopener">{label} →</a></p>')
        ld = json.dumps({
            "@context": "https://schema.org", "@type": "NewsArticle", "headline": n["title"][:110],
            "datePublished": iso(n.get("date"))[:10], "image": [image], "mainEntityOfPage": share,
            "publisher": {"@type": "Organization", "name": SITE, "logo": {"@type": "ImageObject", "url": BASE + "assets/icon-192.png"}},
            "author": {"@type": "Organization", "name": SITE},
        }, ensure_ascii=False).replace("</", "<\\/")
        page = PAGE.format(
            pager=pager, title=html.escape(n["title"]), doctitle=html.escape(doc_title(n)), site=html.escape(SITE), desc=html.escape(desc),
            share=html.escape(share), image=html.escape(image), ver=html.escape(ver), ld=ld, gc=gc,
            date_iso=html.escape(iso(n.get("date"))[:10]), date_h=html.escape(fmt_date(n.get("date"))),
            cat=(" · " + html.escape(n["category"])) if n.get("category") else "",
            cover=(f'<img class="cover" src="{html.escape(n["image"])}" alt="">' if n.get("image") else ""),
            body=body, source=source, addr=addr, phones=foot_phones,
            share_q=quote(share, safe=""), title_q=quote(n["title"], safe=""),
        )
        path = os.path.join(out_dir, slug + ".html")
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old != page:
            with open(path, "w", encoding="utf-8") as f:
                f.write(page)

    # Приховані новини, які вже опубліковано у Facebook: лишаємо на їхній адресі сторінку-переадресацію
    # на головну, щоб посилання з допису не вело в нікуди (прев'ю у Facebook теж зберігається).
    try:
        with open(os.path.join(ROOT, ".github", "facebook-posted.json"), encoding="utf-8") as f:
            posted = set(json.load(f))
    except (OSError, ValueError):
        posted = set()
    gone = [n for n in items(load("news.json", {})) if n.get("title") and n.get("hidden")]
    assign_slugs(gone)
    for n in gone:
        slug = n["_slug"]
        path = os.path.join(out_dir, slug + ".html")
        # лише для тих, чия сторінка вже була на сайті (давно приховані не відновлюємо)
        if slug not in posted or slug + ".html" in wanted or not os.path.exists(path):
            continue
        wanted.add(slug + ".html")
        image = abs_url(BASE, n.get("image")) or DEFAULT_IMG
        page = (f'<!DOCTYPE html>\n<html lang="uk">\n<head>\n<meta charset="UTF-8">\n'
                f'<title>{html.escape(n["title"])} — {html.escape(SITE)}</title>\n'
                f'<meta name="robots" content="noindex">\n'
                f'<meta property="og:type" content="article">\n<meta property="og:site_name" content="{html.escape(SITE)}">\n'
                f'<meta property="og:title" content="{html.escape(n["title"])}">\n'
                f'<meta property="og:description" content="{html.escape(describe(n))}">\n'
                f'<meta property="og:url" content="{html.escape(BASE + "n/" + slug + ".html")}">\n'
                f'<meta property="og:image" content="{html.escape(image)}">\n'
                f'<meta http-equiv="refresh" content="0; url={html.escape(BASE)}">\n'
                f'<link rel="canonical" href="{html.escape(BASE)}">\n</head>\n<body>\n'
                f'<script>location.replace({json.dumps(BASE)})</script>\n'
                f'<p><a href="{html.escape(BASE)}">{html.escape(SITE)}</a></p>\n</body>\n</html>\n')
        old = open(path, encoding="utf-8").read()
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

    # Карта сайту для пошукових систем і robots.txt
    if BASE:
        newest = iso(news[0].get("date"))[:10] if news else ""
        urls = [(BASE, newest, "weekly", "1.0"), (BASE + "privacy.html", "", "yearly", "0.2")]
        # статичні сторінки розділів, які створює build_pages.py
        for name in sorted(os.listdir(ROOT)):
            if name.endswith(".html") and name not in ("index.html", "404.html", "privacy.html"):
                try:
                    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
                        head = f.read(800)
                except OSError:
                    continue
                if 'content="build_pages"' in head:
                    urls.insert(len(urls) - 1, (BASE + name, "", "weekly", "0.8"))
        urls += [(BASE + "n/" + n["_slug"] + ".html", iso(n.get("date"))[:10], "yearly", "0.6") for n in news]
        body = "\n".join(
            "  <url><loc>{}</loc>{}<changefreq>{}</changefreq><priority>{}</priority></url>".format(
                html.escape(u), f"<lastmod>{d}</lastmod>" if re.match(r"^\d{4}-\d{2}-\d{2}$", d) else "", f, pr)
            for u, d, f, pr in urls)
        sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                   '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "\n</urlset>\n")
        robots = f"User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n"
        for name, text in (("sitemap.xml", sitemap), ("robots.txt", robots)):
            path = os.path.join(ROOT, name)
            old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
            if old != text:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text)

    print(f"Новин: {len(news)}; сторінок у n/: {len(wanted)}")


if __name__ == "__main__":
    main()
