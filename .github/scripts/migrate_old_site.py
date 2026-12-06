"""
Одноразове перенесення записів і файлів зі старого сайту medbobrovitsa.wordpress.com.

• Забирає всі записи через публічний API WordPress.com (повний текст, дата, фото).
• Завантажує всі фото та PDF зі старого сайту в uploads/old-site/ і замінює посилання на нові.
• Записи стають новинами на новому сайті (content/news.json) з повним текстом.
• Документи (content/documents.json), що вели на старий сайт, отримують локальні файли.
• Звіт пише в .github/migrate-report.md.
"""
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from build_news import iso, slugify  # noqa: E402

SITE = "medbobrovitsa.wordpress.com"
API = f"https://public-api.wordpress.com/rest/v1.1/sites/{SITE}"
OUT = "uploads/old-site"
UA = {"User-Agent": "Mozilla/5.0 (site migration for KNP Bobrovytska oporna likarnia)"}

MEDIA_RE = re.compile(
    r"https?://(?:i\d\.wp\.com/)?(?:%s/wp-content/uploads|medbobrovitsa\.files\.wordpress\.com)/[^\s\"'<>)\]]+" % re.escape(SITE),
    re.I,
)
report = []
downloaded = {}


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def _hex_word(tok):
    """Розшифровує шістнадцятковий шматок назви (так WordPress зберігає кирилицю).
    Повертає (текст, залишок) або None."""
    for end in range(len(tok) - len(tok) % 2, 3, -2):
        try:
            word = bytes.fromhex(tok[:end]).decode("utf-8")
        except Exception:
            continue
        if all(c.isalpha() or c == "№" for c in word):
            return word + tok[end:]
    return None


def nice_name(name):
    """d09dd0b0d0bad0b0d0b7-e2849628-16.05.2025.pdf → nakaz-28-16-05-2025.pdf"""
    base, ext = os.path.splitext(name)
    parts = []
    for tok in base.split("-"):
        dec = _hex_word(tok) if re.fullmatch(r"[0-9a-f]{4,}", tok) else None
        parts.append(dec if dec else tok)
    s = slugify(" ".join(parts))
    return (s or "fail") + ext.lower()


used_local = {}


