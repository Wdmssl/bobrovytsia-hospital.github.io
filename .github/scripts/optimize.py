"""
Стиснення фото та великих PDF у папці uploads/.

Фото:  зменшує до 1600 px по довшій стороні, якість JPEG 82,
       повертає правильну орієнтацію і прибирає метадані (зокрема GPS).
PDF:   файли понад 4 МБ стискає через Ghostscript (150 dpi),
       зберігає результат, лише якщо він помітно менший.

Назви файлів не змінюються, тож посилання на сайті лишаються робочими.

Для телефонів: поруч із кожним фото створює зменшені копії (назва.w480.jpg,
назва.w800.jpg, назва.w1200.jpg), а в content/media.json записує розміри фото
й наявні копії. Сайт підставляє браузеру найменшу копію, якої досить для екрана.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageOps

ROOT = sys.argv[1] if len(sys.argv) > 1 else "uploads"
MAX_SIDE = 1600
JPEG_QUALITY = 82
PDF_MIN_BYTES = 4 * 1024 * 1024
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}

saved_total = 0


def human(n):
    return f"{n / 1024 / 1024:.2f} МБ" if n >= 1024 * 1024 else f"{n / 1024:.0f} КБ"


def optimize_image(path):
    global saved_total
    before = os.path.getsize(path)
    ext = os.path.splitext(path)[1].lower()
    try:
        with Image.open(path) as im:
            fmt = im.format
            has_exif = bool(im.info.get("exif"))
            too_big = max(im.size) > MAX_SIDE
            # маленькі файли без метаданих не чіпаємо
            if not too_big and not has_exif and before < 400 * 1024:
                return
            im = ImageOps.exif_transpose(im)
            if too_big:
                im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
            fd, tmp = tempfile.mkstemp(suffix=ext)
            os.close(fd)
            if fmt == "JPEG" or ext in (".jpg", ".jpeg"):
                if im.mode not in ("RGB", "L"):
                    im = im.convert("RGB")
                im.save(tmp, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)
            elif fmt == "PNG" or ext == ".png":
                im.save(tmp, "PNG", optimize=True)
            elif fmt == "WEBP" or ext == ".webp":
                im.save(tmp, "WEBP", quality=JPEG_QUALITY, method=6)
            else:
                os.remove(tmp)
                return
    except Exception as e:  # пошкоджений файл тощо — пропускаємо
        print(f"  пропущено {path}: {e}")
        return
    after = os.path.getsize(tmp)
    # зберігаємо, якщо менше або якщо треба було прибрати метадані/зменшити
    if after < before or has_exif or too_big:
        shutil.move(tmp, path)
        saved_total += max(0, before - after)
        print(f"  фото  {path}: {human(before)} → {human(after)}")
    else:
        os.remove(tmp)


def optimize_pdf(path):
    global saved_total
    before = os.path.getsize(path)
    if before < PDF_MIN_BYTES or not shutil.which("gs"):
        return
    fd, tmp = tempfile.mkstemp(suffix=".pdf")
    os.close(fd)
    cmd = ["gs", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.5", "-dPDFSETTINGS=/ebook",
           "-dNOPAUSE", "-dQUIET", "-dBATCH", f"-sOutputFile={tmp}", path]
    try:
        subprocess.run(cmd, check=True, timeout=300)
    except Exception as e:
        print(f"  пропущено {path}: {e}")
        os.remove(tmp)
        return
    after = os.path.getsize(tmp)
    if 0 < after < before * 0.8:
        shutil.move(tmp, path)
        saved_total += before - after
        print(f"  PDF   {path}: {human(before)} → {human(after)}")
    else:
        os.remove(tmp)


VARIANTS = (480, 800, 1200)
VAR_RX = ".w%d.jpg"
MANIFEST = "content/media.json"


def is_variant(name):
    return any(name.endswith(VAR_RX % w) for w in VARIANTS)


for dirpath, _, files in os.walk(ROOT):
    for name in files:
        p = os.path.join(dirpath, name)
        ext = os.path.splitext(name)[1].lower()
        if ext in IMG_EXT and not is_variant(name):
            optimize_image(p)
        elif ext == ".pdf":
            optimize_pdf(p)


# ---------- зменшені копії для телефонів і маніфест ----------
try:
    with open(MANIFEST, encoding="utf-8") as f:
        old = json.load(f)
except Exception:
    old = {}
manifest, made = {}, 0
for dirpath, _, files in os.walk("uploads"):
    for name in sorted(files):
        p = os.path.join(dirpath, name).replace(os.sep, "/")
        base, ext = os.path.splitext(p)
        if ext.lower() not in IMG_EXT or is_variant(name):
            continue
        try:
            size = os.path.getsize(p)
            with Image.open(p) as im0:
                im0 = ImageOps.exif_transpose(im0)
                w, h = im0.size
                have = []
                for vw in VARIANTS:
                    if vw > w * 0.87:
                        continue
                    out = base + VAR_RX % vw
                    stale = not os.path.exists(out) or (old.get(p) or [0, 0, -1])[2] != size
                    if stale:
                        im = im0.convert("RGB")
                        im = im.resize((vw, max(1, round(h * vw / w))), Image.LANCZOS)
                        im.save(out, "JPEG", quality=78, optimize=True, progressive=True)
                        made += 1
                    have.append(vw)
                manifest[p] = [w, h, size, have]
        except Exception as e:
            print(f"  копії не створено для {p}: {e}")
# прибираємо копії фото, яких уже немає
for dirpath, _, files in os.walk("uploads"):
    for name in files:
        if is_variant(name):
            src_base = os.path.join(dirpath, name).replace(os.sep, "/").rsplit(".w", 1)[0]
            if not any((src_base + e) in manifest for e in (".jpg", ".jpeg", ".png", ".webp", ".JPG", ".JPEG", ".PNG")):
                os.remove(os.path.join(dirpath, name))
os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
with open(MANIFEST, "w", encoding="utf-8") as f:
    json.dump(manifest, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
print(f"Зменшених копій створено: {made}; фото в маніфесті: {len(manifest)}")

print(f"Заощаджено: {human(saved_total)}")
