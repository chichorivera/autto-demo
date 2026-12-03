#!/usr/bin/env python3
"""Busca y descarga fotos con licencia libre desde Wikimedia Commons.

Para cada modelo de models.py busca fotos del modelo en los años de su
generación y las agrupa en «sets»: fotos del mismo autor tomadas el mismo día,
que casi siempre son el mismo auto físico (así el color del auto calza en todas
sus fotos). Guarda las fotos a 1600 px sin metadatos EXIF y anota el crédito de
cada una.

Uso:
    python3 tools/fetch.py              # todos los modelos
    python3 tools/fetch.py toyota/rav4  # solo algunos

Salida: photos/<marca>-<modelo>/<set>-<n>.jpg y tools/fetched.json
(insumo de tools/review.py y tools/pack.py).
"""

import html
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from models import MODELS  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
API = "https://commons.wikimedia.org/w/api.php"
UA = "demo-dataset-builder/0.1 (open-source dataset tool)"
WIDTH = 1600
MAX_SETS = 4
MAX_PHOTOS = 4

LICENSES = re.compile(r"^(cc0|public domain|pd|cc by(-sa)? \d\.\d)", re.I)
EXCLUDE = re.compile(
    r"\b(engine|motor|badge|emblem|logo|wheels?|rims?|lights?|lamps?|detail|close|police|polic[ií]a|taxi|"
    r"rally|race|racing|crash|accident|wreck|damaged|rust|rusty|tuning|tuned|modified|ambulance|fire|army|"
    r"military|concept|prototype|toys?|model car|diecast|lego|scale|show|salon|iaa|expo|messe|museum|"
    r"auto china|geneva|genf|frankfurt|paris|essen|interior|cockpit|dashboard|seats?|trunk|boot|camper|"
    r"conversion|limo|limousine|hearse|gt3|drift)\b",
    re.I,
)
STEM = re.compile(r"\b(front|rear|side|back|left|right|img|dsc|\d+)\b|[(),_-]", re.I)
BRAND_RE = {
    "mercedes-benz": r"mercedes|benz",
    "renault": r"renault|dacia",
    "kia": r"kia",
    "great-wall": r"great ?wall",
}


def api(params):
    params = {"format": "json", **params}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers={"User-Agent": UA})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                raise
            time.sleep(10 + attempt * 20)
            print("  reintento:", e, file=sys.stderr)


def text(meta, key):
    v = meta.get(key, {}).get("value", "")
    v = re.sub(r"<[^>]+>", "", str(v))
    return html.unescape(v).strip()


def search(query):
    out, cont = [], {}
    for _ in range(4):
        d = api({
            "action": "query", "generator": "search", "gsrnamespace": 6, "gsrlimit": 50,
            "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo",
            "iiprop": "url|size|extmetadata", "iiurlwidth": 1920, **cont,
        })
        out += list(d.get("query", {}).get("pages", {}).values())
        if "continue" not in d:
            break
        cont = dict(d["continue"])
        time.sleep(1.5)
    return out


def year_of(title, meta):
    m = re.search(r"\b(19[89]\d|20[0-3]\d)\b", title)
    if m:
        return int(m.group(1)), "title"
    dt = text(meta, "DateTimeOriginal")
    m = re.search(r"(19|20)\d\d", dt)
    return (int(m.group(0)), "taken") if m else (None, None)


def view_of(title):
    t = title.lower()
    if re.search(r"front|vorne|avant|frente|\bfl\b|\bfr\b|3/4", t):
        return 0
    if re.search(r"rear|back|hinten|heck|arrière|trasera|\brl\b|\brr\b", t):
        return 2
    if re.search(r"side|seite|profile|lateral", t):
        return 1
    return 1


