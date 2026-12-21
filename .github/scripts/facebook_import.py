"""
Імпорт дописів зі сторінки лікарні у Facebook в новини сайту
(так само, як на сайті відділу культури).

• Бере нові дописи через Graph API (секрети FB_PAGE_ID і FB_PAGE_TOKEN — ті самі,
  що й для публікації новин у Facebook).
• Кожен допис стає новиною в content/news.json: повний текст, дата, посилання на допис.
• Зберігає на сайті одне фото-обкладинку (uploads/fb/). Галереї та відео лишаються
  у Facebook — у новині є кнопка «Усі фото у Facebook» / «Дивитися відео у Facebook».
• Не дублює:
  – пропускає вже імпортовані дописи (поле fb_id);
  – пропускає дописи, які сайт сам опублікував у Facebook (посилання на сайт);
  – пропускає дописи, що вже є серед новин сайту (та сама назва або той самий текст).
• Імпортовані новини позначаються fb_skip: true, щоб їх не публікувало назад у Facebook.
• Звіт пише в .github/facebook-import.md.
"""
import html
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

API = "https://graph.facebook.com/v24.0"
NEWS = "content/news.json"
SETTINGS = "content/settings.json"
IMG_DIR = "uploads/fb"
REPORT = ".github/facebook-import.md"
MAX_SIDE, QUALITY = 1600, 82
MAX_PAGES = int(os.environ.get("FB_MAX_PAGES", "4") or 4)       # по 25 дописів; для першого імпорту — більше
BACKFILL = os.environ.get("FB_BACKFILL", "") in ("1", "true", "yes")
KYIV = ZoneInfo("Europe/Kyiv")

PAGE_ID = os.environ.get("FB_PAGE_ID", "").strip()
TOKEN = os.environ.get("FB_PAGE_TOKEN", "").strip()
report = []


def log(s):
    print(s)
    report.append(s)


def save_report():
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write(f"# Імпорт новин з Facebook\n\nОстанній запуск: {stamp}\n\n" + "\n".join(report) + "\n")


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "bobrovytsia-hospital-site"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def plain(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(t or "")))).strip()


def norm(t, n=40):
    return re.sub(r"[^0-9a-zа-яіїєґ]+", "", plain(t).lower())[:n]


def shorten(t, n=230):
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(" ", 1)[0]
    return cut.rstrip(",.;:–— ") + "…"


def tidy_caps(line):
    """ДОВГИЙ РЯДОК ВЕЛИКИМИ ЛІТЕРАМИ → звичайне речення (короткі «ОГОЛОШЕННЯ» лишаємо)."""
    letters = re.sub(r"[^A-Za-zА-Яа-яІіЇїЄєҐґ]", "", line)
    if len(letters) > 18 and letters.isupper():
        low = line.lower()
        return re.sub(r"(^|[.!?]\s+)(\W*)(\w)", lambda m: m.group(1) + m.group(2) + m.group(3).upper(), low)
    return line


# загальні звертання («Шановні колеги!», «Увага!») назвою новини не робимо
GREETING = re.compile(r"(?i)^((шановн|дорог|любі)\w*\s+(колег|жител|мешканц|пацієнт|друз|громадян|відвідувач|бобровичан)\w*"
                      r"(\s+\w+\s+громади)?|увага|до уваги|важливо|оголошення)\W*$")


def clean_line(line):
    line = re.sub(r"#\S+", "", line)
    line = re.sub(r"https?://\S+", "", line)
    # прибираємо емодзі й прикраси на початку та в кінці рядка
    line = re.sub(r"^[^\w«\"„(]+", "", line)
    line = re.sub(r"[^\w»\".!?)…]+$", "", line)
    return re.sub(r"\s+", " ", line).strip()


def title_and_line(msg):
    """Назва новини з допису: перше змістовне речення.
    Повертає (назва, номер рядка, чи це весь рядок без скорочень)."""
    lines = msg.splitlines()
    good = [(i, clean_line(l)) for i, l in enumerate(lines)]
    good = [(i, l) for i, l in good if len(re.sub(r"[^\wа-яіїєґ]", "", l.lower())) >= 6]
    if not good:
        return "", -1, False
    pick = next(((i, l) for i, l in good if not GREETING.match(l)), good[0])
    i, line = pick
    line = tidy_caps(line)
    if len(line) <= 120:
        # рядок прибираємо з тексту, лише якщо він перший (інакше текст лишаємо повністю)
        return line, i, pick == good[0]
    first = re.split(r"(?<=[.!?])\s+", line)[0]
    if 15 <= len(first) <= 120:
        return first, i, False
    return shorten(line, 110), i, False


def make_title(msg):
    return title_and_line(msg)[0]