def download(url):
    clean = url.split("?")[0].split("#")[0]
    clean = re.sub(r"^https?://i\d\.wp\.com/", "https://", clean)
    if clean in downloaded:
        return downloaded[clean]
    m = re.search(r"/(?:wp-content/uploads|files\.wordpress\.com)/(.+)$", clean)
    rel = m.group(1) if m else os.path.basename(clean)
    rel = urllib.parse.unquote(rel)
    folder, fname = os.path.split(rel)
    local = os.path.join(OUT, folder, nice_name(fname)).replace("\\", "/")
    stem, ext = os.path.splitext(local)
    k = 2
    while local in used_local and used_local[local] != clean:
        local = f"{stem}-{k}{ext}"
        k += 1
    used_local[local] = clean
    if not os.path.exists(local):
        os.makedirs(os.path.dirname(local), exist_ok=True)
        try:
            req = urllib.request.Request(clean, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r, open(local, "wb") as f:
                f.write(r.read())
        except Exception as e:
            report.append(f"- ❌ не вдалося завантажити {clean}: {e}")
            downloaded[clean] = None
            return None
    downloaded[clean] = local
    return local


def localize(text):
    def rep(m):
        loc = download(m.group(0))
        return loc if loc else m.group(0)
    return MEDIA_RE.sub(rep, text)


def clean_body(h):
    h = re.sub(r"<!--.*?-->", "", h, flags=re.S)
    h = re.sub(r"<(object|embed|iframe)[^>]*?>.*?</\1>", "", h, flags=re.S | re.I)
    h = re.sub(r"<(object|embed)[^>]*/?>", "", h, flags=re.I)
    h = re.sub(r'\s(srcset|sizes|data-[\w-]+|loading|decoding)="[^"]*"', "", h)
    h = re.sub(r">\s*Скачать\s*<", ">Завантажити<", h)
    h = re.sub(r"\n{3,}", "\n\n", h)
    return h.strip()


def plain(h):
    t = html.unescape(re.sub(r"<[^>]+>", " ", h or ""))
    return re.sub(r"\s+", " ", t).strip()


def shorten(t, n=230):
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(" ", 1)[0]
    return cut.rstrip(",.;:–— ") + "…"


def category(title, text):
    s = (title + " " + text[:200]).lower()
    if re.search(r"запрошу\w* на роботу|ваканс|шукає\b.*(лікар|супергеро)|потрібн\w* (лікар|медсест)", s):
        return "Вакансія"
    if re.search(r"^(про затвердження|наказ|перелік|фінансова звітність|звіт)|тариф", title.lower()):
        return "Документ"
    if re.search(r"оголошення|до відома", s):
        return "Оголошення"
    return "Новина"


# ---------- 1. записи ----------
posts, page = [], 1
while True:
    data = get_json(f"{API}/posts/?number=100&page={page}&order_by=date&order=DESC"
                    "&fields=ID,date,title,content,excerpt,URL,featured_image,status")
    batch = data.get("posts", [])
    posts += batch
    report.append(f"Сторінка API {page}: {len(batch)} записів (усього на сайті: {data.get('found')})")
    if not batch or len(posts) >= data.get("found", 0):
        break
    page += 1
    time.sleep(1)

migrated = []
for p in posts:
    if p.get("status", "publish") != "publish":
        continue
    title = html.unescape(plain(p.get("title", "")))
    body_html = clean_body(p.get("content", ""))
    text = plain(body_html)
    if not title:
        title = shorten(text, 90) or f"Запис від {iso(p['date'])}"
    body_html = localize(body_html)
    image = ""
    if p.get("featured_image"):
        image = download(p["featured_image"]) or ""
    if not image:
        m = re.search(r'<img[^>]+src="(uploads/old-site/[^"]+)"', body_html)
        if m:
            image = m.group(1)
    summary = shorten(plain(p.get("excerpt", "")) or text)
    migrated.append({
        "title": title,
        "date": iso(p["date"])[:10],
        "category": category(title, text),
        "summary": summary,
        "image": image,
        "body": body_html or f"<p>{html.escape(summary)}</p>",
        "link": "",
        "hidden": False,
        "fb_skip": True,
    })
    report.append(f"- ✅ {iso(p['date'])[:10]} · {title}")

# ---------- 2. новини: замінюємо старі записи перенесеними ----------
path = "content/news.json"
with open(path, encoding="utf-8") as f:
    cur = json.load(f)
cur_items = cur if isinstance(cur, list) else cur.get("items", [])
mig_keys = {(m["date"], slugify(m["title"])[:40]) for m in migrated}
keep = []
for n in cur_items:
    from_old = SITE in str(n.get("link", ""))
    same = (iso(n.get("date"))[:10], slugify(n.get("title"))[:40]) in mig_keys
    if from_old or same:
        continue
    keep.append(n)
all_items = keep + migrated
all_items.sort(key=lambda n: iso(n.get("date")), reverse=True)
with open(path, "w", encoding="utf-8") as f:
    json.dump({"items": all_items}, f, ensure_ascii=False, indent=2)
report.append(f"\nНовин після перенесення: {len(all_items)} (з них перенесено: {len(migrated)}, залишено нових: {len(keep)})")

# ---------- 3. документи ----------
path = "content/documents.json"
with open(path, encoding="utf-8") as f:
    docs = json.load(f)
doc_items = docs if isinstance(docs, list) else docs.get("items", [])
for d in doc_items:
    u = str(d.get("url") or "")
    if MEDIA_RE.match(u) and not d.get("file"):
        loc = download(u)
        if loc:
            d["file"] = loc
            d["url"] = ""
            report.append(f"- 📄 документ «{d.get('title')}» → {loc}")
with open(path, "w", encoding="utf-8") as f:
    json.dump({"items": doc_items}, f, ensure_ascii=False, indent=2)

# ---------- 4. сторінки старого сайту (лише для звіту) ----------
try:
    pg = get_json(f"{API}/posts/?type=page&number=100&fields=ID,title,URL")
    report.append("\nСторінки старого сайту:")
    for x in pg.get("posts", []):
        report.append(f"- {html.unescape(x.get('title', ''))} — {x.get('URL')}")
except Exception as e:
    report.append(f"Не вдалося отримати сторінки: {e}")

ok = sum(1 for v in downloaded.values() if v)
report.insert(0, f"# Перенесення зі старого сайту\n\nФайлів завантажено: {ok}, помилок: {len(downloaded) - ok}\n")
with open(".github/migrate-report.md", "w", encoding="utf-8") as f:
    f.write("\n".join(report) + "\n")
print("\n".join(report))
