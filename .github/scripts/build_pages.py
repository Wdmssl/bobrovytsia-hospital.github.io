#!/usr/bin/env python3
"""Статичні сторінки розділів сайту — для пошукових систем.

Основний сайт відкриває розділи через «#» в адресі (#doctors, #prices…), а Google такі
адреси не розрізняє і бачить увесь сайт як одну сторінку. Тому для кожного розділу тут
створюється звичайна HTML-сторінка з тим самим вмістом і власною адресою:
  likari.html, posluhy.html, kt.html, tsiny.html, viddilennia.html, kontakty.html,
  pro-likarniu.html, vakansii.html, dokumenty.html і сторінки з content/pages.json.
Крім того, у index.html оновлюється службова розмітка «це лікарня» (schema.org Hospital)
і канонічна адреса. Карту сайту (sitemap.xml) потім складає build_news.py.

Запуск: python .github/scripts/build_pages.py .
"""
import html
import json
import os
import re
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_news import ROOT, BASE, SITE, GC, settings, load, items, body_html, plain, abs_url, asset_version, iso, fmt_date, assign_slugs  # noqa: E402

MARK = '<meta name="generator" content="build_pages">'
RESERVED = {"index.html", "404.html", "privacy.html"}
e = html.escape


def tel(num):
    d = re.sub(r"\D", "", str(num or ""))
    if len(d) == 10 and d.startswith("0"):
        return "+38" + d
    if d.startswith("380"):
        return "+" + d
    return d


def small(path, w=480):
    """Зменшена копія фото, якщо optimize.py її вже зробив."""
    if not path:
        return ""
    stem, ext = os.path.splitext(path)
    cand = f"{stem}.w{w}{ext}"
    return cand if os.path.exists(os.path.join(ROOT, cand)) else path


def lines(t):
    return [x.strip() for x in str(t or "").split("\n") if x.strip()]


