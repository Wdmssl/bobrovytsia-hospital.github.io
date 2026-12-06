# Сайт КНП «Бобровицька опорна лікарня»

Сайт публікується через GitHub Pages.

## Як редагувати
Увесь текст сайту лежить у папці `content/` і редагується через адмін-панель
**Pages CMS**: https://app.pagescms.org → вибрати цей репозиторій.

- `content/news.json` — новини (формат: {"items": [...]})
- `content/pages.json` — додаткові сторінки (можна показати в меню)
- `content/documents.json` — документи
- `content/vacancies.json` — вакансії
- `content/about.json` — про лікарню, керівництво, структура
- `content/departments.json` — відділення, діагностика
- `content/services.json` — КТ, поліклініка, платні послуги
- `content/settings.json` — контакти, телефони, посилання на Health24
- `content/holidays.json` — професійні свята й тексти привітань
- `uploads/` — фото та файли

## Для розробника
- `index.html` — каркас сторінки
- `assets/style.css` — дизайн
- `assets/app.js` — логіка: читає `content/*.json` і будує сторінки
- `.pages.yml` — налаштування форм адмін-панелі
