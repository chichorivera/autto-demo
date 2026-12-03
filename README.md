# Autto · paquete de demo

Datos de ejemplo para [Autto](https://github.com/chichorivera/autto): una automotora ficticia con modelos populares en el mercado chileno de usados, sus versiones, precios de referencia y fotos reales con licencia libre.

Autto lo descarga solo:

```bash
autto demo -perfil minimo    # una docena de autos
autto demo -perfil amplio    # 240 autos
```

o, para un demo público que se reinicia cada hora, `AUTTO_DEMO=amplio autto serve`. Ver la [documentación del demo](https://github.com/chichorivera/autto/blob/main/docs/demo.md).

## Contenido

| Archivo | Qué es |
|---|---|
| `pack.json` | Modelos (marca, generación, versiones, precio de referencia), sets de fotos con su color y crédito, y la lista del perfil mínimo |
| `photos/` | Fotos en WebP, 1600 px de ancho, sin metadatos EXIF |
| `tools/` | Cómo se arma el paquete (ver abajo) |

Un **set** son fotos del mismo auto físico (mismo autor, mismo día): así el color que publica el demo calza con todas las fotos de ese auto.

## Licencias

- **Fotos:** cada una conserva su licencia original de [Wikimedia Commons](https://commons.wikimedia.org) (CC0, dominio público, CC BY o CC BY-SA). Autor, licencia y página de origen están en `pack.json`, y Autto los publica en `/demo/creditos` y en la ficha de cada auto. Si reutilizas una foto fuera de este paquete, respeta su licencia.
- **Datos y herramientas:** MIT, igual que Autto.
- Marcas y modelos se nombran solo para describir los autos; no hay relación con los fabricantes. La automotora, los precios y las patentes son ficticios.

¿Eres autor de una foto y prefieres que no esté? Abre un issue y la retiramos.

## Rearmar el paquete

```bash
python3 tools/fetch.py              # busca y descarga fotos (respeta los límites de Commons; tarda)
python3 tools/review.py /tmp/hojas  # hojas de contacto para revisar a ojo
# anota color y descartes de cada set en tools/review.json
python3 tools/pack.py               # genera pack.json y las fotos WebP
```

Requiere Python 3.11+ y Pillow. Para agregar un modelo, súmalo en `tools/models.py` con un slug que exista en la semilla de Autto (o Autto lo creará al cargar).