# ---------- дані ----------
about = load("about.json", {})
deps = load("departments.json", {})
docs_ = load("doctors.json", {})
serv = load("services.json", {})
prices = load("prices.json", {})
vac = load("vacancies.json", {})
docu = load("documents.json", {})
pages = [p for p in items(load("pages.json", {})) if p.get("title") and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", str(p.get("slug") or ""))]
phones = [p for p in (settings.get("phones") or []) if isinstance(p, dict) and p.get("number")]
ADDRESS = settings.get("address") or ""

# Куди ведуть внутрішні посилання основного сайту (#…) на статичних сторінках
ROUTES = {"#doctors": "likari.html", "#services": "posluhy.html", "#ct": "kt.html", "#prices": "tsiny.html",
          "#departments": "viddilennia.html", "#equipment": "viddilennia.html#obladnannia", "#contacts": "kontakty.html",
          "#management": "pro-likarniu.html", "#vacancies": "vakansii.html", "#documents": "dokumenty.html",
          "#news": "novyny.html", "#archive": "novyny.html"}
for p in pages:
    if p["slug"] + ".html" not in RESERVED:
        ROUTES["#page/" + p["slug"]] = p["slug"] + ".html"


def fix_links(h):
    def repl(m):
        href = html.unescape(m.group(1))
        if href in ROUTES:
            return f'href="{e(ROUTES[href])}"'
        if href.startswith("#"):
            return f'href="./{e(href)}"'
        return m.group(0)
    return re.sub(r'href="(#[^"]*)"', repl, h)


def rich(t):
    return fix_links(body_html(t))


# ---------- службова розмітка «це лікарня» ----------
def hospital_ld():
    parts = [x.strip() for x in ADDRESS.split(",") if x.strip()]
    postal = next((x for x in parts if re.fullmatch(r"\d{5}", x)), "")
    city = next((re.sub(r"^м\.\s*", "", x) for x in parts if x.startswith("м.")), "")
    region = next((x.replace("обл.", "область") for x in parts if "обл" in x), "")
    street = ", ".join(x for x in parts if x not in (postal,) and not x.startswith("м.") and "обл" not in x)
    main_phone = next((p for p in phones if "иймальн" in (p.get("label") or "")), phones[1] if len(phones) > 1 else None)
    poly = next((p for p in phones if "оліклін" in (p.get("label") or "")), None)
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    ld = {
        "@context": "https://schema.org", "@type": "Hospital", "name": SITE,
        "alternateName": ["Бобровицька опорна лікарня", "Бобровицька центральна районна лікарня"],
        "url": BASE, "logo": BASE + "assets/icon-192.png",
        "image": abs_url(BASE, settings.get("share_image") or "assets/share.png"),
        "address": {"@type": "PostalAddress", "streetAddress": street, "addressLocality": city,
                    "addressRegion": region, "postalCode": postal, "addressCountry": "UA"},
        "openingHoursSpecification": [{"@type": "OpeningHoursSpecification", "dayOfWeek": days,
                                       "opens": "00:00", "closes": "23:59"}],
    }
    if main_phone:
        ld["telephone"] = tel(main_phone["number"])
    if settings.get("email"):
        ld["email"] = settings["email"]
    if settings.get("edrpou"):
        ld["identifier"] = {"@type": "PropertyValue", "propertyID": "ЄДРПОУ", "value": str(settings["edrpou"])}
    if settings.get("facebook_url"):
        ld["sameAs"] = [settings["facebook_url"]]
    if poly:
        ld["department"] = [{"@type": "MedicalClinic", "name": "Поліклінічне відділення", "telephone": tel(poly["number"]),
                             "openingHoursSpecification": [{"@type": "OpeningHoursSpecification",
                                                            "dayOfWeek": days[:5], "opens": "09:00", "closes": "17:00"}]}]
    return ld


def ld_json(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


# ---------- шаблон ----------
NAV = [("likari.html", "Лікарі"), ("posluhy.html", "Послуги"), ("kt.html", "КТ"), ("tsiny.html", "Ціни"),
       ("viddilennia.html", "Відділення"), ("novyny.html", "Новини"), ("kontakty.html", "Контакти")]
ver = asset_version()
gc = (f'<script data-goatcounter="https://{GC}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>\n'
      if GC else "")
foot_phones = " · ".join(f'{e(p.get("label") or "")}: <a href="tel:{tel(p["number"])}">{e(p["number"])}</a>' for p in phones[:4])


def page(fname, title, desc, h1, crumb, body, spa, extra_ld=None, lead=""):
    url = BASE + fname
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Головна", "item": BASE},
        {"@type": "ListItem", "position": 2, "name": crumb, "item": url}]}
    lds = "".join(f'<script type="application/ld+json">{ld_json(x)}</script>\n' for x in [crumbs] + ([extra_ld] if extra_ld else []))
    cur = ' aria-current="page"'
    nav = "".join(f'<a href="{f}"{cur if f == fname else ""}>{e(t)}</a>' for f, t in NAV)
    links = " · ".join(f'<a href="{f}">{e(t)}</a>' for f, t in
                       [("pro-likarniu.html", "Про лікарню")] + NAV + [("vakansii.html", "Вакансії"), ("dokumenty.html", "Документи")]
                       + [(p["slug"] + ".html", p["title"]) for p in pages if p["slug"] + ".html" not in RESERVED])
    return f"""<!DOCTYPE html>
<html lang="uk">
<head>
<meta charset="UTF-8">
{MARK}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{e(SITE)}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}">
<meta property="og:image" content="{e(abs_url(BASE, settings.get('share_image') or 'assets/share.png'))}">
<meta property="og:locale" content="uk_UA">
<link rel="icon" href="assets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="assets/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/style.css?v={e(ver)}">
{lds}{gc}</head>
<body class="static-page">
<header class="main static-head"><div class="wrap">
  <a class="logo" href="./" aria-label="На головну">
    <svg width="44" height="44" viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="14" fill="#0b6e6e"/><path d="M20 10h8v10h10v8H28v10h-8V28H10v-8h10z" fill="#fff"/><circle cx="38" cy="10" r="5" fill="#e8573f"/></svg>
    <span><b>Бобровицька опорна лікарня</b><small>Комунальне некомерційне підприємство</small></span>
  </a>
  <nav class="static-nav sp-nav" aria-label="Розділи">{nav}</nav>
</div></header>
<main><section><div class="wrap"><article class="article sp">
  <nav class="sp-crumbs" aria-label="Ви тут"><a href="./">Головна</a> › {e(crumb)}</nav>
  <h1>{e(h1)}</h1>
  {f'<p class="sp-lead">{e(lead)}</p>' if lead else ''}
  {body}
  <p class="sp-full"><a class="btn btn-accent" href="./{e(spa)}">Відкрити розділ на сайті лікарні →</a></p>
</article></div></section></main>
<footer class="static-foot"><div class="wrap">
  <b>{e(SITE)}</b><br>{e(ADDRESS)}<br>{foot_phones}<br>
  <span class="sp-foot-links">{links} · <a href="privacy.html">Політика конфіденційності</a></span>
</div></footer>
</body>
</html>
"""


