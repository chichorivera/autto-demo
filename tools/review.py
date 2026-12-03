#!/usr/bin/env python3
"""Arma hojas de contacto para revisar las fotos descargadas a ojo.

Uso: python3 tools/review.py <salida-dir> [modelos por hoja]
Cada fila es un set (mismo auto); la etiqueta es el id del set.
"""

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
TW, TH, LABEL = 260, 160, 190


def main():
    out = Path(sys.argv[1])
    per = int(sys.argv[2]) if len(sys.argv) > 2 else 6
    out.mkdir(parents=True, exist_ok=True)
    fetched = json.loads((ROOT / "tools" / "fetched.json").read_text())
    rows = [(s["id"], s["photos"]) for sets in fetched.values() for s in sets]
    keys = list(fetched)
    for page in range(0, len(keys), per):
        page_rows = [(sid, ph) for k in keys[page:page + per] for sid, ph in [(s["id"], s["photos"]) for s in fetched[k]]]
        if not page_rows:
            continue
        sheet = Image.new("RGB", (LABEL + 4 * TW, TH * len(page_rows)), "white")
        d = ImageDraw.Draw(sheet)
        for r, (sid, photos) in enumerate(page_rows):
            d.text((6, r * TH + 6), sid, fill="black")
            for c, p in enumerate(photos):
                im = Image.open(ROOT / p["file"])
                im.thumbnail((TW - 4, TH - 4))
                sheet.paste(im, (LABEL + c * TW, r * TH + 2))
        name = out / f"hoja-{page // per + 1:02d}.jpg"
        sheet.save(name, quality=80)
        print(name, len(page_rows), "sets")
    print(len(rows), "sets en total")


if __name__ == "__main__":
    main()
