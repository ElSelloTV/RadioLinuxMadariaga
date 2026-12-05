#!/usr/bin/env python3
"""Genera los archivos del TV de pie para el set virtual VSS 9B WIDE (vMix).

Escribe en ../vss-9b-wide/:
  VSS9B-screen1-surround-w.png  marco, pie y base (RGBA 8 bits, pantalla transparente)
  VSS9B-screen1-UV-w.png        mapa UV (RGBA 16 bits: R=x, G=y, igual que los originales)
  screen1.png                 contenido de ejemplo de la pantalla (1920x1080)
  thumbnail.jpg            miniatura del set (320x180)

Uso (desde cualquier carpeta):  python3 -I generar_tv_de_pie.py
Requiere Pillow y numpy.
"""
import os
import struct
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
SET = os.path.normpath(os.path.join(AQUI, "..", "vss-9b-wide"))

# Lienzo de referencia del set (px). Cada capa se mide en px de este lienzo.
LIENZO_W, LIENZO_H = 3840, 2160

# Geometría de dibujo (se dibuja a este tamaño y se reduce al tamaño final)
B_W, B_H = 768, 1080
W, H = 640, 900            # tamaño final de la capa (zoom 1/6 x 5/12 del lienzo)
K = W / B_W
SS = 2  # supersampling
BISEL, CHIN = 14, 24
PANT_W, PANT_H = 672, 378  # pantalla 16:9
MARCO_IZQ = (B_W - (PANT_W + 2 * BISEL)) // 2
MARCO_SUP = 20
# Pantalla (hueco) en px del tamaño final, 16:9 exacto
F_PANT_W, F_PANT_H = 560, 315
F_PANT_X, F_PANT_Y = 40, 28
PANT_Y = MARCO_SUP + BISEL  # (solo dibujo)
MARCO_ANCHO = PANT_W + 2 * BISEL
MARCO_ALTO = BISEL + PANT_H + CHIN
PIE_ANCHO = 84
PIE_Y0 = MARCO_SUP + MARCO_ALTO
BASE_Y = 956
BASE_ANCHO = 440
BASE_ALTO = 30
RUEDA_R = 17

# Posición en la escena (coordenadas vMix: centro 0,0; y positivo = arriba)
CENTRO_X_PX = 2790     # centro horizontal del TV en el lienzo
RUEDAS_Y_PX = 1500     # línea del suelo donde apoyan las ruedas
RUEDAS_Y_LOCAL = round((BASE_Y + BASE_ALTO + 34) * K)  # en px finales
B_RUEDAS_Y_LOCAL = BASE_Y + BASE_ALTO + 34


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def degradado_v(draw, caja, c0, c1):
    x0, y0, x1, y1 = caja
    n = max(1, y1 - y0)
    for i in range(n):
        draw.line([(x0, y0 + i), (x1 - 1, y0 + i)], fill=lerp(c0, c1, i / n) + (255,))