def table(rows, head=None, cls="sp-table"):
    th = f"<thead><tr>{''.join(f'<th>{h}</th>' for h in head)}</tr></thead>" if head else ""
    return f'<div class="sp-scroll"><table class="{cls}">{th}<tbody>{"".join(rows)}</tbody></table></div>'


def phone_rows(only=None):
    out = []
    for p in phones:
        if only and not any(k in (p.get("label") or "") for k in only):
            continue
        out.append(f'<tr><td>{e(p.get("label") or "")}</td><td><a href="tel:{tel(p["number"])}"><b>{e(p["number"])}</b></a></td>'
                   f'<td>{e(p.get("hours") or "")}</td></tr>')
    return out


def ct_group():
    return next((g for g in (prices.get("groups") or []) if re.search(r"КТ|томограф", g.get("title") or "")), None)


def price_rows(g):
    rows = []
    for it in g.get("items") or []:
        note = f'<br><small>{e(it["note"])}</small>' if it.get("note") else ""
        p2 = f'<br><small>{e(it.get("price2_label") or "")}: {e(str(it["price2"]))} грн</small>' if it.get("price2") else ""
        rows.append(f'<tr><td>{e(it.get("name") or "")}{note}</td><td class="sp-num">{e(str(it.get("price") or ""))} грн{p2}</td></tr>')
    return rows


