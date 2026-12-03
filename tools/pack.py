#!/usr/bin/env python3
"""Arma pack.json y las fotos WebP a partir de lo descargado y lo revisado.

Entradas:
  tools/models.py     modelos, versiones y precios
  tools/fetched.json  sets de fotos descargados por fetch.py
  tools/review.json   revisión a ojo: color de cada set y fotos descartadas

Un set sin color en review.json no entra al paquete: así ninguna foto se
publica sin que alguien la haya mirado.

Uso: python3 tools/pack.py
"""

import json
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from models import MODELS, NAMES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
QUALITY = 82

DEALER = {
    "name": "Autos Alerce",
    "tagline": "Autos usados en Santiago",
    "city": "Santiago",
    "hours": "Lunes a viernes de 9:30 a 19:00 · Sábado de 10:00 a 14:00",
    "brandColor": "#0E7C66",
    "heroTitle": "Autos usados revisados, listos para transferir",
    "heroSubtitle": "Precio publicado, fotos reales y financiamiento a tu medida. Escríbenos por WhatsApp y te respondemos en minutos.",
}


def webp(src: Path) -> tuple[str, int, int]:
    dst = src.with_suffix(".webp")
    img = Image.open(src)
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        img.save(dst, "WEBP", quality=QUALITY, method=6)
    return str(dst.relative_to(ROOT)), img.width, img.height


def main():
    fetched = json.loads((ROOT / "tools" / "fetched.json").read_text())
    review = json.loads((ROOT / "tools" / "review.json").read_text())
    reviewed = review["sets"]

    models, used = [], set()
    for m in MODELS:
        key = f"{m['brand']}/{m['model']}"
        sets = []
        for s in fetched.get(key, []):
            r = reviewed.get(s["id"])
            if not r or not r.get("color"):
                continue
            drop = set(r.get("drop", []))
            photos = []
            for i, p in enumerate(s["photos"], 1):
                if i in drop:
                    continue
                file, w, h = webp(ROOT / p["file"])
                used.add(file)
                photos.append({
                    "file": file, "width": w, "height": h,
                    "credit": {k: p[k] for k in ("title", "author", "license", "licenseUrl", "source")},
                })
            if photos:
                sets.append({"id": s["id"], "color": r["color"], "photos": photos})
        if not sets:
            print(f"  sin sets revisados, se omite: {key}")
            continue
        brand_name, model_name = NAMES[key]
        models.append({
            "brand": m["brand"], "model": m["model"], "brandName": brand_name, "modelName": model_name,
            "body": m["body"], "doors": m["doors"], "years": list(m["years"]), "price": m["price"],
            "weight": m["weight"],
            "versions": [
                {"name": n, "engineCc": cc, "fuel": f, "transmission": t, "drivetrain": d, "factor": k}
                for n, cc, f, t, d, k in m["versions"]
            ],
            "sets": sets,
        })

    ids = {s["id"] for m in models for s in m["sets"]}
    minimal = [i for i in review["minimal"] if i in ids]
    if len(minimal) != len(review["minimal"]):
        print("  aviso: el perfil mínimo menciona sets que no quedaron en el paquete")

    pack = {"format": 1, "dealer": DEALER, "models": models, "minimal": minimal}
    (ROOT / "pack.json").write_text(json.dumps(pack, ensure_ascii=False, indent=1) + "\n")

    # Borra WebP huérfanos (de sets descartados en una revisión anterior).
    for f in (ROOT / "photos").rglob("*.webp"):
        if str(f.relative_to(ROOT)) not in used:
            f.unlink()

    n_sets = sum(len(m["sets"]) for m in models)
    n_photos = sum(len(s["photos"]) for m in models for s in m["sets"])
    print(f"pack.json: {len(models)} modelos, {n_sets} sets, {n_photos} fotos, perfil mínimo de {len(minimal)}")


if __name__ == "__main__":
    main()
