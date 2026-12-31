"""Виправити текст уже опублікованого допису на сторінці Facebook.

Читає .github/facebook-edit.json: список {"post": id допису, "message": новий текст, "done": false}.
Для кожного запису з done=false змінює текст допису через Graph API і ставить done=true.
Токен і id сторінки — лише із секретів GitHub (FB_PAGE_TOKEN, FB_PAGE_ID).
"""
import json, os, sys, urllib.parse, urllib.request, urllib.error

PATH = ".github/facebook-edit.json"
PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()
if not (PAGE_ID and TOKEN):
    sys.exit("Немає FB_PAGE_ID або FB_PAGE_TOKEN у секретах.")
jobs = json.load(open(PATH, encoding="utf-8")) if os.path.exists(PATH) else []
errors = 0
for j in jobs:
    if j.get("done") or not j.get("post") or not str(j.get("message") or "").strip():
        continue
    pid = j["post"] if "_" in j["post"] else f"{PAGE_ID}_{j['post']}"
    data = urllib.parse.urlencode({"message": j["message"].strip(), "access_token": TOKEN}).encode()
    req = urllib.request.Request(f"https://graph.facebook.com/v21.0/{pid}", data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read().decode())
        ok = res.get("success", True)
        print(f"Текст допису «{j.get('news', '')}» оновлено: {ok}")
        j["done"] = bool(ok)
        if not ok:
            errors += 1
    except urllib.error.HTTPError as e:
        print(f"ПОМИЛКА Facebook для «{j.get('news', '')}»: {e.code} {e.read().decode(errors='replace')}")
        errors += 1
with open(PATH, "w", encoding="utf-8") as f:
    json.dump(jobs, f, ensure_ascii=False, indent=1)
sys.exit(1 if errors else 0)
