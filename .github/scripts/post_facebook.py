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
"""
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
    me = fb_get(PAGE_ID, fields="name")
    lines.append(f"- ✅ Сторінка: **{me.get('name')}** (id {me.get('id')})")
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

if not todo:
    print("Нових новин для Facebook немає.")
sys.exit(1 if errors else 0)