def candidates(m):
    brand_re = re.compile(BRAND_RE.get(m["brand"], re.escape(m["search"].split()[0])), re.I)
    model_re = re.compile(m["match"], re.I)
    y0, y1 = m["years"]
    seen, out = set(), []
    for p in search(m["search"]):
        title = p["title"].removeprefix("File:")
        if title in seen or "imageinfo" not in p:
            continue
        seen.add(title)
        ii = p["imageinfo"][0]
        meta = ii.get("extmetadata", {})
        if not (brand_re.search(title) and model_re.search(title)) or EXCLUDE.search(title):
            continue
        if not LICENSES.match(text(meta, "LicenseShortName")):
            continue
        if "personality" in text(meta, "Restrictions").lower():
            continue
        w, h = ii.get("width", 0), ii.get("height", 0)
        if w < WIDTH or not (1.3 <= w / max(h, 1) <= 2.0):
            continue
        year, src = year_of(title, meta)
        if year is None:
            continue
        lo, hi = (y0 - 1, y1 + 1) if src == "title" else (y0, y1 + 3)
        if not lo <= year <= hi:
            continue
        taken = text(meta, "DateTimeOriginal")[:10] or "?"
        out.append({
            "title": title,
            "thumb": ii["thumburl"],
            "source": ii["descriptionurl"],
            "author": text(meta, "Artist")[:120] or "Desconocido",
            "license": text(meta, "LicenseShortName"),
            "licenseUrl": text(meta, "LicenseUrl"),
            "taken": taken,
            "quality": "quality" in text(meta, "Assessments").lower(),
            "view": view_of(title),
        })
    return out


def group(cands):
    groups = defaultdict(list)
    for c in cands:
        # Sin fecha de captura, se agrupa por el nombre del archivo sin números ni vista.
        day = c["taken"] if c["taken"] != "?" else STEM.sub("", c["title"].rsplit(".", 1)[0]).strip().lower()
        groups[(c["author"], day)].append(c)
    scored = []
    for photos in groups.values():
        photos.sort(key=lambda c: (c["view"], c["title"]))
        views = {c["view"] for c in photos}
        score = (3 if 0 in views else 0) + (3 if 2 in views else 0) + min(len(photos), 4) + 2 * any(c["quality"] for c in photos)
        if len(photos) == 1:
            score -= 2
        scored.append((score, photos[:MAX_PHOTOS]))
    scored.sort(key=lambda s: -s[0])
    return [p for _, p in scored[:MAX_SETS]]


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
            break
        except Exception as e:  # noqa: BLE001
            if attempt == 3:
                raise
            time.sleep(10 + attempt * 20)
            print("  reintento descarga:", e, file=sys.stderr)
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    if img.width > WIDTH:
        img = img.resize((WIDTH, round(img.height * WIDTH / img.width)), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, "JPEG", quality=82, optimize=True, progressive=True)  # sin EXIF ni GPS
    return img.width, img.height


def main():
    only = set(sys.argv[1:])
    out_path = ROOT / "tools" / "fetched.json"
    fetched = json.loads(out_path.read_text()) if out_path.exists() else {}
    for m in MODELS:
        key = f"{m['brand']}/{m['model']}"
        if only and key not in only:
            continue
        slug = f"{m['brand']}-{m['model']}"
        sets = group(candidates(m))
        print(f"{key}: {len(sets)} sets, {sum(len(s) for s in sets)} fotos")
        result = []
        for si, photos in enumerate(sets, 1):
            entry = {"id": f"{slug}-{si}", "photos": []}
            for pi, c in enumerate(photos, 1):
                rel = f"photos/{slug}/{si}-{pi}.jpg"
                w, h = download(c["thumb"], ROOT / rel)
                entry["photos"].append({"file": rel, "width": w, "height": h, **{k: c[k] for k in ("title", "author", "license", "licenseUrl", "source")}})
                time.sleep(1.0)
            result.append(entry)
        fetched[key] = result
        out_path.write_text(json.dumps(fetched, ensure_ascii=False, indent=1))
        time.sleep(2)


if __name__ == "__main__":
    main()