URL_RX = re.compile(r"(https?://[^\s<]+[^\s<.,;:!?)»\"'])")


def to_html(msg):
    paras = [p.strip() for p in re.split(r"\n\s*\n", msg) if p.strip()]
    out = []
    for p in paras:
        t = html.escape(p, quote=False)
        t = URL_RX.sub(lambda m: f'<a href="{m.group(1)}" target="_blank" rel="noopener">{m.group(1)}</a>', t)
        out.append("<p>" + t.replace("\n", "<br>") + "</p>")
    return "".join(out)


def category(text):
    low = text.lower()
    if re.search(r"ваканс|запрошу\w* (на роботу|до команди|до нашої команди|до колективу)|потрібн\w* (лікар|медичн|медсестр)|шука\w* (лікар|медичн|медсестр|супергероя|фахівц)", low):
        return "Вакансія"
    if re.match(r"\W*(оголошення|увага)", low):
        return "Оголошення"
    return "Новина"


def save_cover(url, post_id):
    os.makedirs(IMG_DIR, exist_ok=True)
    local = f"{IMG_DIR}/{post_id.replace('_', '-')}.jpg"
    if os.path.exists(local):
        return local
    try:
        from PIL import Image, ImageOps
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        fd, tmp = tempfile.mkstemp(suffix=".img")
        os.close(fd)
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        with Image.open(tmp) as im:
            im = ImageOps.exif_transpose(im)
            if max(im.size) > MAX_SIDE:
                im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            im.save(local, "JPEG", quality=QUALITY, optimize=True, progressive=True)
        os.remove(tmp)
        return local
    except Exception as e:
        log(f"- ⚠️ обкладинку не збережено ({post_id}): {e}")
        return ""


def attachments(post):
    for a in (post.get("attachments") or {}).get("data", []):
        yield a
        for s in (a.get("subattachments") or {}).get("data", []):
            yield s


def has_video(post):
    return any("video" in (a.get("media_type") or "") or "video" in (a.get("type") or "") for a in attachments(post))


def media_count(post):
    n = 0
    for a in (post.get("attachments") or {}).get("data", []):
        subs = (a.get("subattachments") or {}).get("data", [])
        n += len(subs) if subs else 1
    return n


def site_hosts():
    hosts = {"wdmssl.github.io/bobrovytsia-hospital", "hospital.bobrovycka-gromada.gov.ua"}
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            u = json.load(f).get("site_url") or ""
        p = urllib.parse.urlparse(u)
        if p.netloc:
            hosts.add((p.netloc + p.path).rstrip("/").lower())
    except Exception:
        pass
    return hosts


def from_our_site(post, hosts):
    """Допис, який сайт сам опублікував у Facebook (посилання на сторінку новини сайту)."""
    blobs = [post.get("message") or ""]
    for a in attachments(post):
        for k in ("url", "unshimmed_url"):
            v = a.get(k) or ""
            blobs += [v, urllib.parse.unquote(v)]
        blobs.append(((a.get("target") or {}).get("url")) or "")
    text = " ".join(blobs).lower()
    return any(h in text for h in hosts)


