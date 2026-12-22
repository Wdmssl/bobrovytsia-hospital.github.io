"""
Публікує нові новини сайту на сторінці лікарні у Facebook.

Потрібні секрети репозиторію (Settings → Secrets and variables → Actions):
  FB_PAGE_ID     — ідентифікатор сторінки Facebook
  FB_PAGE_TOKEN  — довготривалий токен доступу сторінки (Page access token)

Які новини публікуються:
  • нові (ще не опубліковані раніше) і не сховані;
  • без позначки «Не публікувати у Facebook»;
  • з датою не старішою за 14 днів (щоб випадково не опублікувати архів).
Список уже опублікованих зберігається у .github/facebook-posted.json.

Якщо вже опубліковану новину змінили (назву, опис чи фото), Facebook просять
перечитати сторінку новини, щоб оновилося прев'ю допису (.github/facebook-preview.json).
"""
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from build_news import BASE, assign_slugs, items, iso, load  # noqa: E402

PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()
STATE = os.path.join(os.path.dirname(__file__), "..", "facebook-posted.json")
PREVIEW = os.path.join(os.path.dirname(__file__), "..", "facebook-preview.json")
MAX_AGE_DAYS = 14

if not PAGE_ID or not TOKEN:
    print("Facebook не налаштовано (немає FB_PAGE_ID / FB_PAGE_TOKEN) — пропускаю.")
    sys.exit(0)

STATUS = os.path.join(os.path.dirname(__file__), "..", "facebook-status.md")


def fb_get(path, **params):
    params["access_token"] = TOKEN
    url = f"https://graph.facebook.com/{path}?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode())


# Перевірка ключа (нічого не публікує). Результат — у .github/facebook-status.md
lines = ["# Стан підключення до Facebook", ""]
try:
    me = fb_get(PAGE_ID, fields="name,link,username")
    lines.append(f"- ✅ Сторінка: **{me.get('name')}** (id {me.get('id')})")
    if me.get("link") or me.get("username"):
        lines.append(f"- Адреса сторінки: {me.get('link') or ''} {('(@' + me['username'] + ')') if me.get('username') else ''}".rstrip())
except urllib.error.HTTPError as e:
    lines.append(f"- ❌ Ключ не працює: {e.code} {e.read().decode(errors='replace')[:300]}")
    with open(STATUS, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    sys.exit(1)
try:
    dbg = fb_get("debug_token", input_token=TOKEN).get("data", {})
    exp = dbg.get("expires_at")
    lines.append(f"- Тип ключа: {dbg.get('type')}; дійсний: {dbg.get('is_valid')}")
    lines.append("- Термін дії: " + ("безстроковий ✅" if not exp else
                 time.strftime("до %Y-%m-%d %H:%M UTC ⚠️", time.gmtime(exp))))
    lines.append("- Дозволи: " + ", ".join(dbg.get("scopes", [])))
except Exception as e:
    lines.append(f"- Термін дії перевірити не вдалося: {e}")
with open(STATUS, "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
print("\n".join(lines))

news = [n for n in items(load("news.json", {})) if n.get("title") and not n.get("hidden")]
news.sort(key=lambda n: iso(n.get("date")), reverse=True)
assign_slugs(news)

first_run = not os.path.exists(STATE)
posted = set()
if not first_run:
    with open(STATE, encoding="utf-8") as f:
        posted = set(json.load(f))

today = date.today()
if first_run:
    # Перший запуск: усе, що старше за сьогодні, вважаємо вже опублікованим.
    for n in news:
        if iso(n.get("date"))[:10] < today.isoformat():
            posted.add(n["_slug"])

limit = (today - timedelta(days=MAX_AGE_DAYS)).isoformat()
todo = [n for n in news
        if n["_slug"] not in posted
        and not n.get("fb_skip")
        and n.get("source") != "facebook"        # новини, імпортовані з Facebook, назад не публікуємо
        and iso(n.get("date"))[:10] >= limit]
todo.sort(key=lambda n: iso(n.get("date")))


def wait_until_live(url, timeout=420):
    """Чекаємо, поки сторінка новини з'явиться на сайті, щоб Facebook побачив фото й опис."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=15) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(15)
    return False


errors = 0
for n in todo:
    slug = n["_slug"]
    link = BASE + "n/" + slug + ".html"
    parts = [n["title"].strip()]
    if str(n.get("summary") or "").strip():
        parts.append(str(n["summary"]).strip())
    message = "\n\n".join(parts)
    if str(n.get("fb_text") or "").strip():          # окремий текст для Facebook
        message = str(n["fb_text"]).strip()

    if not wait_until_live(link):
        print(f"Сторінка новини ще не доступна, спробую наступного разу: {link}")
        errors += 1
        continue

    data = urllib.parse.urlencode({"message": message, "link": link, "access_token": TOKEN}).encode()
    req = urllib.request.Request(f"https://graph.facebook.com/{PAGE_ID}/feed", data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read().decode())
        print(f"Опубліковано у Facebook: «{n['title']}» (id {res.get('id')})")
        posted.add(slug)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        print(f"ПОМИЛКА Facebook для «{n['title']}»: {e.code} {body}")
        errors += 1

with open(STATE, "w", encoding="utf-8") as f:
    json.dump(sorted(posted), f, ensure_ascii=False, indent=1)


# ---- Оновлення прев'ю вже опублікованих новин, якщо їх змінили на сайті ----
def fingerprint(n):
    raw = json.dumps([n.get("title"), n.get("summary"), n.get("image")], ensure_ascii=False)
    return hashlib.sha1(raw.encode()).hexdigest()[:12]


def wait_for(url, needle, timeout=480):
    """Чекаємо, поки на сайті з'явиться нова версія сторінки (з потрібним фото)."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url + "?t=" + str(int(time.time())), timeout=15) as r:
                if needle in r.read().decode(errors="replace"):
                    return True
        except Exception:
            pass
        time.sleep(20)
    return False


try:
    with open(PREVIEW, encoding="utf-8") as f:
        seen = json.load(f)
except Exception:
    seen = {}
just_posted = {n["_slug"] for n in todo if n["_slug"] in posted}
for n in news:
    slug = n["_slug"]
    if slug not in posted or n.get("source") == "facebook" or iso(n.get("date"))[:10] < limit:
        continue
    fp = fingerprint(n)
    if seen.get(slug) == fp:
        continue
    if slug in just_posted:
        seen[slug] = fp
        continue
    link = BASE + "n/" + slug + ".html"
    needle = str(n.get("image") or n.get("title") or "")
    if not wait_for(link, needle):
        print(f"Сторінка ще не оновилася, прев'ю оновлю наступного разу: {link}")
        continue
    data = urllib.parse.urlencode({"id": link, "scrape": "true", "access_token": TOKEN}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request("https://graph.facebook.com/v24.0/", data=data, method="POST"), timeout=60) as r:
            r.read()
        print(f"Оновлено прев'ю у Facebook: «{n['title']}»")
        seen[slug] = fp
    except urllib.error.HTTPError as e:
        print(f"Не вдалося оновити прев'ю «{n['title']}»: {e.code} {e.read().decode(errors='replace')[:300]}")
        errors += 1
with open(PREVIEW, "w", encoding="utf-8") as f:
    json.dump(seen, f, ensure_ascii=False, indent=1, sort_keys=True)

if not todo:
    print("Нових новин для Facebook немає.")
sys.exit(1 if errors else 0)