def dibujar_marco():
    g = SS
    img = Image.new("RGBA", (B_W * g, B_H * g), (0, 0, 0, 0))

    # sombra de contacto en el piso
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(sombra)
    cx = B_W // 2
    ds.ellipse([(cx - 250) * g, (B_RUEDAS_Y_LOCAL - 8) * g, (cx + 250) * g, (B_RUEDAS_Y_LOCAL + 20) * g], fill=(0, 0, 0, 175))
    sombra = sombra.filter(ImageFilter.GaussianBlur(10 * g))
    img.alpha_composite(sombra)

    d = ImageDraw.Draw(img)
    cx = B_W // 2

    # ruedas (se dibujan antes de la base)
    for sx in (-185, 185):
        x = cx + sx
        d.rectangle([(x - 4) * g, (BASE_Y + BASE_ALTO) * g, (x + 4) * g, (BASE_Y + BASE_ALTO + 8) * g], fill=(26, 27, 31, 255))
        yc = BASE_Y + BASE_ALTO + 8 + RUEDA_R
        d.ellipse([(x - RUEDA_R + 3) * g, (yc - RUEDA_R) * g, (x + RUEDA_R - 3) * g, (yc + RUEDA_R) * g], fill=(8, 8, 9, 255))
        d.ellipse([(x - 5) * g, (yc - 5) * g, (x + 5) * g, (yc + 5) * g], fill=(62, 66, 74, 255))

    # base: cara superior (trapecio) y cara frontal
    d.polygon([((cx - 200) * g, BASE_Y * g), ((cx + 200) * g, BASE_Y * g),
               ((cx + BASE_ANCHO // 2) * g, (BASE_Y + 8) * g), ((cx - BASE_ANCHO // 2) * g, (BASE_Y + 8) * g)],
              fill=(44, 47, 54, 255))
    degradado_v(d, ((cx - BASE_ANCHO // 2) * g, (BASE_Y + 8) * g, (cx + BASE_ANCHO // 2) * g, (BASE_Y + BASE_ALTO) * g),
                (22, 23, 27), (8, 8, 10))
    d.line([((cx - BASE_ANCHO // 2) * g, (BASE_Y + 8) * g), ((cx + BASE_ANCHO // 2) * g, (BASE_Y + 8) * g)],
           fill=(86, 92, 104, 255), width=g + 1)

    # pie (columna de dos tonos, con junta vertical como en la referencia)
    x0 = cx - PIE_ANCHO // 2
    mitad = x0 + int(PIE_ANCHO * 0.30)
    d.rectangle([x0 * g, PIE_Y0 * g, mitad * g, BASE_Y * g], fill=(11, 12, 14, 255))
    d.rectangle([(mitad + 3) * g, PIE_Y0 * g, (x0 + PIE_ANCHO) * g, BASE_Y * g], fill=(20, 21, 25, 255))
    d.rectangle([(mitad + 3) * g, PIE_Y0 * g, (mitad + 6) * g, BASE_Y * g], fill=(46, 50, 58, 255))
    d.line([(x0 + PIE_ANCHO) * g, PIE_Y0 * g, (x0 + PIE_ANCHO) * g, BASE_Y * g], fill=(30, 40, 70, 255), width=2 * g)

    # cuerpo del TV
    xl = MARCO_IZQ
    caja = (xl * g, MARCO_SUP * g, (xl + MARCO_ANCHO) * g, (MARCO_SUP + MARCO_ALTO) * g)
    d.rounded_rectangle(caja, radius=8 * g, fill=(9, 9, 11, 255))
    degradado_v(d, (xl * g + 8 * g, MARCO_SUP * g + 2 * g, (xl + MARCO_ANCHO) * g - 8 * g, (MARCO_SUP + MARCO_ALTO) * g - 2 * g),
                (22, 23, 28), (7, 7, 9))
    # brillo del borde superior y reflejo azul inferior (ambiente del estudio)
    d.line([(xl + 8) * g, (MARCO_SUP + 1) * g, (xl + MARCO_ANCHO - 8) * g, (MARCO_SUP + 1) * g], fill=(96, 104, 120, 255), width=2 * g)
    d.line([(xl + 8) * g, (MARCO_SUP + MARCO_ALTO - 2) * g, (xl + MARCO_ANCHO - 8) * g, (MARCO_SUP + MARCO_ALTO - 2) * g],
           fill=(24, 52, 120, 255), width=2 * g)
    d.rounded_rectangle(caja, radius=8 * g, outline=(52, 56, 66, 255), width=2 * g)
    # pequeño indicador de encendido en el mentón
    d.ellipse([(cx - 3) * g, (PANT_Y + PANT_H + 9) * g, (cx + 3) * g, (PANT_Y + PANT_H + 15) * g], fill=(40, 120, 255, 255))

    img = img.resize((W, H), Image.LANCZOS)

    # recortar el hueco de la pantalla (transparente) con borde exacto en píxeles
    a = np.array(img)
    a[F_PANT_Y:F_PANT_Y + F_PANT_H, F_PANT_X:F_PANT_X + F_PANT_W] = 0
    return Image.fromarray(a, "RGBA")


def escribir_png_rgba16(ruta, arr16):
    """PNG RGBA de 16 bits sin dependencias extra (Pillow no escribe RGBA16)."""
    h, w, _ = arr16.shape
    crudo = b"".join(b"\x00" + arr16[y].astype(">u2").tobytes() for y in range(h))

    def chunk(tipo, datos):
        c = struct.pack(">I", len(datos)) + tipo + datos
        return c + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)

    with open(ruta, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 16, 6, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(crudo, 9)))
        f.write(chunk(b"IEND", b""))


def generar_uv(ruta):
    arr = np.zeros((H, W, 4), dtype=np.uint16)
    xs = (np.arange(F_PANT_W) + 0.5) / F_PANT_W
    ys = (np.arange(F_PANT_H) + 0.5) / F_PANT_H
    sub = arr[F_PANT_Y:F_PANT_Y + F_PANT_H, F_PANT_X:F_PANT_X + F_PANT_W]
    sub[..., 0] = np.round(xs[None, :] * 65535).astype(np.uint16)   # R = x
    sub[..., 1] = np.round(ys[:, None] * 65535).astype(np.uint16)   # G = y (arriba=0)
    sub[..., 3] = 65535
    escribir_png_rgba16(ruta, arr)


def generar_pantalla(ruta):
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        d.line([(0, y), (w, y)], fill=lerp((14, 36, 84), (4, 10, 28), y / h))
    for x in range(0, w, 120):
        d.line([(x, 0), (x, h)], fill=(22, 48, 104), width=2)
    for y in range(0, h, 120):
        d.line([(0, y), (w, y)], fill=(22, 48, 104), width=2)
    fuente = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 420)
    chica = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 64)
    d.text((w // 2, h // 2 - 40), "1", font=fuente, fill=(235, 240, 255), anchor="mm")
    d.text((w // 2, h // 2 + 280), "Screen 1 - TV de pie  1920x1080", font=chica, fill=(120, 150, 215), anchor="mm")
    for (cx, cy) in ((60, 60), (w - 60, 60), (60, h - 60), (w - 60, h - 60)):
        d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], outline=(235, 240, 255), width=5)
    img.save(ruta)


def capa(n):
    return Image.open(os.path.join(SET, n)).convert("RGBA")


def poner(lienzo, img, x, y, zx, zy):
    """Posiciona una capa como lo hace vMix (centro 0,0; zoom relativo al lienzo)."""
    w, h = round(zx * LIENZO_W), round(zy * LIENZO_H)
    if img.size != (w, h):
        img = img.resize((w, h), Image.LANCZOS)
    izq = round((1 + x) / 2 * LIENZO_W - w / 2)
    arr = round((1 - y) / 2 * LIENZO_H - h / 2)
    lienzo.paste(img, (izq, arr), img)


def aplicar_uv(contenido, uv):
    """Proyecta `contenido` sobre la pantalla definida por el mapa UV (8/16 bits)."""
    uvp = np.array(uv)
    c = np.array(contenido.convert("RGBA"))
    ch, cw = c.shape[:2]
    out = np.zeros_like(uvp)
    m = uvp[..., 3] > 0
    xs = np.clip((uvp[..., 0][m].astype(np.float32) / 255 * (cw - 1)).round().astype(int), 0, cw - 1)
    ys = np.clip((uvp[..., 1][m].astype(np.float32) / 255 * (ch - 1)).round().astype(int), 0, ch - 1)
    out[m] = c[ys, xs]
    out[..., 3] = np.where(m, uvp[..., 3], 0)
    return Image.fromarray(out, "RGBA")


def componer_escena():
    """Vista previa aproximada de la escena completa (solo para la miniatura)."""
    z = (W / LIENZO_W, H / LIENZO_H)
    x_tv = 2 * CENTRO_X_PX / LIENZO_W - 1
    arriba = RUEDAS_Y_PX - RUEDAS_Y_LOCAL
    y_tv = 1 - 2 * (arriba + H / 2) / LIENZO_H
    lienzo = Image.new("RGBA", (LIENZO_W, LIENZO_H), (0, 0, 0, 255))

    poner(lienzo, Image.open(os.path.join(SET, "VSS9B-skyline-example.jpg")).convert("RGBA"), 0, 0.045, .65, .65)
    poner(lienzo, capa("VSS9B-midground-w.png"), 0, 0, 1, 1)
    # el UV es de 16 bits: para la vista previa se pasa a 8 bits
    uv8 = np.array(Image.open(os.path.join(SET, "VSS9B-screen1-UV-w.png")).convert("RGBA"))
    poner(lienzo, aplicar_uv(Image.open(os.path.join(SET, "screen1.png")), uv8), x_tv, y_tv, *z)
    poner(lienzo, capa("VSS9B-screen1-surround-w.png"), x_tv, y_tv, *z)
    poner(lienzo, capa("talentA-w.png"), 0, 0.12, .28, .28)
    poner(lienzo, capa("VSS9B-desk-w.png"), 0, -.5, 1, .5)
    uv3 = np.array(Image.open(os.path.join(SET, "VSS9B-screen3-UV-w.png")).convert("RGBA"))
    poner(lienzo, aplicar_uv(Image.open(os.path.join(SET, "screen3.png")), uv3), 0, -.5, .2, .5)
    poner(lienzo, capa("VSS9B-screen3-surround-w.png"), 0, -.5, .2, .5)
    return lienzo, x_tv, y_tv


def main():
    generar_pantalla(os.path.join(SET, "screen1.png"))
    dibujar_marco().save(os.path.join(SET, "VSS9B-screen1-surround-w.png"), optimize=True)
    generar_uv(os.path.join(SET, "VSS9B-screen1-UV-w.png"))
    escena, x_tv, y_tv = componer_escena()
    escena.convert("RGB").resize((1280, 720), Image.LANCZOS).save(os.path.join(AQUI, "..", "docs", "vista-previa.png"))
    escena.convert("RGB").resize((320, 180), Image.LANCZOS).save(os.path.join(SET, "thumbnail.jpg"), quality=90)
    print("x=%.4f y=%.4f zoomX=%.6f zoomY=%.6f" % (x_tv, y_tv, W / LIENZO_W, H / LIENZO_H))


if __name__ == "__main__":
    main()