# ---------- сторінки ----------
def build():
    out = {}
    cab = {d.get("name"): d.get("cabinet") for d in (serv.get("poly_doctors") or []) if d.get("name")}

    # Лікарі
    cards = []
    for d in items(docs_):
        if not d.get("name"):
            continue
        img = (f'<img src="{e(small(d["photo"]))}" alt="{e(d["name"])}" loading="lazy" width="480" height="600">'
               if d.get("photo") else "")
        extra = "".join(f"<li>{e(x)}</li>" for x in lines(d.get("details")))
        cards.append(f'<div class="sp-card">{img}<div class="sp-card-b"><h3>{e(d["name"])}</h3>'
                     + (f'<p class="sp-role">{e(d["role"])}</p>' if d.get("role") else "")
                     + (f'<p>{e(d["position"])}</p>' if d.get("position") else "")
                     + (f"<ul>{extra}</ul>" if extra else "")
                     + (f'<p class="sp-cab">Поліклініка: {e(cab[d["name"]])}</p>' if cab.get(d["name"]) else "")
                     + "</div></div>")
    lead_rows = "".join(f'<li><b>{e(l.get("name") or "")}</b> — {e(l.get("position") or "")}</li>'
                        for l in (about.get("leadership") or []) if l.get("name"))
    specs = []
    for d in items(docs_):
        s = re.sub(r"^Лікар-", "", d.get("position") or "").split(" дорослий")[0].strip()
        s = s[:1].lower() + s[1:]
        if s and s not in specs:
            specs.append(s)
    out["likari.html"] = page(
        "likari.html", "Лікарі Бобровицької опорної лікарні — спеціалісти, кабінети, запис",
        f"Лікарі КНП «Бобровицька опорна лікарня» у Бобровиці: {', '.join(specs[:6])} та інші. Посади, кабінети поліклініки, запис на прийом.",
        "Лікарі", "Лікарі", (f"<h2>Керівництво</h2><ul>{lead_rows}</ul>" if lead_rows else "")
        + "<h2>Лікарі лікарні</h2>" + f'<div class="sp-grid">{"".join(cards)}</div>'
        + '<p>Записатися на прийом: <a href="posluhy.html">як записатися до лікаря</a>.</p>',
        "#doctors", lead=plain(docs_.get("intro"), 400))

    # Послуги
    rows = [f'<tr><td>{e(r.get("label") or "")}</td><td>{e(r.get("value") or "")}</td></tr>' for r in serv.get("poly_rows") or []]
    h24 = settings.get("health24_url") or ""
    custom = "".join(f'<li><a href="{e(p["slug"])}.html">{e(p["title"])}</a></li>' for p in pages if p["slug"] + ".html" not in RESERVED)
    out["posluhy.html"] = page(
        "posluhy.html", "Послуги та запис до лікаря — Бобровицька опорна лікарня",
        "Як записатися до лікаря в Бобровицькій опорній лікарні: поліклініка, безоплатний прийом за е-направленням, онлайн-запис через Health24, КТ, платні послуги.",
        "Послуги та запис до лікаря", "Послуги",
        "<h2>Поліклінічне відділення</h2>" + table(rows)
        + (rich(serv.get("poly_note")) if serv.get("poly_note") else "")
        + "<h2>Як записатися</h2>" + table(phone_rows(["оліклін", "КТ", "иймальн"]), ["Куди", "Телефон", "Години"])
        + (f'<p><a class="btn btn-line" href="{e(h24)}" rel="noopener">Записатися онлайн через Health24</a></p>' if h24 else "")
        + rich(serv.get("poly_details"))
        + "<h2>Комп'ютерна томографія</h2>" + rich(plain(serv.get("ct_text"), 300)) + '<p><a href="kt.html">Детальніше про КТ, запис і ціни →</a></p>'
        + "<h2>Платні послуги</h2>" + rich(serv.get("paid_text")) + '<p><a href="tsiny.html">Ціни на платні послуги →</a></p>'
        + (f"<h2>Корисно знати</h2><ul>{custom}</ul>" if custom else ""),
        "#services")

    # КТ
    g = ct_group()
    steps = "".join(f"<li>{e(s)}</li>" for s in serv.get("ct_steps") or [])
    ct_img = (f'<img class="cover" src="{e(small(serv["ct_image"], 800))}" alt="Комп\'ютерний томограф Бобровицької опорної лікарні">'
              if serv.get("ct_image") else "")
    ct_phone = serv.get("ct_phone") or ""
    prep = next((p for p in pages if "підгот" in p["title"].lower()), None)
    out["kt.html"] = page(
        "kt.html", "КТ у Бобровиці — комп'ютерна томографія: запис і ціни",
        f"Комп'ютерна томографія (КТ) у КНП «Бобровицька опорна лікарня»: безоплатно за е-направленням або платно за тарифом. Запис: {ct_phone}.",
        serv.get("ct_title") or "Комп'ютерна томографія (КТ)", "КТ",
        ct_img + rich(serv.get("ct_text"))
        + (f"<h2>Як записатися</h2><ol>{steps}</ol>" if steps else "")
        + (f'<p>Плановий запис: <a href="tel:{tel(ct_phone)}"><b>{e(ct_phone)}</b></a> {e(serv.get("ct_hours") or "")}</p>' if ct_phone else "")
        + (f"<p>{e(serv['ct_note'])}</p>" if serv.get("ct_note") else "")
        + (f"<h2>Ціни на КТ</h2>" + table(price_rows(g), ["Дослідження", "Ціна"]) + (f'<p><small>{e(g.get("source") or "")}</small></p>' if g.get("source") else "") if g else "")
        + (f'<p><a href="{e(prep["slug"])}.html">{e(prep["title"])} →</a></p>' if prep else ""),
        "#ct")

    # Ціни
    groups = prices.get("groups") or []
    n_items = sum(len(x.get("items") or []) for x in groups)
    body = (rich(prices.get("intro")) + (f'<p class="sp-note">{e(prices["notice"])}</p>' if prices.get("notice") else ""))
    toc = "".join(f'<li><a href="#g{i}">{e(x.get("title") or "")}</a></li>' for i, x in enumerate(groups))
    body += f'<ul class="sp-toc">{toc}</ul>'
    for i, x in enumerate(groups):
        src = (f'<p><small>{e(x.get("source") or "")}'
               + (f' · <a href="{e(x["file"])}">документ</a>' if x.get("file") else "") + "</small></p>")
        body += f'<h2 id="g{i}">{e(x.get("title") or "")}</h2>' + table(price_rows(x), ["Послуга", "Ціна"]) + src
    out["tsiny.html"] = page(
        "tsiny.html", "Ціни на платні медичні послуги — Бобровицька опорна лікарня",
        f"Вартість {n_items} платних медичних послуг у Бобровицькій опорній лікарні: консультації, аналізи, УЗД, КТ, рентген, процедури. Ціни затверджені наказами лікарні.",
        prices.get("title") or "Ціни на платні послуги", "Ціни", body, "#prices")

    # Відділення
    body = rich(deps.get("intro"))
    for d in deps.get("items") or []:
        if d.get("title"):
            tags = ", ".join(d.get("tags") or [])
            body += f"<h2>{e(d['title'])}</h2>" + rich(d.get("text")) + (f"<p><small>{e(tags)}</small></p>" if tags else "")
    if deps.get("rehab_title"):
        pts = "".join(f"<li>{e(x)}</li>" for x in deps.get("rehab_points") or [])
        body += f"<h2>{e(deps['rehab_title'])}</h2>" + rich(deps.get("rehab_text")) + (f"<ul>{pts}</ul>" if pts else "")
    if deps.get("diagnostics"):
        body += "<h2>Діагностика</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in deps["diagnostics"]) + "</ul>"
    eq = deps.get("equipment") or []
    if eq:
        body += '<h2 id="obladnannia">Обладнання</h2><div class="sp-grid">'
        for x in eq:
            img = f'<img src="{e(small(x["photo"]))}" alt="{e(x.get("title") or "")}" loading="lazy">' if x.get("photo") else ""
            body += f'<div class="sp-card">{img}<div class="sp-card-b"><h3>{e(x.get("title") or "")}</h3><p>{e(plain(x.get("text"), 400))}</p></div></div>'
        body += "</div>"
    out["viddilennia.html"] = page(
        "viddilennia.html", "Відділення та обладнання — Бобровицька опорна лікарня",
        "Відділення КНП «Бобровицька опорна лікарня»: приймальне, хірургічне, терапевтичне, пологове, інтенсивна терапія, паліативне, поліклініка й реабілітація. Сучасне обладнання.",
        "Відділення та обладнання", "Відділення", body, "#departments")

    # Контакти
    maps = "https://www.google.com/maps/search/?api=1&query=" + quote(f"{SITE} {ADDRESS}")
    extra = []
    if settings.get("email"):
        extra.append(f'<tr><td>Email</td><td colspan="2"><a href="mailto:{e(settings["email"])}">{e(settings["email"])}</a></td></tr>')
    if settings.get("facebook_url"):
        extra.append(f'<tr><td>Facebook</td><td colspan="2"><a href="{e(settings["facebook_url"])}" rel="noopener">Сторінка лікарні у Facebook</a></td></tr>')
    out["kontakty.html"] = page(
        "kontakty.html", "Контакти Бобровицької опорної лікарні — телефони, адреса, графік",
        f"Адреса: {ADDRESS}. Приймальне відділення цілодобово. Телефони відділень, запис до поліклініки й на КТ, email, графік роботи.",
        "Контакти", "Контакти",
        f'<p class="sp-lead"><b>Адреса:</b> {e(ADDRESS)} · <a href="{e(maps)}" rel="noopener">Відкрити на мапі</a></p>'
        + (f"<p><b>Графік:</b> {e(settings['schedule'])}</p>" if settings.get("schedule") else "")
        + "<h2>Телефони</h2>" + table(phone_rows() + extra, ["Відділення", "Телефон", "Години"])
        + (f"<p><small>Код ЄДРПОУ: {e(str(settings['edrpou']))}</small></p>" if settings.get("edrpou") else ""),
        "#contacts", extra_ld=hospital_ld())

    # Про лікарню
    body = rich(about.get("text"))
    hl = "".join(f'<li><b>{e(h.get("title") or "")}</b> — {e(h.get("text") or "")}</li>' for h in about.get("highlights") or [])
    if hl:
        body += f"<ul>{hl}</ul>"
    lr = "".join(f'<li><b>{e(l.get("name") or "")}</b> — {e(l.get("position") or "")}</li>' for l in about.get("leadership") or [] if l.get("name"))
    if lr:
        body += f"<h2>Керівництво</h2><ul>{lr}</ul>"
    if about.get("structure"):
        body += "<h2>Структура</h2>"
        for s in about["structure"]:
            body += f"<h3>{e(s.get('title') or '')}</h3><ul>" + "".join(f"<li>{e(x)}</li>" for x in lines(s.get("items"))) + "</ul>"
    if about.get("history"):
        body += "<h2>Історія</h2>" + rich(about.get("history_intro")) + "<ul>" + "".join(
            f'<li><b>{e(h.get("year") or "")}</b> — {e(h.get("text") or "")}</li>' for h in about["history"]) + "</ul>"
        body += rich(about.get("history_text"))
    out["pro-likarniu.html"] = page(
        "pro-likarniu.html", "Про лікарню — КНП «Бобровицька опорна лікарня»: історія, керівництво, структура",
        plain(about.get("text"), 160) or f"Про {SITE}.", about.get("title") or "Про лікарню", "Про лікарню", body, "#management")

    # Вакансії
    rows = [f'<tr><td><b>{e(v.get("title") or "")}</b>' + (f'<br><small>{e(v["text"])}</small>' if v.get("text") else "")
            + f'</td><td>{e(v.get("count") or "")}</td></tr>' for v in vac.get("items") or [] if v.get("title")]
    body = rich(vac.get("intro")) + (table(rows, ["Посада", "Кількість"]) if rows else "<p>Відкритих вакансій зараз немає.</p>")
    for k, t in (("requirements", "Вимоги"), ("offer", "Ми пропонуємо")):
        if vac.get(k):
            body += f"<h2>{t}</h2>" + rich(vac[k])
    body += rich(vac.get("outro"))
    if vac.get("phone"):
        body += f'<p>Телефон: <a href="tel:{tel(vac["phone"])}"><b>{e(vac["phone"])}</b></a></p>'
    if vac.get("email"):
        body += f'<p>Email: <a href="mailto:{e(vac["email"])}">{e(vac["email"])}</a></p>'
    titles = ", ".join(v["title"] for v in vac.get("items") or [] if v.get("title"))
    out["vakansii.html"] = page(
        "vakansii.html", "Вакансії — Бобровицька опорна лікарня, робота в Бобровиці",
        f"Робота в КНП «Бобровицька опорна лікарня»: {titles}." if titles else "Вакансії КНП «Бобровицька опорна лікарня».",
        "Вакансії", "Вакансії", body, "#vacancies")

    # Документи
    li = []
    for d in docu.get("items") or []:
        href = d.get("file") or d.get("url")
        if d.get("title") and href:
            li.append(f'<li><a href="{e(href)}">{e(d["title"])}</a>' + (f' <small>— {e(d["subtitle"])}</small>' if d.get("subtitle") else "") + "</li>")
    out["dokumenty.html"] = page(
        "dokumenty.html", "Документи — КНП «Бобровицька опорна лікарня»",
        "Документи КНП «Бобровицька опорна лікарня»: накази про платні послуги, тарифи, звіти та інші офіційні документи.",
        "Документи", "Документи", f"<ul>{''.join(li)}</ul>", "#documents")

    # Новини: список посилань на всі сторінки новин (n/…), щоб Google знаходив їх не лише через карту сайту
    news = [n for n in items(load("news.json", {})) if n.get("title") and not n.get("hidden")]
    news.sort(key=lambda n: iso(n.get("date")), reverse=True)
    assign_slugs(news)
    years, parts = [], []
    for n in news:
        y = iso(n.get("date"))[:4] or "Без дати"
        if not years or years[-1][0] != y:
            years.append((y, []))
        years[-1][1].append(f'<li style="padding:12px 0;border-bottom:1px solid var(--line)">'
                            f'<small style="display:block;color:var(--muted)">{e(fmt_date(n.get("date")))}</small>'
                            f'<a href="n/{e(n["_slug"])}.html">{e(n["title"])}</a></li>')
    for y, rows in years:
        parts.append(f'<h2>{e(y)}</h2><ul style="list-style:none;padding:0;margin:0 0 8px">{"".join(rows)}</ul>')
    out["novyny.html"] = page(
        "novyny.html", "Новини — КНП «Бобровицька опорна лікарня»",
        f"Новини та оголошення КНП «Бобровицька опорна лікарня»: події, нове обладнання, графіки роботи, вакансії. Усього публікацій: {len(news)}.",
        "Новини лікарні", "Новини", "".join(parts), "#news",
        lead=f"Усі публікації лікарні від найновіших до найстаріших — {len(news)}.")

    # Сторінки з content/pages.json
    for p in pages:
        fname = p["slug"] + ".html"
        if fname in RESERVED or fname in out:
            continue
        img = f'<img class="cover" src="{e(small(p["image"], 800))}" alt="">' if p.get("image") else ""
        out[fname] = page(fname, f'{p["title"]} — {SITE}', plain(p.get("body"), 160) or p["title"],
                          p["title"], p["title"], img + rich(p.get("body")), "#page/" + p["slug"])
    return out