def local_date(created):
    try:
        return datetime.strptime(created[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc).astimezone(KYIV).strftime("%Y-%m-%d")
    except Exception:
        return (created or "")[:10]


def main():
    if not PAGE_ID or not TOKEN:
        log("Секрети FB_PAGE_ID і FB_PAGE_TOKEN не додані — імпорт пропущено.")
        save_report()
        return 0

    with open(NEWS, encoding="utf-8") as f:
        data = json.load(f)
    items = data if isinstance(data, list) else data.get("items", [])
    known_fb = {n.get("fb_id") for n in items if n.get("fb_id")}
    def day(v):
        try:
            return datetime.strptime(str(v)[:10], "%Y-%m-%d").date()
        except Exception:
            return None
    # (назва → дати) — та сама назва вважається дублем лише в межах кількох днів
    known_titles = {}
    for n in items:
        if norm(n.get("title")):
            known_titles.setdefault(norm(n.get("title")), []).append(day(n.get("date")))
    known_texts = {norm(n.get("body") or n.get("summary"), 120) for n in items
                   if len(norm(n.get("body") or n.get("summary"), 120)) >= 60}

    def is_dup(title, msg, date):
        d = day(date)
        if any(k and d and abs((k - d).days) <= 3 for k in known_titles.get(norm(title), [])):
            return True
        fp = norm(msg, 120)
        return len(fp) >= 60 and (fp in known_texts or any(fp in t or t in fp for t in known_texts if len(t) >= 60 and t[:60] == fp[:60]))
    hosts = site_hosts()

    fields = ("id,message,story,created_time,full_picture,permalink_url,status_type,parent_id,"
              "attachments{media_type,type,title,description,url,unshimmed_url,target,"
              "subattachments.limit(50){media_type,type}}")
    url = (f"{API}/{urllib.parse.quote(PAGE_ID)}/published_posts?fields={urllib.parse.quote(fields, safe='{}(),.')}"
           f"&limit=25&access_token={urllib.parse.quote(TOKEN)}")
    added, pages, seen = [], 0, 0
    try:
        while url and pages < MAX_PAGES:
            page = get_json(url)
            pages += 1
            stop = False
            for p in page.get("data", []):
                seen += 1
                pid = p.get("id", "")
                if pid in known_fb:
                    if BACKFILL:
                        continue
                    stop = True              # далі лише старіші, вже імпортовані
                    break
                msg = (p.get("message") or "").strip()
                if p.get("parent_id") or (p.get("status_type") == "shared_story" and not msg):
                    continue                 # репости з інших сторінок без власного тексту
                if not msg and re.search(r"(?i)profile picture|cover photo|профіл|обкладинк", p.get("story") or ""):
                    continue                 # зміна фото профілю чи обкладинки сторінки
                if not re.search(r"[A-Za-zА-Яа-яІіЇїЄєҐґ]{3}", msg):
                    msg = ""                 # лише емодзі чи знаки — вважаємо дописом без тексту
                if from_our_site(p, hosts):
                    continue                 # це новина з сайту, яку сайт сам опублікував у Facebook
                date = local_date(p.get("created_time") or "")
                vid, media = has_video(p), media_count(p)
                link = p.get("permalink_url") or f"https://www.facebook.com/{pid}"

                if len(msg) < 20:
                    # допис без тексту (лише фото чи відео)
                    att = next(iter((p.get("attachments") or {}).get("data") or [{}]), {})
                    att_title = (att.get("title") or "").strip()
                    if re.search(r"(?i)фото з хронолог|timeline photos|mobile uploads|завантаження з моб|cover photos|обкладинк|profile pictures|світлини профілю", att_title):
                        att_title = ""
                    if att_title and re.sub(r"\W", "", att_title.lower()) in re.sub(r"\W", "", "КНП «Бобровицька опорна лікарня» Бобровицька опорна лікарня".lower()):
                        att_title = ""       # підпис — просто назва сторінки
                    title = shorten(msg or att_title, 120) if (msg or att_title) else ("Відео з життя лікарні" if vid else "Фото з життя лікарні")
                    summary = shorten((att.get("description") or "").strip()) or ("Дивіться відео у Facebook." if vid else "Фото з життя лікарні.")
                    cover = save_cover(p["full_picture"], pid) if p.get("full_picture") else ""
                    if not cover and not msg:
                        continue
                    added.append({
                        "title": title, "date": date, "category": "Новина", "summary": summary,
                        "image": cover, "body": "", "link": link, "hidden": False, "fb_skip": True,
                        "source": "facebook", "fb_id": pid, "video": vid, "media": media,
                    })
                    log(f"- 🖼 {date} · {title} (без тексту)")
                    continue

                title, li, whole = title_and_line(msg)
                title = title or f"Новина від {date}"
                if is_dup(title, msg, date):
                    log(f"- ↔️ вже є на сайті: {date} · {title}")
                    continue
                body_msg = msg
                if li >= 0 and whole:
                    # рядок, з якого взято назву, у тексті не повторюємо
                    lines = msg.splitlines()
                    body_msg = "\n".join(lines[:li] + lines[li + 1:]).strip() or msg
                cover = save_cover(p["full_picture"], pid) if p.get("full_picture") else ""
                added.append({
                    "title": title, "date": date, "category": category(msg),
                    "summary": shorten(re.sub(r"https?://\S+|#\S+", "", body_msg)),
                    "image": cover, "body": to_html(body_msg), "link": link,
                    "hidden": False, "fb_skip": True,
                    "source": "facebook", "fb_id": pid, "video": vid, "media": media,
                })
                known_titles.setdefault(norm(title), []).append(day(date))
                known_texts.add(norm(msg, 120))
                log(f"- ✅ {date} · {title}")
            if stop:
                break
            url = (page.get("paging") or {}).get("next")
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:400]
        log(f"❌ Facebook відповів помилкою {e.code}: {detail}")
        log("Перевірте, що FB_PAGE_TOKEN — ключ саме сторінки, з дозволом pages_read_engagement.")
        save_report()
        return 1

    if added:
        items = added + items
        items.sort(key=lambda n: str(n.get("date", "")), reverse=True)
        out = data if isinstance(data, dict) else {}
        out["items"] = items
        with open(NEWS, "w", encoding="utf-8") as f:
            f.write(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    log(f"\nПереглянуто дописів: {seen} (сторінок API: {pages}). Нових новин додано: {len(added)}.")
    save_report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
