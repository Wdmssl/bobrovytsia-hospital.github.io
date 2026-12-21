"""
Перевірка й виправлення прев'ю допису у Facebook для новини сайту.
Запуск: Actions → «Facebook: виправити прев'ю» → вказати частину адреси новини.

• Просить Facebook перечитати сторінку новини й показує, яке фото він бачить.
• Знаходить допис сторінки з посиланням на цю новину й показує, яке фото в ньому.
• Якщо REPOST=так: публікує допис заново (з тим самим текстом і посиланням),
  а старий допис без фото видаляє.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from build_news import BASE, assign_slugs, items, iso, load  # noqa: E402

API = "https://graph.facebook.com/v24.0"
PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()
WHICH = os.environ.get("NEWS", "").strip()
REPOST = os.environ.get("REPOST", "").strip().lower() in ("так", "yes", "1", "true")


def call(method, path, **params):
    params["access_token"] = TOKEN
    data = urllib.parse.urlencode(params).encode()
    if method == "GET":
        req = urllib.request.Request(f"{API}/{path}?" + data.decode())
    else:
        req = urllib.request.Request(f"{API}/{path}", data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return {"error": e.read().decode(errors="replace")[:500]}


news = [n for n in items(load("news.json", {})) if n.get("title") and not n.get("hidden")]
news.sort(key=lambda n: iso(n.get("date")), reverse=True)
assign_slugs(news)
match = [n for n in news if WHICH and WHICH in n["_slug"]]
if len(match) != 1:
    print("Новину не знайдено однозначно:", [n["_slug"] for n in match][:5])
    sys.exit(1)
n = match[0]
link = BASE + "n/" + n["_slug"] + ".html"
print("Новина:", n["title"], "\n", link)

sc = call("POST", "", id=link, scrape="true")
print("Facebook бачить фото:", [i.get("url") for i in sc.get("image", [])] or sc)

posts = call("GET", f"{PAGE_ID}/published_posts", limit="25",
             fields="id,message,created_time,full_picture,attachments{url,unshimmed_url,title,media}")
found = []
for p in posts.get("data", []):
    blob = json.dumps(p.get("attachments") or {}, ensure_ascii=False)
    if n["_slug"] in urllib.parse.unquote(blob) or n["_slug"] in blob:
        found.append(p)
for p in found:
    att = ((p.get("attachments") or {}).get("data") or [{}])[0]
    print("Допис", p["id"], p.get("created_time"), "\n  фото допису:", p.get("full_picture") or "НЕМАЄ",
          "\n  фото вкладення:", ((att.get("media") or {}).get("image") or {}).get("src") or "НЕМАЄ")
if not found:
    print("Допис з посиланням на цю новину не знайдено.", posts.get("error", ""))

if REPOST and found:
    old = found[0]
    msg = old.get("message") or (n["title"] + ("\n\n" + n["summary"] if n.get("summary") else ""))
    res = call("POST", f"{PAGE_ID}/feed", message=msg, link=link)
    if res.get("id"):
        print("Опубліковано заново:", res["id"])
        d = call("DELETE", old["id"])
        print("Старий допис видалено:" if d.get("success") else "Старий допис НЕ видалено:", old["id"], d)
    else:
        print("Не вдалося опублікувати заново:", res)
        sys.exit(1)