FULL_NAME = "КНП «Бобровицька опорна лікарня» Бобровицької міської ради"


def website_ld():
    """Назва сайту для результатів пошуку Google (інакше Google показує назву основного домену)."""
    return {"@context": "https://schema.org", "@type": "WebSite", "name": FULL_NAME,
            "alternateName": ["КНП «Бобровицька опорна лікарня»", "Бобровицька опорна лікарня"], "url": BASE}


def update_index():
    """Канонічна адреса й розмітка «це лікарня» в index.html (між позначками seo)."""
    path = os.path.join(ROOT, "index.html")
    src = orig = open(path, encoding="utf-8").read()
    block = ("<!--seo:start-->\n" + (f'<link rel="canonical" href="{e(BASE)}">\n' if BASE else "")
             + f'<script type="application/ld+json">{ld_json(hospital_ld())}</script>\n'
             + f'<script type="application/ld+json">{ld_json(website_ld())}</script>\n<!--seo:end-->')
    # заголовок і опис головної сторінки — під те, що люди шукають
    city = next((re.sub(r"^м\.\s*", "", x.strip()) for x in ADDRESS.split(",") if x.strip().startswith("м.")), "")
    title = f"{SITE} — {city}: лікарі, запис, КТ, ціни" if city else SITE
    desc = (f"Офіційний сайт {SITE}" + (f", м. {city}" if city else "")
            + ": цілодобовий стаціонар і приймальне відділення, пологове, поліклініка, комп'ютерна томографія."
            + " Лікарі, запис на прийом, ціни на послуги, контакти.")
    src = re.sub(r"<title>.*?</title>", lambda m: f"<title>{e(title, quote=False)}</title>", src, count=1, flags=re.S)
    src = re.sub(r'<meta name="description" content="[^"]*">', lambda m: f'<meta name="description" content="{e(desc)}">', src, count=1)
    src = re.sub(r'<meta property="og:title" content="[^"]*">', lambda m: f'<meta property="og:title" content="{e(title)}">', src, count=1)
    if "<!--seo:start-->" in src:
        new = re.sub(r"<!--seo:start-->.*?<!--seo:end-->", lambda m: block, src, flags=re.S)
    else:
        new = src.replace("</head>", block + "\n</head>", 1)
    if new != orig:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new)


def main():
    out = build()
    for name, text in out.items():
        path = os.path.join(ROOT, name)
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old is not None and MARK not in old:
            print(f"Пропускаю {name}: такий файл уже є і створений не цим скриптом.")
            continue
        if old != text:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
    # прибрати сторінки, яких більше немає (лише створені цим скриптом)
    for name in os.listdir(ROOT):
        if name.endswith(".html") and name not in out and name not in RESERVED:
            path = os.path.join(ROOT, name)
            try:
                head = open(path, encoding="utf-8").read(800)
            except OSError:
                continue
            if MARK in head:
                os.remove(path)
    if BASE:
        update_index()
    print(f"Статичних сторінок: {len(out)}")


if __name__ == "__main__":
    main()
