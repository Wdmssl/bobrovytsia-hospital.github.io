/* =====================================================================
   Сайт КНП «Бобровицька опорна лікарня»
   Увесь вміст читається з файлів content/*.json, які редагуються
   через адмін-панель Pages CMS (app.pagescms.org).
   ===================================================================== */
(function () {
  "use strict";

  const FILES = ["settings", "about", "news", "departments", "doctors", "services", "vacancies", "documents", "pages", "holidays", "prices", "media"];
  const D = {};
  const app = document.getElementById("app");
  const MONTHS = ["січня","лютого","березня","квітня","травня","червня","липня","серпня","вересня","жовтня","листопада","грудня"];
  const CAT_CLASS = { "Новина": "news", "Вакансія": "vac", "Документ": "doc", "Оголошення": "news" };

  /* ---------- допоміжні ---------- */
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const arr = (x) => (Array.isArray(x) ? x : []);
  /* списки зберігаються як {"items":[...]} (або просто масив) */
  const listOf = (x) => (Array.isArray(x) ? x : arr(x && x.items));
  /* дата: 2026-12-06, 2026-12-06T10:00, 06.12.2026 або 06/12/2026 → 2026-12-06 */
  function iso(v) {
    v = String(v || "").trim();
    let m = v.match(/^(\d{4})-(\d{2})-(\d{2})/); if (m) return `${m[1]}-${m[2]}-${m[3]}`;
    m = v.match(/^(\d{1,2})[./](\d{1,2})[./](\d{4})/); if (m) return `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}`;
    return v;
  }
  const lines = (t) => String(t || "").split(/\r?\n/).map((x) => x.trim()).filter(Boolean);

  function tel(n) {
    let d = String(n || "").replace(/[^\d+]/g, "");
    if (/^0\d{9}$/.test(d)) d = "+38" + d;
    else if (/^380\d{9}$/.test(d)) d = "+" + d;
    return "tel:" + d;
  }
  function fmtDate(v) {
    const m = iso(v).match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return esc(v);
    return `${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}`;
  }
  const TR = { а:"a",б:"b",в:"v",г:"h",ґ:"g",д:"d",е:"e",є:"ie",ж:"zh",з:"z",и:"y",і:"i",ї:"i",й:"i",к:"k",л:"l",м:"m",н:"n",о:"o",п:"p",р:"r",с:"s",т:"t",у:"u",ф:"f",х:"kh",ц:"ts",ч:"ch",ш:"sh",щ:"shch",ь:"",ю:"iu",я:"ia","'":"","’":"" };
  function slugify(s) {
    return String(s || "").toLowerCase().split("").map((c) => (c in TR ? TR[c] : c)).join("")
      .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60) || "storinka";
  }
  const newsSlug = (n) => (iso(n.date).slice(0, 10) + "-" + slugify(n.title)).replace(/^-/, "");
  const pageSlug = (p) => p.slug ? slugify(p.slug) : slugify(p.title);
  const assetUrl = (p) => {
    if (!p) return "";
    if (/^(https?:)?\/\//.test(p) || p.startsWith("data:")) return p;
    return p.replace(/^\/+/, "");
  };

  /* Текст із редактора: HTML або Markdown → безпечний HTML */
  function rich(t) {
    t = String(t || "").trim();
    if (!t) return "";
    let html;
    if (/<[a-z][\s\S]*>/i.test(t)) html = t;
    else if (window.marked) html = window.marked.parse(t, { breaks: true });
    else html = miniMd(t);
    if (window.DOMPurify) return window.DOMPurify.sanitize(html, { ADD_ATTR: ["target"] });
    return html.replace(/<\s*(script|iframe|object|embed)[\s\S]*?<\/\s*\1\s*>/gi, "").replace(/\son\w+\s*=\s*(".*?"|'.*?'|[^\s>]+)/gi, "");
  }
  function miniMd(t) {
    const inline = (s) => esc(s)
      .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
      .replace(/\*(.+?)\*/g, "<i>$1</i>")
      .replace(/\[(.+?)\]\((.+?)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    return t.split(/\n{2,}/).map((b) => {
      const ls = b.split("\n");
      if (ls.every((l) => /^\s*[-*]\s+/.test(l))) return "<ul>" + ls.map((l) => "<li>" + inline(l.replace(/^\s*[-*]\s+/, "")) + "</li>").join("") + "</ul>";
      const h = b.match(/^(#{1,3})\s+(.*)/);
      if (h) return `<h${h[1].length + 1}>${inline(h[2])}</h${h[1].length + 1}>`;
      return "<p>" + ls.map(inline).join("<br>") + "</p>";
    }).join("");
  }

  /* ---------- завантаження даних ---------- */
  async function load() {
    /* no-cache: браузер щоразу перевіряє, чи змінився файл, але не завантажує його заново, якщо ні.
       Новини — спершу легкий список (news-index.json); повні тексти — лише при відкритті новини. */
    const get = (name) => fetch(`content/${name}.json`, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    const res = await Promise.all(FILES.map((f) => (f === "news" ? get("news-index").then((x) => x || get("news")) : get(f))));
    FILES.forEach((f, i) => (D[f] = res[i] || {}));
    if (!res[0]) {
      app.innerHTML = '<div class="load-err">Не вдалося завантажити вміст сайту. Оновіть сторінку трохи пізніше.</div>';
      return false;
    }
    return true;
  }

  /* ---------- меню, шапка, футер ---------- */
  const BASE_MENU = [
    ["#management", "Про лікарню"], ["#departments", "Відділення"], ["#doctors", "Лікарі"], ["#services", "Послуги"],
    ["#news", "Новини"], ["#vacancies", "Вакансії"], ["#documents", "Документи"], ["#contacts", "Контакти"],
  ];
  function chrome() {
    const S = D.settings;
    const menuPages = listOf(D.pages).filter((p) => p.in_menu && p.title);
    const items = BASE_MENU.concat(menuPages.map((p) => ["#page/" + pageSlug(p), p.title]));
    document.getElementById("menuList").innerHTML =
      items.map(([h, t]) => `<li><a href="${h}">${esc(t)}</a></li>`).join("") +
      `<li><a href="#feedback" class="menu-cta">Зв'язатися</a></li>`;
    queueFit();
    const extra = (arr((D.prices || {}).groups).length ? [["#prices", "Ціни на платні послуги"]] : [])
      .concat(listOf(D.pages).filter((p) => !p.in_menu && p.title).map((p) => ["#page/" + pageSlug(p), p.title]));
    document.getElementById("fMenu").innerHTML =
      items.concat(extra).map(([h, t]) => `<li><a href="${h}">${esc(t)}</a></li>`).join("") +
      `<li><a href="#archive">Архів новин</a></li><li><a href="#feedback">Зворотний зв'язок</a></li>`;

    const main = arr(S.phones).find((p) => !p.emergency) || {};
    document.getElementById("topItems").innerHTML =
      (main.number ? `<span>📞 ${esc(shortLabel(main.label))}: <a href="${tel(main.number)}">${esc(main.number)}</a>${main.hours ? `<span class="hide-sm"> (${esc(main.hours)})</span>` : ""}</span>` : "") +
      (S.email ? `<span class="hide-sm">✉️ <a href="mailto:${esc(S.email)}">${esc(S.email)}</a></span>` : "") +
      (S.schedule ? `<span class="hide-sm">🕑 ${esc(S.schedule)}</span>` : "");

    document.getElementById("fName").textContent = S.site_name || "";
    const fFb = document.getElementById("fFb");
    if (fFb && /^https?:\/\//.test(S.facebook_url || "")) { fFb.href = S.facebook_url; fFb.hidden = false; }
    document.getElementById("fCopy").textContent = S.site_name || "";
    document.getElementById("fAddr").innerHTML = esc(S.address) + (S.edrpou ? `<br>Код ЄДРПОУ ${esc(S.edrpou)}` : "");
    document.getElementById("year").textContent = new Date().getFullYear();
    document.querySelectorAll(".h24-link").forEach((a) => (a.href = S.health24_url || "https://health24.ua/"));
    // заголовок вкладки задає index.html (його оновлює build_pages.py для пошуку Google)
  }
  // Короткий підпис для верхнього рядка: «Приймальня генерального директора» → «Приймальня», решта як є
  const shortLabel = (l) => (/^приймальня\b/i.test(l || "") ? "Приймальня" : l || "Телефон");
  const h24 = () => esc(D.settings.health24_url || "https://health24.ua/");

  /* ---------- блоки сторінок ---------- */
  function hero() {
    const S = D.settings;
    const slides = listOf(S.hero_slides).filter((x) => x.image);
    const img = slides.length > 1 ? heroSlider(slides) : slides.length || S.hero_image
      ? (() => { const x = slides[0] || { image: S.hero_image, caption: S.hero_image_caption };
          return `<figure class="hero-photo"><img ${imgSrc(x.image, "(max-width: 700px) 66vw, (max-width: 1180px) 100vw, 640px")} alt="${esc(x.caption || "")}">
          ${x.caption ? `<figcaption>${esc(x.caption)}</figcaption>` : ""}</figure>`; })() : "";
    return `<section class="hero${img ? " hero-has-img" : ""}"><div class="wrap"><div>
      <span class="eyebrow">${esc(S.hero_eyebrow)}</span>
      <h1>${esc(S.site_name)}</h1>
      <p class="lead">${esc(S.hero_lead)}</p>
      <div class="cta">
        <a class="btn btn-accent" href="#services">Записатися на КТ</a>
        <a class="btn btn-ghost" href="${h24()}" target="_blank" rel="noopener">Записатися онлайн (Health24)</a>
      </div></div>${img}</div></section>`;
  }

  /* Слайдшоу в банері: фото змінюються самі, крапки, свайп; підпис веде на розділ сайту */
  function heroSlider(slides) {
    return `<figure class="hero-photo hero-slider" aria-roledescription="слайдшоу">
      ${slides.map((x, i) => `<div class="hs-slide${i ? "" : " on"}"${i ? ' aria-hidden="true"' : ""}>
        <img ${i > 1 ? imgSrc(x.image, "(max-width: 700px) 66vw, (max-width: 1180px) 100vw, 640px").replace(/(^|\s)(src|srcset|sizes)=/g, "$1data-$2=") : imgSrc(x.image, "(max-width: 700px) 66vw, (max-width: 1180px) 100vw, 640px")} alt="${esc(x.caption || "")}"${i ? ' loading="lazy"' : ""}>
        ${x.caption ? (x.link ? `<a class="hs-cap" href="${esc(x.link)}"${i ? ' tabindex="-1"' : ""}>${esc(x.caption)} <span aria-hidden="true">→</span></a>` : `<span class="hs-cap">${esc(x.caption)}</span>`) : ""}
      </div>`).join("")}
      <div class="hs-dots">${slides.map((_, i) => `<button type="button" class="hs-dot${i ? "" : " on"}" data-i="${i}" aria-label="Фото ${i + 1}"></button>`).join("")}<button type="button" class="hs-pause" aria-label="Зупинити показ фото"><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><rect x="2" y="1" width="3.5" height="12" rx="1" fill="#fff"/><rect x="8.5" y="1" width="3.5" height="12" rx="1" fill="#fff"/></svg></button></div>
    </figure>`;
  }
  let heroTimer = null;
  function wireHero() {
    clearInterval(heroTimer);
    const box = document.querySelector(".hero-slider");
    if (!box) return;
    const slides = box.querySelectorAll(".hs-slide"), dots = box.querySelectorAll(".hs-dot");
    let cur = 0, paused = false;
    const go = (i) => {
      const prev = cur;
      cur = (i + slides.length) % slides.length;
      // попереднє фото дозумлюється, поки згасає, — без ривка назад
      slides.forEach((s, k) => s.classList.toggle("out", k === prev && k !== cur));
      eqWake(slides[cur]); eqWake(slides[(cur + 1) % slides.length]);   // наступне фото — заздалегідь
      slides.forEach((s, k) => {
        s.classList.toggle("on", k === cur); s.setAttribute("aria-hidden", k === cur ? "false" : "true");
        const a = s.querySelector("a"); if (a) a.tabIndex = k === cur ? 0 : -1;
      });
      dots.forEach((d, k) => d.classList.toggle("on", k === cur));
    };
    dots.forEach((d) => d.addEventListener("click", () => go(+d.dataset.i)));
    box.addEventListener("mouseenter", () => (paused = true));
    box.addEventListener("mouseleave", () => (paused = false));
    box.addEventListener("focusin", () => (paused = true));
    box.addEventListener("focusout", () => (paused = false));
    let tx = null;
    box.addEventListener("touchstart", (e) => { tx = e.touches[0].clientX; paused = true; }, { passive: true });
    box.addEventListener("touchend", (e) => {
      const dx = tx === null ? 0 : e.changedTouches[0].clientX - tx; tx = null; paused = false;
      if (Math.abs(dx) > 40) go(cur + (dx < 0 ? 1 : -1));
    }, { passive: true });
    const still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    // кнопка «Пауза»: показ фото зупиняє сам відвідувач (і показ не стартує, якщо в системі вимкнено анімації)
    let stopped = still;
    const pb = box.querySelector(".hs-pause");
    const drawPause = () => {
      if (!pb) return;
      pb.setAttribute("aria-label", stopped ? "Продовжити показ фото" : "Зупинити показ фото");
      pb.innerHTML = stopped
        ? '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M3 1.5v11l9-5.5z" fill="#fff"/></svg>'
        : '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><rect x="2" y="1" width="3.5" height="12" rx="1" fill="#fff"/><rect x="8.5" y="1" width="3.5" height="12" rx="1" fill="#fff"/></svg>';
    };
    if (pb) pb.addEventListener("click", () => { stopped = !stopped; box.classList.toggle("hs-stopped", stopped); drawPause(); });
    box.classList.toggle("hs-stopped", stopped);
    drawPause();
    heroTimer = setInterval(() => { if (!stopped && !paused && !document.hidden) go(cur + 1); }, 5500);
  }

  function aboutShort() {
    const A = D.about;
    return `<section id="about"><div class="wrap about-grid">
      <div>
        <span class="eyebrow">Про лікарню</span>
        <h2>${esc(A.title)}</h2>
        <div class="prose" style="color:var(--muted)">${rich(A.text)}</div>
        <a class="btn btn-line" href="#management" style="margin-top:8px">Історія, керівництво, структура →</a>
      </div>
      <div class="hl-grid">${arr(A.highlights).map((h) =>
        `<a class="hl" href="${esc(h.link || "#")}"><b>${esc(h.title)}</b><span>${esc(h.text)}</span></a>`).join("")}
      </div></div>
      ${A.video ? `<div class="wrap"><figure class="about-video">
        <video controls preload="none" playsinline${A.video_poster ? ` poster="${esc(smallUrl(A.video_poster, 800))}"` : ""}>
          <source src="${esc(assetUrl(A.video))}" type="video/mp4">
          <a href="${esc(assetUrl(A.video))}">Завантажити відео</a></video>
        ${A.video_title ? `<figcaption>${esc(A.video_title)}</figcaption>` : ""}</figure></div>` : ""}
    </section>`;
  }

  /* Перелік усіх відділень на головній; назви беруться з розділу «Відділення» адмін-панелі */
  function deptShort() {
    const L = arr(D.departments.items);
    if (!L.length) return "";
    return `<section id="home-departments" class="alt"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Структура лікарні</span><h2>Відділення лікарні</h2></div>
        <a class="btn btn-line" href="#departments">Докладніше про відділення →</a></div>
      <ul class="hd-grid">${L.map((d, i) => d.title ? `<li><a href="#dept-${i + 1}"><span class="hd-ic" aria-hidden="true">${esc(d.icon || "🏥")}</span><b>${esc(d.title)}</b></a></li>` : "").join("")}</ul>
    </div></section>`;
  }

  function management() {
    const A = D.about;
    const H = arr(A.history).filter((h) => h.year || h.text);
    const history = H.length || A.history_text ? `<section id="history" class="alt"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Про лікарню</span><h2>Історична довідка</h2></div>
      ${A.history_intro ? `<p>${esc(A.history_intro)}</p>` : ""}</div>
      ${H.length ? `<ol class="timeline" style="--n:${Math.min(H.length, 6)}">${H.map((h) => `<li><span class="tl-year">${esc(h.year)}</span><p>${esc(h.text)}</p></li>`).join("")}</ol>` : ""}
      ${A.history_text ? `<div class="prose history-text">${rich(A.history_text)}</div>` : ""}
    </div></section>` : "";
    return history + `<section id="management"><div class="wrap about-grid">
      <div>
        <span class="eyebrow">Про лікарню</span><h2>Керівництво</h2>
        <div class="mgmt">${arr(A.leadership).map((p) => {
          const reg = regalia(p);
          return `<div class="${reg ? "mg-full" : ""}">
          ${p.photo ? `<img class="ph" ${imgSrc(p.photo, "80px")} alt="${esc(p.name)}" loading="lazy">` : `<span class="ph ph-initials" aria-hidden="true">${esc(initials(p.name))}</span>`}
          <span class="mg-txt"><b>${esc(p.name)}</b><small class="mg-pos">${esc(p.position)}</small>
          ${reg}</span></div>`;
        }).join("")}
        </div>
      </div>
      <div>
        <span class="eyebrow">Структура лікарні</span><h2>Підрозділи</h2>
        <div class="struct">${arr(A.structure).map((g, i) => `<details${i < 2 ? " open" : ""}>
          <summary>${esc(g.title)}</summary><ul>${lines(g.items).map((x) => `<li>${esc(x)}</li>`).join("")}</ul></details>`).join("")}
        </div>
      </div></div></section>`;
  }

  /* Почесне звання, кваліфікація та стаж — для керівництва й лікарів */
  function regalia(p) {
    const det = lines(p.details), yrs = careerYears(p.career_start);
    if (yrs) det.push(`Лікарський стаж — ${yrs} ${plural(yrs, "рік", "роки", "років")}`);
    return (p.honor ? `<span class="mg-honor">${esc(p.honor)}</span>` : "") +
      (det.length ? `<ul class="mg-det">${det.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "");
  }

  function doctors() {
    const P = D.doctors, L = listOf(P).filter((x) => x.name);
    return `<section id="doctors"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Наша команда</span><h2>Лікарі</h2></div>
        <p>${esc(P.intro || "")} <a href="#polyclinic-order">Як записатися на прийом →</a>
          ${arr(D.services && D.services.poly_doctors).length ? `<br><a href="#poly-doctors">Кабінети прийому в поліклініці →</a>` : ""}</p></div>
      ${L.length ? `<div class="dr-grid">${L.map((p) => `<article class="dr">
        <div class="dr-ph">${p.photo ? `<img ${imgSrc(p.photo, "(max-width: 560px) 50vw, (max-width: 1000px) 33vw, 290px")} alt="${esc(p.name)}" loading="lazy">` : `<span class="dr-ini" aria-hidden="true">${esc(initials(p.name))}</span>`}</div>
        <div class="dr-body">${p.role ? `<span class="dr-role">${esc(p.role)}</span>` : ""}<h3>${esc(p.name)}</h3>${p.position ? `<p class="dr-pos">${esc(p.position)}</p>` : ""}
          ${p.department ? `<span class="tag dr-dep">${esc(p.department)}</span>` : ""}
          ${cabinetOf(p.name) ? `<a class="dr-cab" href="#poly-doctors">🚪 Поліклініка: ${esc(cabinetOf(p.name))}</a>` : ""}${regalia(p)}</div>
      </article>`).join("")}</div>` : `<div class="empty">Інформація про лікарів незабаром з'явиться.</div>`}
    </div></section>`;
  }

  function careerYears(start) {
    const y = parseInt(start, 10);
    return y > 1900 && y <= today().getFullYear() ? today().getFullYear() - y : 0;
  }
  function plural(n, one, few, many) {
    const a = n % 10, b = n % 100;
    return a === 1 && b !== 11 ? one : a >= 2 && a <= 4 && (b < 12 || b > 14) ? few : many;
  }

  function initials(name) {
    const w = String(name || "").trim().split(/\s+/);
    return ((w[1] || "")[0] || "") + ((w[0] || "")[0] || "");
  }

  function newsCard(n) {
    const internal = String(n.body || "").trim() || n.has_body || n.source === "facebook";
    const href = internal ? "#news/" + n._slug : n.link;
    const ext = !internal && n.link;
    return `<article class="ncard cat-${CAT_CLASS[n.category] || "news"}">
      ${n.image ? `<img class="thumb" ${imgSrc(n.image, "(max-width: 700px) 66vw, 380px")} alt="" loading="lazy">` : '<div class="band"></div>'}
      <div class="body">
        <time>${fmtDate(n.date)}${n.category ? " · " + esc(n.category) : ""}</time>
        <h3>${esc(n.title)}</h3>
        <p>${esc(n.summary)}</p>
        ${href ? `<a class="more" href="${esc(href)}"${ext ? ' target="_blank" rel="noopener"' : ""}>Читати далі →</a>` : ""}
      </div></article>`;
  }
  let _sorted = null;
  /* Однакові адреси (той самий день і заголовок) отримують -2, -3… (та сама логіка в build_news.py) */
  const sortedNews = () => {
    if (_sorted) return _sorted;
    _sorted = listOf(D.news).filter((n) => n.title && !n.hidden).sort((a, b) => iso(b.date).localeCompare(iso(a.date)));
    const seen = {};
    _sorted.forEach((n) => { const b = newsSlug(n); seen[b] = (seen[b] || 0) + 1; n._slug = seen[b] === 1 ? b : `${b}-${seen[b]}`; });
    return _sorted;
  };

  function newsBlock() {
    return `<section id="news" class="alt"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Події</span><h2>Новини лікарні</h2></div>
        <div class="news-tools" role="tablist" aria-label="Фільтр новин">
          <button class="chip on" data-f="all">Усі</button><button class="chip" data-f="Новина">Новини</button>
          <button class="chip" data-f="Вакансія">Вакансії</button><button class="chip" data-f="Документ">Документи</button>
        </div></div>
      <div class="news-grid" id="newsGrid"></div>
      <div class="news-more"><button class="btn btn-line" id="moreBtn">Показати ще</button>
        <a class="btn btn-line" href="#archive">Архів новин →</a></div>
    </div></section>`;
  }
  /* «Ми у Facebook» — посилання на сторінку лікарні (без вбудованих віджетів Facebook, щоб не стежити за відвідувачами) */
  const FB_ICON = (s) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="12" fill="#1877F2"/><path d="M13.4 19.5v-6.3h2.1l.3-2.5h-2.4V9.1c0-.7.2-1.2 1.2-1.2h1.3V5.7c-.2 0-1-.1-1.9-.1-1.9 0-3.2 1.2-3.2 3.3v1.8H8.7v2.5h2.1v6.3h2.6z" fill="#fff"/></svg>`;
  function fbBlock() {
    const u = D.settings.facebook_url || "";
    if (!/^https?:\/\//.test(u)) return "";
    return `<section class="fb-sec"><div class="wrap"><div class="fb-band">
      <span class="fb-ic">${FB_ICON(64)}</span>
      <div class="fb-txt"><h2>Ми у Facebook</h2>
        <p>Новини, оголошення та фото з життя лікарні — на нашій сторінці у Facebook. Підписуйтеся, щоб нічого не пропустити.</p></div>
      <a class="btn fb-btn" href="${esc(u)}" target="_blank" rel="noopener">Перейти на сторінку →</a>
    </div></div></section>`;
  }
  /* Свіжі новини: за останні 12 місяців (але не менше 6 останніх) */
  function recentNews() {
    const all = sortedNews();
    const d = new Date(); d.setFullYear(d.getFullYear() - 1);
    const cut = d.toISOString().slice(0, 10);
    const recent = all.filter((n) => iso(n.date) >= cut);
    return recent.length >= 6 ? recent : all.slice(0, 6);
  }
  function wireNews() {
    let filter = "all", shown = 6;
    const grid = document.getElementById("newsGrid"), more = document.getElementById("moreBtn");
    if (!grid) return;
    const draw = () => {
      const list = recentNews().filter((n) => filter === "all" || n.category === filter);
      grid.innerHTML = list.length ? list.slice(0, shown).map(newsCard).join("") : '<div class="empty">Свіжих записів цього типу немає. Подивіться <a href="#archive">архів новин</a>.</div>';
      more.style.display = list.length > shown ? "" : "none";
    };
    document.querySelectorAll("#news .chip").forEach((b) => b.addEventListener("click", () => {
      document.querySelectorAll("#news .chip").forEach((x) => x.classList.remove("on"));
      b.classList.add("on"); filter = b.dataset.f; shown = 6; draw();
    }));
    more.addEventListener("click", () => { shown += 6; draw(); });
    draw();
  }

  /* ---------- професійні свята ---------- */
  const MONTH_RE = ["січн", "лют", "берез", "квіт", "травн", "черв", "лип", "серп", "верес", "жовт", "листопад", "груд"];
  const WD_RE = ["неділ", "понеділ", "вівтор", "серед", "четвер", "п.ятниц", "субот"];
  const ORD_RE = [["перш", 1], ["друг", 2], ["трет", 3], ["четверт", 4], ["п.ят", 5], ["останн", -1]];
  /* «12.05» або «перший понеділок жовтня» → Date цього року */
  function holidayDate(rule, year) {
    const s = String(rule || "").toLowerCase().replace(/[’ʼ']/g, "'").trim();
    let m = s.match(/^(\d{1,2})[./](\d{1,2})$/);
    if (m) return new Date(year, +m[2] - 1, +m[1]);
    /* «перший понеділок жовтня»: слово 1 — порядок, 2 — день тижня, 3 — місяць */
    const w = s.split(/\s+/);
    if (w.length < 3) return null;
    const o = ORD_RE.find(([x]) => new RegExp("^" + x).test(w[0]));
    const wi = WD_RE.findIndex((x) => new RegExp("^" + x).test(w[1]));
    const mi = MONTH_RE.findIndex((x) => w.slice(2).join(" ").startsWith(x));
    if (mi < 0 || wi < 0 || !o) return null;
    if (o[1] > 0) {
      const d = new Date(year, mi, 1);
      d.setDate(1 + ((wi - d.getDay() + 7) % 7) + (o[1] - 1) * 7);
      return d.getMonth() === mi ? d : null;
    }
    const d = new Date(year, mi + 1, 0);
    d.setDate(d.getDate() - ((d.getDay() - wi + 7) % 7));
    return d;
  }
  function today() {
    const q = new URLSearchParams(location.search).get("date");
    const m = q && q.match(/^(\d{4})-(\d{2})-(\d{2})$/);
    const d = m ? new Date(+m[1], +m[2] - 1, +m[3]) : new Date();
    d.setHours(0, 0, 0, 0);
    return d;
  }
  /* Усі свята, які треба показати сьогодні (спершу ті, що саме сьогодні) */
  function currentHolidays() {
    const H = D.holidays || {};
    const span = Math.max(1, parseInt(H.show_days, 10) || 2);
    const t = today(), out = [];
    for (const h of listOf(H)) {
      if (h.enabled === false || !h.title) continue;
      for (const y of [t.getFullYear(), t.getFullYear() - 1]) {
        const d = holidayDate(h.date, y);
        if (!d) continue;
        const diff = Math.round((t - d) / 864e5);
        if (diff >= 0 && diff < span) { out.push({ ...h, day: d, diff }); break; }
      }
    }
    return out.sort((a, b) => a.diff - b.diff).slice(0, 3);
  }
  function holidayClosed(title) {
    try { return JSON.parse(sessionStorage.getItem("hol-closed") || "[]").includes(title); } catch (e) { return false; }
  }
  window.__closeHoliday = (btn, title) => {
    try {
      const a = JSON.parse(sessionStorage.getItem("hol-closed") || "[]"); a.push(title);
      sessionStorage.setItem("hol-closed", JSON.stringify(a));
    } catch (e) {}
    const box = btn.closest(".hol-item"), wrap = btn.closest(".holiday");
    box.remove(); if (!wrap.querySelector(".hol-item")) wrap.remove();
  };
  function holidayBanner() {
    const list = currentHolidays().filter((h) => !holidayClosed(h.title));
    if (!list.length) return "";
    return `<section class="holiday" id="holiday">${list.map((h) => {
      const when = h.diff === 0 ? "Сьогодні" : `${h.day.getDate()} ${MONTHS[h.day.getMonth()]}`;
      return `<div class="hol-item"><div class="wrap">
        <div class="hol-ic" aria-hidden="true">${esc(h.icon || "🎉")}</div>
        <div class="hol-body"><span class="hol-when">${esc(when)} — ${esc(h.title)}</span>
          ${h.text ? `<p>${esc(h.text)}</p>` : ""}<span class="hol-sign">Адміністрація КНП «Бобровицька опорна лікарня»</span></div>
        <button class="hol-close" aria-label="Закрити привітання" onclick="__closeHoliday(this, ${esc(JSON.stringify(h.title))})">×</button>
      </div></div>`;
    }).join("")}</section>`;
  }

  /* ---------- архів новин ---------- */
  function archive() {
    const years = [...new Set(sortedNews().map((n) => iso(n.date).slice(0, 4)).filter((y) => /^\d{4}$/.test(y)))];
    return `<section id="archive"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Події</span><h2>Архів новин</h2></div>
        <p>Усі записи лікарні з ${years[years.length - 1] || ""} року. Оберіть рік або знайдіть запис за словом.</p></div>
      <div class="arch-tools">
        <div class="news-tools" id="archYears"><button class="chip on" data-y="">Усі роки</button>${years.map((y) => `<button class="chip" data-y="${y}">${y}</button>`).join("")}</div>
        <input type="search" id="archSearch" class="arch-search" placeholder="Пошук у новинах…" aria-label="Пошук у новинах">
      </div>
      <div id="archList"></div>
    </div></section>`;
  }
  function wireArchive() {
    const box = document.getElementById("archList");
    if (!box) return;
    const input = document.getElementById("archSearch");
    let year = "";
    const norm = (s) => String(s || "").toLowerCase().replace(/[’'ʼ]/g, "");
    const draw = () => {
      const q = norm(input.value.trim());
      const list = sortedNews().filter((n) => (!year || iso(n.date).startsWith(year)) &&
        (!q || norm(n.title + " " + n.summary).includes(q)));
      if (!list.length) { box.innerHTML = '<div class="empty">Нічого не знайдено.</div>'; return; }
      const groups = {};
      list.forEach((n) => { const y = iso(n.date).slice(0, 4) || "Інше"; (groups[y] = groups[y] || []).push(n); });
      box.innerHTML = Object.keys(groups).sort().reverse().map((y) => `
        <h3 class="arch-year">${esc(y)} <span>${groups[y].length}</span></h3>
        <ul class="arch-list">${groups[y].map((n) => {
          const internal = String(n.body || "").trim() || n.has_body || n.source === "facebook";
          const href = internal ? "#news/" + n._slug : (n.link || "#archive");
          return `<li><a href="${esc(href)}"${!internal && n.link ? ' target="_blank" rel="noopener"' : ""}>
            <time>${fmtDate(n.date)}</time><span class="t">${esc(n.title)}</span>
            ${n.category && n.category !== "Новина" ? `<span class="tag">${esc(n.category)}</span>` : ""}</a></li>`;
        }).join("")}</ul>`).join("");
    };
    document.querySelectorAll("#archYears .chip").forEach((b) => b.addEventListener("click", () => {
      document.querySelectorAll("#archYears .chip").forEach((x) => x.classList.remove("on"));
      b.classList.add("on"); year = b.dataset.y; draw();
    }));
    let t; input.addEventListener("input", () => { clearTimeout(t); t = setTimeout(draw, 150); });
    draw();
  }

  function contactTiles() {
    const S = D.settings;
    return `<div class="qc-grid">${arr(S.phones).map((p) => `
      <a class="qc${p.emergency ? " qc-red" : ""}" href="${tel(p.number)}"><span class="ic">${p.emergency ? "🚑" : "📞"}</span>
      <span><small>${esc(p.label)}${p.hours ? " · " + esc(p.hours) : ""}</small><b>${esc(p.number)}</b></span></a>`).join("")}
      ${S.email ? `<a class="qc qc-wide" href="mailto:${esc(S.email)}"><span class="ic">✉️</span><span><small>Електронна пошта</small><b>${esc(S.email)}</b></span></a>` : ""}
    </div>`;
  }

  function feedback() {
    return `<section id="feedback"><div class="wrap fb-grid">
      <div>
        <span class="eyebrow">Зв'язок із лікарнею</span>
        <h2>Зателефонуйте або напишіть нам</h2>
        <p class="fb-lead">Поставте запитання, залиште подяку, пропозицію чи скаргу. Адміністрація лікарні розгляне кожне звернення.</p>
        ${contactTiles()}
        <div class="notice">⚠️ У невідкладних випадках не пишіть — телефонуйте <a href="tel:103"><b>103</b></a>.</div>
      </div>
      <form class="fb-form" id="fbForm" novalidate>
        <div class="fb-row">
          <label>Ваше ім'я*<input name="name" required autocomplete="name"></label>
          <label>Телефон або e-mail*<input name="contact" required autocomplete="tel"></label>
        </div>
        <label>Тема звернення<select name="topic"><option>Запитання</option><option>Подяка</option><option>Пропозиція</option><option>Скарга</option><option>Інше</option></select></label>
        <label>Повідомлення*<textarea name="msg" rows="6" required></textarea></label>
        <label class="fb-check"><input type="checkbox" name="agree" required> Погоджуюся на обробку персональних даних для розгляду звернення</label>
        <button class="btn btn-accent" type="submit">Надіслати звернення</button>
        <p class="fb-status" id="fbStatus" role="status"></p>
      </form></div></section>`;
  }
  function wireForm() {
    const f = document.getElementById("fbForm");
    if (!f) return;
    f.addEventListener("submit", (e) => {
      e.preventDefault();
      const st = document.getElementById("fbStatus");
      let ok = true;
      ["name", "contact", "msg"].forEach((n) => { const bad = !f[n].value.trim(); f[n].classList.toggle("bad", bad); if (bad) ok = false; });
      if (!f.agree.checked) ok = false;
      if (!ok) { st.style.color = "var(--accent)"; st.textContent = "Заповніть поля, позначені *, і погодьтеся на обробку даних."; return; }
      const subj = `Звернення з сайту: ${f.topic.value}`;
      const body = `Ім'я: ${f.name.value}\nКонтакт: ${f.contact.value}\nТема: ${f.topic.value}\n\n${f.msg.value}`;
      location.href = `mailto:${D.settings.email || ""}?subject=${encodeURIComponent(subj)}&body=${encodeURIComponent(body)}`;
      st.style.color = "var(--brand)"; st.textContent = "Відкриваємо вашу поштову програму з готовим листом. Дякуємо за звернення!";
    });
  }

  function departments() {
    const P = D.departments;
    return `<section id="departments" class="alt"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Стаціонар</span><h2>Відділення лікарні</h2></div><p>${esc(P.intro)}</p></div>
      <div class="dept-grid">${arr(P.items).map((d, i) => `
        <div id="dept-${i + 1}" class="dept"${d.badge ? ' style="border-color:var(--accent);border-width:2px"' : ""}>
          <span class="ic"${d.badge ? ' style="background:#fdece9"' : ""}>${esc(d.icon || "🏥")}</span>
          ${d.badge ? `<span class="tag" style="align-self:flex-start;background:var(--accent);color:#fff">${esc(d.badge)}</span>` : ""}
          <h3>${esc(d.title)}</h3><p>${esc(d.text)}</p>
          ${arr(d.tags).length ? `<div class="tags">${arr(d.tags).map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>` : ""}
        </div>`).join("")}
      </div>
      ${rehab(P)}
      ${arr(P.diagnostics).length ? `<h3 class="sub-h">Діагностика</h3>
      <div class="diag-grid">${arr(P.diagnostics).map((x) => `<div class="diag">${esc(x)}</div>`).join("")}</div>` : ""}
      ${equipment(P.equipment)}
    </div></section>`;
  }

  /* Галерея обладнання: однакові квадратні картки; фото показується повністю,
     порожнє місце заповнює розмитий фон із того ж фото. Майже квадратні фото
     заповнюють картку цілком (клас fill ставиться після завантаження — див. ui()) */
  function equipment(list) {
    const L = arr(list).filter((x) => x.photo || x.title);
    if (!L.length) return "";
    const n = L.length;
    // скільки карток у ряду: без «самотньої» картки в останньому ряду, де це можливо
    const cd = n <= 4 ? n : n % 4 === 0 || n % 4 === 3 ? 4 : n % 3 !== 1 ? 3 : 4, ct = n <= 2 ? n : n % 2 === 0 ? 2 : 3;
    return `<h3 class="sub-h" id="equipment">Діагностичне обладнання</h3>
      <div class="eq-gallery" style="--cd:${cd};--ct:${ct}">${L.map((x) => {
        const ph = carousel([x.photo].concat(arr(x.photos)), x.title);
        return `<figure class="eq">${ph}
        <figcaption>${x.title ? `<b>${esc(x.title)}</b>` : ""}${x.text ? `<span>${esc(x.text)}</span>` : ""}</figcaption>
      </figure>`;
      }).join("")}</div>`;
  }

  /* Фото з гортанням (стрілки, крапки, свайп). cls — додатковий клас рамки, напр. "wide" */
  function carousel(list, title, cls) {
    const pics = arr(list).filter(Boolean), alt = esc(title || "");
    if (!pics.length) return "";
    /* завантажуємо лише перше фото; наступні — коли до них гортають (eqWake) */
    const later = (a) => a.replace(/(^|\s)(src|srcset|sizes)=/g, "$1data-$2=");
    return `<div class="eq-ph${cls ? " " + cls : ""}">${pics.map((src, i) => `<div class="eq-slide${i ? "" : " on"}">
        <div class="eq-bg" ${i ? `data-bg="${esc(smallUrl(src, 480))}"` : `style="background-image:url('${esc(smallUrl(src, 480))}')"`}></div>
        <img ${i ? later(imgSrc(src, "(max-width: 700px) 66vw, 400px")) : imgSrc(src, "(max-width: 700px) 66vw, 400px")} alt="${alt}${pics.length > 1 ? ` — фото ${i + 1}` : ""}" loading="lazy"></div>`).join("")}
      ${pics.length > 1 ? `<button type="button" class="eq-nav prev" aria-label="Попереднє фото">‹</button>
      <button type="button" class="eq-nav next" aria-label="Наступне фото">›</button>
      <div class="eq-dots">${pics.map((_, i) => `<button type="button" class="eq-dot${i ? "" : " on"}" data-i="${i}" aria-label="Фото ${i + 1}"></button>`).join("")}</div>` : ""}
    </div>`;
  }

  function rehab(P) {
    if (!P.rehab_title && !arr(P.rehab_photos).length) return "";
    const pts = arr(P.rehab_points).filter(Boolean);
    return `<div id="rehab" class="rehab">
      <div class="rehab-txt"><span class="eyebrow">Поліклініка</span><h3>${esc(P.rehab_title || "Реабілітація")}</h3>
        ${P.rehab_text ? `<p>${esc(P.rehab_text)}</p>` : ""}
        ${pts.length ? `<ul class="rehab-list">${pts.map((x) => {
          const i = x.indexOf(": "); // «Заголовок пункту: текст» — заголовок жирним
          return `<li>${i > 0 && i < 45 ? `<b>${esc(x.slice(0, i))}:</b> ${esc(x.slice(i + 2))}` : esc(x)}</li>`;
        }).join("")}</ul>` : ""}</div>
      ${carousel(P.rehab_photos, P.rehab_title, "wide")}
    </div>`;
  }

  /* Прийом лікарів у поліклініці: лікар — спеціальність — кабінет */
  function polyDoctors(V) {
    const L = arr(V.poly_doctors).filter((x) => x.name);
    if (!L.length) return "";
    const ph = arr(D.settings.phones).find((p) => /поліклінік/i.test(p.label || ""));
    const rows = arr(V.poly_rows), hours = rows.find((r) => /прийом/i.test(r.label || ""));
    return `<div class="panel pd-panel" id="poly-doctors">
      <span class="eyebrow">Поліклінічне відділення</span>
      <h3>${esc(V.poly_doctors_title || "Прийом лікарів-спеціалістів")}</h3>
      <p class="pd-note">${hours ? `Прийом: ${esc(hours.value)}. ` : ""}${ph ? `Попередній запис за телефоном <a href="${tel(ph.number)}">${esc(ph.number)}</a> або онлайн через Health24.` : ""}</p>
      <div class="pd-list">${L.map((x) => `<div class="pd-row"><b>${esc(x.name)}</b><span class="pd-spec">${esc(x.specialty || "")}</span><span class="pd-cab">${esc(x.cabinet || "—")}</span></div>`).join("")}</div>
    </div>`;
  }
  function cabinetOf(name) {
    const r = arr(D.services && D.services.poly_doctors).find((x) => x.name && x.name.trim() === String(name || "").trim());
    return r && r.cabinet ? r.cabinet : "";
  }

  function eqGo(ph, to) {
    const slides = ph.querySelectorAll(".eq-slide"), dots = ph.querySelectorAll(".eq-dot");
    const cur = [].findIndex.call(slides, (s) => s.classList.contains("on"));
    const i = typeof to === "number" ? to : (cur + (to === "next" ? 1 : -1) + slides.length) % slides.length;
    [i, (i + 1) % slides.length, (i - 1 + slides.length) % slides.length].forEach((k) => eqWake(slides[k]));
    slides.forEach((s, k) => s.classList.toggle("on", k === i));
    dots.forEach((d, k) => d.classList.toggle("on", k === i));
  }
  function eqWake(s) {
    if (!s) return;
    s.querySelectorAll("[data-bg]").forEach((b) => { b.style.backgroundImage = `url('${b.dataset.bg}')`; b.removeAttribute("data-bg"); });
    s.querySelectorAll("img[data-src]").forEach((im) => {
      ["sizes", "srcset", "src"].forEach((a) => { if (im.dataset[a]) { im.setAttribute(a, im.dataset[a]); im.removeAttribute("data-" + a); } });
    });
  }

  /* Документи, позначені для показу в певному блоці («polyclinic», «ct») */
  function docLinks(where) {
    const list = listOf(D.documents).filter((d) => d.title && arr(d.show_in).includes(where));
    if (!list.length) return "";
    return `<ul class="doc-mini">${list.map((d) => {
      const href = d.file ? assetUrl(d.file) : d.url;
      return `<li><a href="${esc(href || "#")}" target="_blank" rel="noopener"><span class="pdf">PDF</span><span>${esc(d.title)}<small>${esc(d.subtitle)}</small></span></a></li>`;
    }).join("")}</ul>`;
  }

  function services() {
    const V = D.services;
    return `<section id="services"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Пацієнтам</span><h2>Послуги та запис</h2></div></div>
      ${patientLinks()}
      ${V.poly_details ? `<div class="panel poly-order" id="polyclinic-order">
        <span class="eyebrow">Поліклінічне відділення</span>
        <h3>Порядок надання амбулаторної спеціалізованої медичної допомоги</h3>
        <div class="po-grid">${splitSections(rich(V.poly_details))}</div></div>` : ""}
      <div class="svc-grid">
        <div class="panel feature" id="ct">
          ${V.ct_image ? `<img class="ct-photo" ${imgSrc(V.ct_image, "(max-width: 700px) 66vw, 600px")} alt="Комп'ютерний томограф" loading="lazy">` : ""}
          <h3>${esc(V.ct_title)}</h3>
          <div class="prose" style="font-size:1rem">${rich(V.ct_text)}</div>
          ${arr(V.ct_steps).length ? `<div class="steps">${arr(V.ct_steps).map((s, i) => `<div class="step"><b>${i + 1}</b>${esc(s)}</div>`).join("")}</div>` : ""}
          ${V.ct_phone ? `<span class="hours">Плановий запис:</span><a class="phone-big" href="${tel(V.ct_phone)}">${esc(V.ct_phone)}</a>` : ""}
          <span class="hours">${esc(V.ct_hours)}</span>
          ${V.ct_note ? `<p style="margin-top:16px;font-size:.92rem">${esc(V.ct_note)}</p>` : ""}
          ${arr((D.prices || {}).groups).some((g) => /КТ/.test(g.title)) ? `<a class="ct-prices" href="#prices" data-jump-to="КТ">Ціни на КТ <span aria-hidden="true">→</span></a>` : ""}
          ${docLinks("ct") ? `<div class="ct-docs">${docLinks("ct")}</div>` : ""}
        </div>
        <div class="panel" id="polyclinic">
          <h3>Поліклінічне відділення</h3>
          ${arr(V.poly_rows).map((r) => `<div class="info-row"><span>${esc(r.label)}</span><b>${
            /^[+(\d][\d\s()+-]{6,}$/.test(r.value || "") ? `<a href="${tel(r.value)}">${esc(r.value)}</a>` : esc(r.value)}</b></div>`).join("")}
          ${V.poly_note ? `<div class="notice">ℹ️ ${rich(V.poly_note).replace(/^<p>|<\/p>$/g, "")}</div>` : ""}
          <a class="btn btn-accent" href="${h24()}" target="_blank" rel="noopener" style="margin-top:16px">Записатися онлайн через Health24</a>
          <p style="color:var(--muted);font-size:.85rem;margin-top:8px">Також через застосунок «Health24 для пацієнтів» (App Store, Google Play).</p>
          ${V.poly_details ? `<a class="btn btn-line" href="#polyclinic-order" style="margin-top:6px">Порядок прийому ↑</a>` : ""}
          <h3 id="paid" style="font-size:1.2rem;margin:26px 0 8px">Платні послуги</h3>
          <p style="color:var(--muted);font-size:.93rem;margin-bottom:12px">${esc(V.paid_text)}</p>
          ${arr((D.prices || {}).groups).length ? `<a class="btn btn-line" href="#prices" style="margin-bottom:14px">Ціни на платні послуги →</a>` : ""}
          ${docLinks("polyclinic")}
          <a href="#documents/polyclinic" style="font-weight:700;font-size:.9rem">Усі документи поліклініки →</a>
        </div>
      </div>
      ${polyDoctors(V)}
      </div></section>`;
  }

  /* Швидкі посилання для пацієнтів: ціни, підготовка до обстежень, часті запитання */
  function patientLinks() {
    const pg = (slug) => listOf(D.pages).find((p) => p.title && pageSlug(p) === slug);
    const links = [
      arr((D.prices || {}).groups).length ? ["#prices", "💳", "Ціни на платні послуги"] : null,
      pg("pidhotovka") ? ["#page/pidhotovka", "📋", pg("pidhotovka").title] : null,
      pg("pytannia") ? ["#page/pytannia", "❓", pg("pytannia").title] : null,
      pg("dostupnist") ? ["#page/dostupnist", "♿", "Доступність для людей з інвалідністю"] : null,
    ].filter(Boolean);
    return links.length ? `<nav class="pt-links" aria-label="Пацієнтам">${links.map(([h, ic, t]) =>
      `<a class="pt-link" href="${h}"><span class="ic" aria-hidden="true">${ic}</span><b>${esc(t)}</b><span aria-hidden="true">→</span></a>`).join("")}</nav>` : "";
  }

  /* ---------- ціни на платні послуги ---------- */
  const priceFmt = (v) => String(v || "").replace(/\B(?=(\d{3})+(?!\d))/g, "\u00a0");
  const qNorm = (s) => String(s || "").toLowerCase().replace(/[’'ʼ`]/g, "").replace(/ё/g, "е").replace(/\s+/g, " ");
  function prices() {
    const P = D.prices || {};
    const groups = arr(P.groups).filter((g) => g.title && arr(g.items).length);
    const ph = arr(D.settings.phones).find((p) => /поліклінік/i.test(p.label || ""));
    return `<section id="prices"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Пацієнтам</span><h2>${esc(P.title || "Ціни на платні послуги")}</h2></div>
      ${P.intro ? `<p>${esc(P.intro)}</p>` : ""}</div>
      ${P.notice ? `<div class="notice">ℹ️ ${esc(P.notice)}</div>` : ""}
      <div class="pr-tools">
        <input id="priceSearch" class="arch-search" type="search" placeholder="Пошук: напр. «УЗД нирок», «рентген»" aria-label="Пошук послуги">
        ${ph ? `<span class="pr-phone">Реєстратура поліклініки: <a href="${tel(ph.number)}">${esc(ph.number)}</a></span>` : ""}
      </div>
      <div class="news-tools pr-chips">${groups.map((g, i) => `<button type="button" class="chip" data-jump="pr-${i}">${esc(g.title)}</button>`).join("")}</div>
      ${groups.map((g, i) => `<div class="pr-group" id="pr-${i}">
        <h3>${esc(g.title)}</h3>
        <div class="pr-box"><table class="pr-table"><tbody>
          ${arr(g.items).filter((x) => x.name).map((x) => `<tr data-q="${esc(qNorm(g.title + " " + x.name + " " + (x.note || "")))}">
            <td>${esc(x.name)}${x.note ? `<small>${esc(x.note)}</small>` : ""}</td>
            <td class="pr-price">${x.price ? `<b>${priceFmt(x.price)}&nbsp;грн</b>` : ""}${x.price2 ? `<small>${esc(x.price2_label || "")}: ${priceFmt(x.price2)}&nbsp;грн</small>` : ""}</td>
          </tr>`).join("")}
        </tbody></table></div>
        ${g.note ? `<p class="pr-note">${esc(g.note)}</p>` : ""}
        ${g.source ? `<p class="pr-src">Джерело: ${g.file ? `<a href="${esc(assetUrl(g.file))}" target="_blank" rel="noopener">${esc(g.source)}</a>` : esc(g.source)}</p>` : ""}
      </div>`).join("")}
      <div class="empty" id="priceEmpty" hidden>Нічого не знайдено. Спробуйте інше слово або зателефонуйте в реєстратуру.</div>
    </div></section>`;
  }
  function wirePrices() {
    const input = document.getElementById("priceSearch");
    if (!input) return;
    const draw = () => {
      const words = qNorm(input.value.trim()).split(" ").filter(Boolean);
      let any = false;
      document.querySelectorAll(".pr-group").forEach((g) => {
        let vis = 0;
        g.querySelectorAll("tr[data-q]").forEach((tr) => {
          const ok = words.every((w) => tr.dataset.q.includes(w));
          tr.hidden = !ok; if (ok) vis++;
        });
        g.hidden = !vis; if (vis) any = true;
      });
      document.querySelector(".pr-chips").hidden = words.length > 0;
      document.getElementById("priceEmpty").hidden = any;
    };
    let t; input.addEventListener("input", () => { clearTimeout(t); t = setTimeout(draw, 120); });
    document.querySelectorAll(".pr-chips [data-jump]").forEach((b) => b.addEventListener("click", () => {
      const el = document.getElementById(b.dataset.jump);
      if (el) el.scrollIntoView({ behavior: "smooth" });
    }));
    const want = sessionStorage.getItem("prJump");
    if (want) {
      try { sessionStorage.removeItem("prJump"); } catch (e) {}
      const b = [...document.querySelectorAll(".pr-chips [data-jump]")].find((x) => x.textContent.includes(want));
      if (b) setTimeout(() => b.click(), 60);
    }
  }

  /* Розбиває текст на картки за заголовками (h2/h3) */
  function splitSections(html) {
    const parts = String(html).split(/(?=<h[23][\s>])/i).map((x) => x.trim()).filter(Boolean);
    return parts.map((x) => `<div class="po-sec prose">${x}</div>`).join("");
  }

  function vacancies() {
    const V = D.vacancies || {};
    const list = listOf(V).filter((v) => v.title);
    /* широка картка (з описом) займає 2 колонки; якщо через це в останньому ряду лишається
       одна картка — показуємо всі однакової ширини */
    const units = list.reduce((s, v) => s + (v.text ? 2 : 1), 0);
    const allNarrow = units % 3 === 1;
    const card = (v) => `<div class="vac${v.text && !allNarrow ? " vac-wide" : ""}"><h3>${esc(v.title)}</h3>
      ${v.count ? `<span class="tag">${esc(v.count)}</span>` : ""}${v.text ? `<p>${esc(v.text)}</p>` : ""}</div>`;
    return `<section id="vacancies"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Кар'єра</span><h2>Вакансії</h2></div>
      ${V.intro ? `<p>${esc(V.intro)}</p>` : ""}</div>
      ${list.length ? `<div class="vac-grid">${list.map(card).join("")}</div>` : '<div class="empty">Зараз відкритих вакансій немає.</div>'}
      ${list.length ? `<div class="vac-info">
        ${V.requirements ? `<div class="panel"><h3>Вимоги</h3><div class="prose">${rich(V.requirements)}</div></div>` : ""}
        ${V.offer ? `<div class="panel"><h3>Ми пропонуємо</h3><div class="prose">${rich(V.offer)}</div></div>` : ""}
        <div class="panel vac-contact"><h3>Як подати заявку</h3>
          ${V.outro ? `<p>${esc(V.outro)}</p>` : ""}
          ${V.phone ? `<a class="btn btn-accent" href="${tel(V.phone)}">📞 ${esc(V.phone)}</a>` : ""}
          ${V.email ? `<a class="btn btn-line" href="mailto:${esc(V.email)}?subject=${encodeURIComponent("Резюме на вакансію")}">✉️ ${esc(V.email)}</a>` : ""}
        </div></div>` : ""}
    </div></section>`;
  }


  const DOC_GROUPS = { polyclinic: "Поліклініка", ct: "Комп'ютерна томографія" };
  function documents(group) {
    const all = listOf(D.documents).filter((d) => d.title);
    const list = group ? all.filter((d) => arr(d.show_in).includes(group)) : all;
    const title = group ? `Документи: ${DOC_GROUPS[group] || ""}` : "Документи та звітність";
    const chips = `<div class="news-tools">${[["", "Усі"], ...Object.entries(DOC_GROUPS)].map(([k, t]) =>
      `<a class="chip${(group || "") === k ? " on" : ""}" href="#documents${k ? "/" + k : ""}">${esc(t)}</a>`).join("")}</div>`;
    return `<section id="documents" class="alt"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Прозорість</span><h2>${esc(title)}</h2></div>${chips}</div>
      ${list.length ? `<div class="docs">${list.map((d) => {
        const href = d.file ? assetUrl(d.file) : d.url;
        const ext = (String(href || "").split(".").pop() || "").slice(0, 4).toUpperCase();
        return `<a class="doc" href="${esc(href || "#")}" target="_blank" rel="noopener"><span class="ic">${esc(/^(PDF|DOC|DOCX|XLS|XLSX|JPG|PNG)$/.test(ext) ? ext : "ФАЙЛ")}</span>
          <span><b>${esc(d.title)}</b><small>${esc(d.subtitle)}</small></span></a>`;
      }).join("")}</div>` : '<div class="empty">Документів поки немає.</div>'}
    </div></section>`;
  }


  function contacts() {
    const S = D.settings;
    return `<section id="contacts"><div class="wrap">
      <div class="sec-head"><div><span class="eyebrow">Як нас знайти</span><h2>Контакти</h2></div></div>
      <div class="contact-grid">
        <div class="cbox"><h3>${esc(S.site_name)}</h3>
          <div class="cline"><span class="ic">📍</span><div><small>Адреса</small><b>${esc(S.address)}</b></div></div>
          ${arr(S.phones).filter((p) => !p.emergency).map((p) => `<div class="cline"><span class="ic">📞</span><div>
            <small>${esc(p.label)}${p.hours ? " (" + esc(p.hours) + ")" : ""}</small><a href="${tel(p.number)}">${esc(p.number)}</a></div></div>`).join("")}
          ${S.email ? `<div class="cline"><span class="ic">✉️</span><div><small>Електронна пошта</small><a href="mailto:${esc(S.email)}">${esc(S.email)}</a></div></div>` : ""}
          ${/^https?:\/\//.test(S.facebook_url || "") ? `<div class="cline"><span class="ic">${FB_ICON(22)}</span><div><small>Ми у Facebook</small><a href="${esc(S.facebook_url)}" target="_blank" rel="noopener">Сторінка лікарні у Facebook</a></div></div>` : ""}
          ${S.schedule ? `<div class="cline"><span class="ic">🕑</span><div><small>Графік</small><b>${esc(S.schedule)}</b></div></div>` : ""}
        </div>
        <div class="map"><iframe title="Карта" loading="lazy" referrerpolicy="no-referrer-when-downgrade"
          src="https://maps.google.com/maps?q=${encodeURIComponent("Бобровицька опорна лікарня")}&z=15&output=embed"></iframe></div>
      </div></div></section>`;
  }

  function article(n) {
    return `<section><div class="wrap"><div class="article">
      <a class="back" href="#news">← Свіжі новини</a> <a class="back" href="#archive" style="margin-left:14px">Архів новин</a>
      <div class="meta">${fmtDate(n.date)}${n.category ? " · " + esc(n.category) : ""}</div>
      <h1>${esc(n.title)}</h1>
      ${n.image ? `<img class="cover" ${imgSrc(n.image, "(max-width: 800px) 66vw, 780px")} alt="">` : ""}
      <div class="prose">${rich(n.body) || `<p>${esc(n.summary)}</p>`}</div>
      ${n.source === "facebook" && n.link ? `<p style="margin-top:20px"><a class="btn btn-line" href="${esc(n.link)}" target="_blank" rel="noopener">${fbLabel(n)} →</a></p>`
        : n.link ? `<p style="margin-top:20px"><a href="${esc(n.link)}" target="_blank" rel="noopener">Джерело / детальніше →</a></p>` : ""}
      ${shareLinks(n)}
    </div></div></section>`;
  }

  /* Новина, імпортована з Facebook: кнопка на допис (галереї й відео лишаються там) */
  function fbLabel(n) {
    const m = parseInt(n.media, 10) || 0;
    return n.video ? "Дивитися відео у Facebook" : m > 1 ? `Усі фото (${m}) у Facebook` : "Допис у Facebook";
  }

  function shareLinks(n) {
    const base = String(D.settings.site_url || "").replace(/\/?$/, "/");
    if (!/^https?:/.test(base)) return "";
    const u = encodeURIComponent(base + "n/" + n._slug + ".html");
    return `<div class="share"><span>Поділитися:</span>
      <a href="https://www.facebook.com/sharer/sharer.php?u=${u}" target="_blank" rel="noopener">Facebook</a>
      <a href="https://t.me/share/url?url=${u}&text=${encodeURIComponent(n.title || "")}" target="_blank" rel="noopener">Telegram</a>
      <a href="viber://forward?text=${encodeURIComponent((n.title || "") + " ")}${u}">Viber</a></div>`;
  }

  function customPage(p) {
    return `<section><div class="wrap"><div class="article">
      <h1>${esc(p.title)}</h1>
      ${p.image ? `<img class="cover" ${imgSrc(p.image, "(max-width: 800px) 66vw, 780px")} alt="">` : ""}
      <div class="prose">${rich(p.body)}</div>
    </div></div></section>`;
  }

  const crumbs = (title) => `<div class="crumbs"><div class="wrap"><a href="#">Головна</a> <span>/</span> <b>${esc(title)}</b></div></div>`;
  const notFound = () => crumbs("Сторінку не знайдено") +
    `<section><div class="wrap"><div class="empty">Такої сторінки немає. <a href="#">Повернутися на головну</a></div></div></section>`;

  /* Повні тексти новин (news.json) — лише коли відкривають новину */
  let fullNewsLoading = false;
  function loadFullNews() {
    if (fullNewsLoading) return;
    fullNewsLoading = true;
    fetch("content/news.json", { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((x) => {
      if (x) { D.news = x; _sorted = null; }
      else D.news.index = false;            // не вдалося — показуємо те, що є
      currentKey = null; route();
    });
  }

  /* Фото: браузер сам бере найменшу копію, якої досить для екрана (копії й розміри — у content/media.json) */
  function imgSrc(p, sizes) {
    const path = assetUrl(p), u = esc(path), m = (D.media || {})[path];
    if (!m || !arr(m[3]).length) return `src="${u}"`;
    const stem = u.replace(/\.(jpe?g|png|webp)$/i, "");
    const set = m[3].map((w) => `${stem}.w${w}.jpg ${w}w`).concat(`${u} ${m[0]}w`).join(", ");
    return `src="${u}" srcset="${set}" sizes="${sizes || "(max-width: 700px) 66vw, 50vw"}"`;
  }

  /* Найменша копія фото, не вужча за w (для розмитого фону, обкладинки відео) */
  function smallUrl(p, w) {
    const path = assetUrl(p), m = (D.media || {})[path];
    const v = m && arr(m[3]).find((x) => x >= w);
    return v ? path.replace(/\.(jpe?g|png|webp)$/i, "") + `.w${v}.jpg` : path;
  }

  /* ---------- маршрутизація ---------- */
  const PAGES = {
    management: ["Про лікарню", management],
    departments: ["Відділення", departments],
    doctors: ["Лікарі", doctors],
    services: ["Послуги та запис", services],
    vacancies: ["Вакансії", vacancies],
    documents: ["Документи та звітність", documents],
    archive: ["Архів новин", archive],
    prices: ["Ціни на платні послуги", prices],
    contacts: ["Контакти", contacts],
  };
  const SUB_ANCHORS = { "poly-doctors": "services", rehab: "departments", equipment: "departments", ct: "services", paid: "services", polyclinic: "services", "polyclinic-order": "services", history: "management" };
  const HOME_ANCHORS = ["about", "news", "feedback"];
  let currentKey = null;

  function route() {
    const h = decodeURIComponent(location.hash.replace(/^#\/?/, ""));
    let key, html, scrollTo = null;

    if (h.startsWith("news/") && D.news && D.news.index) {
      loadFullNews();
      key = "loading"; html = crumbs("Новини") + '<section><div class="wrap"><div class="empty">Завантаження…</div></div></section>';
    } else if (h.startsWith("news/")) {
      const n = sortedNews().find((x) => x._slug === h.slice(5));
      key = h; html = n ? crumbs("Новини") + article(n) : notFound();
    } else if (h.startsWith("documents/")) {
      const g = h.slice(10);
      key = h; html = crumbs("Документи") + documents(DOC_GROUPS[g] ? g : "");
    } else if (h.startsWith("page/")) {
      const p = listOf(D.pages).find((x) => pageSlug(x) === h.slice(5));
      key = h; html = p ? crumbs(p.title) + customPage(p) : notFound();
    } else if (/^dept-\d+$/.test(h)) {
      key = "departments"; html = crumbs(PAGES.departments[0]) + departments(); scrollTo = h;
    } else if (PAGES[h] || SUB_ANCHORS[h]) {
      const pk = PAGES[h] ? h : SUB_ANCHORS[h];
      key = pk; html = crumbs(PAGES[pk][0]) + PAGES[pk][1]();
      if (SUB_ANCHORS[h]) scrollTo = h;
    } else {
      key = "home"; html = holidayBanner() + hero() + aboutShort() + deptShort() + newsBlock() + fbBlock() + feedback();
      if (HOME_ANCHORS.includes(h)) scrollTo = h;
    }

    if (key !== currentKey) {
      app.innerHTML = html;
      currentKey = key;
      // кожна сторінка має головний заголовок h1 (для програм читання з екрана)
      if (!app.querySelector("h1")) {
        const h2 = app.querySelector(".sec-head h2") || app.querySelector("h2");
        if (h2) {
          const h1 = document.createElement("h1");
          [...h2.attributes].forEach((a) => h1.setAttribute(a.name, a.value));
          h1.classList.add("as-h2"); h1.innerHTML = h2.innerHTML; h2.replaceWith(h1);
        }
      }
      wireNews(); wireForm(); wireArchive(); wireHero(); wirePrices();
    }
    document.querySelectorAll("#menuList a").forEach((a) => {
      const t = a.getAttribute("href").slice(1);
      a.classList.toggle("active", !!(t === key || (SUB_ANCHORS[t] && SUB_ANCHORS[t] === key) || (t === "documents" && key.startsWith("documents/")) || (t === "news" && key === "archive")));
    });
    if (scrollTo) {
      const el = document.getElementById(scrollTo);
      if (el) setTimeout(() => el.scrollIntoView({ behavior: "smooth" }), 30);
    } else window.scrollTo({ top: 0 });
    track();
  }

  /* Лічильник відвідувань GoatCounter (без cookie, без персональних даних).
     Працює, лише якщо в налаштуваннях вказано код (поле goatcounter). */
  let gcPending = null;
  function track() {
    const code = String((D.settings && D.settings.goatcounter) || "").trim().toLowerCase().replace(/[^a-z0-9-]/g, "");
    if (!code || /localhost|127\.0\.0\.1/.test(location.hostname)) return;
    const path = "/" + location.hash.replace(/^#\/?/, "");
    if (window.goatcounter && window.goatcounter.count) { window.goatcounter.count({ path, title: document.title }); return; }
    gcPending = path;
    if (window.__gcAdded) return;
    window.__gcAdded = true;
    window.goatcounter = { no_onload: true };
    const s = document.createElement("script");
    s.async = true;
    s.src = "https://gc.zgo.at/count.js";
    s.setAttribute("data-goatcounter", "https://" + code + ".goatcounter.com/count");
    s.onload = () => { if (gcPending !== null && window.goatcounter.count) { window.goatcounter.count({ path: gcPending, title: document.title }); gcPending = null; } };
    document.head.appendChild(s);
  }

  /* ---------- панель доступності: шрифт, інтервал, кольори, зображення ---------- */
  function wireA11y() {
    const btn = document.getElementById("a11yBtn"), panel = document.getElementById("a11yPanel");
    if (!btn || !panel) return;
    const def = { fs: 0, lh: 0, ct: 0, img: 0 };
    let st = Object.assign({}, def);
    try {
      Object.assign(st, JSON.parse(localStorage.getItem("a11y") || "{}"));
      if (localStorage.getItem("a11y-big") === "1" && !localStorage.getItem("a11y")) st.fs = 1;          // старі налаштування
      if (localStorage.getItem("a11y-contrast") === "1" && !localStorage.getItem("a11y")) st.ct = 1;
    } catch (e) {}
    const apply = () => {
      const h = document.documentElement, b = document.body;
      h.classList.toggle("fs1", st.fs == 1); h.classList.toggle("fs2", st.fs == 2);
      b.classList.toggle("lh", st.lh == 1); b.classList.toggle("contrast", st.ct == 1);
      b.classList.toggle("gray", st.ct == 2); b.classList.toggle("noimg", st.img == 1);
      panel.querySelectorAll("[data-k]").forEach((x) => x.setAttribute("aria-pressed", String(st[x.dataset.k]) === x.dataset.v));
      try { localStorage.setItem("a11y", JSON.stringify(st)); } catch (e) {}
      queueFit();
    };
    apply();
    const open = (o) => { panel.hidden = !o; btn.setAttribute("aria-expanded", o); if (o) (panel.querySelector('[aria-pressed="true"]') || panel.querySelector("button")).focus(); };
    btn.addEventListener("click", () => open(panel.hidden));
    panel.addEventListener("click", (e) => {
      const x = e.target.closest("[data-k]");
      if (x) { st[x.dataset.k] = +x.dataset.v; apply(); }
      if (e.target.id === "a11yReset") { st = Object.assign({}, def); apply(); }
      if (e.target.closest("a")) open(false);
    });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !panel.hidden) { open(false); btn.focus(); } });
    document.addEventListener("click", (e) => { if (!panel.hidden && !panel.contains(e.target) && e.target !== btn) open(false); });
  }

  /* шапка: перевіряємо, чи вміщується меню в один рядок поруч із назвою */
  function fitHeader() {
    const h = document.documentElement, wrap = document.querySelector("header.main .wrap");
    const logo = wrap && wrap.querySelector(".logo"), ul = document.getElementById("menuList");
    if (!logo || !ul || !ul.children.length) return;
    h.classList.remove("hdr-tight", "nav-compact");
    if (window.innerWidth <= 1180) return;
    const fits = () => {
      const b = logo.querySelector("b"), lh = parseFloat(getComputedStyle(b).lineHeight) || 20;
      return logo.scrollWidth <= logo.clientWidth + 1 && b.offsetHeight <= lh * 2 + 2 &&
        ul.scrollWidth <= ul.clientWidth + 1 && logo.getBoundingClientRect().right <= ul.getBoundingClientRect().left + 1;
    };
    if (fits()) return;
    h.classList.add("hdr-tight");
    if (!fits()) h.classList.add("nav-compact");
  }
  let fitQueued = 0;
  const queueFit = () => { if (!fitQueued) fitQueued = requestAnimationFrame(() => { fitQueued = 0; fitHeader(); }); };

  /* ---------- інтерфейс ---------- */
  function ui() {
    const burger = document.getElementById("burger"), menu = document.getElementById("menu");
    burger.addEventListener("click", () => { const o = menu.classList.toggle("open"); burger.setAttribute("aria-expanded", o); });
    menu.addEventListener("click", (e) => { if (e.target.tagName === "A") menu.classList.remove("open"); });
    wireA11y();
    window.addEventListener("resize", queueFit);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(queueFit);
    window.addEventListener("load", queueFit);
    // галерея обладнання: майже квадратне фото — на всю картку
    document.addEventListener("load", (e) => {
      const img = e.target, box = img.parentNode;
      if (img.tagName !== "IMG" || !box.classList || !box.classList.contains("eq-slide") || !img.naturalHeight) return;
      const r = img.naturalWidth / img.naturalHeight, br = box.clientHeight ? box.clientWidth / box.clientHeight : 1;
      box.classList.toggle("fill", r / br > 0.78 && r / br < 1.3);
    }, true);
    // торкнулися чи навели на галерею — заздалегідь вантажимо сусідні фото
    document.addEventListener("pointerover", (e) => {
      const ph = e.target.closest && e.target.closest(".eq-ph");
      if (!ph || ph.dataset.woke) return;
      ph.dataset.woke = "1";
      const sl = ph.querySelectorAll(".eq-slide"), cur = [].findIndex.call(sl, (x) => x.classList.contains("on"));
      eqWake(sl[(cur + 1) % sl.length]); eqWake(sl[(cur - 1 + sl.length) % sl.length]);
    }, { passive: true });
    // гортання фото в картці: стрілки, крапки, свайп
    document.addEventListener("click", (e) => {
      const j = e.target.closest && e.target.closest("[data-jump-to]");
      if (j) { try { sessionStorage.setItem("prJump", j.dataset.jumpTo); } catch (er) {} }
      const b = e.target.closest && e.target.closest(".eq-nav, .eq-dot");
      if (!b) return;
      const ph = b.closest(".eq-ph");
      eqGo(ph, b.classList.contains("eq-dot") ? +b.dataset.i : b.classList.contains("next") ? "next" : "prev");
    });
    let tx = null;
    document.addEventListener("touchstart", (e) => { tx = e.target.closest && e.target.closest(".eq-ph") ? e.touches[0].clientX : null; }, { passive: true });
    document.addEventListener("touchend", (e) => {
      if (tx === null) return;
      const ph = e.target.closest(".eq-ph"), dx = e.changedTouches[0].clientX - tx; tx = null;
      if (ph && ph.querySelector(".eq-nav") && Math.abs(dx) > 40) eqGo(ph, dx < 0 ? "next" : "prev");
    }, { passive: true });
  }

  ui();
  load().then((ok) => {
    if (!ok) return;
    chrome();
    route();
    window.addEventListener("hashchange", route);
  });
})();
