#!/usr/bin/env python3
"""Televisor embutido en el frente de cerezo del escritorio (capas "7. Screen 3" y "8. Screen 3 edge").

Escribe en ../vss-9b-wide/:
  VSS9B-screen3-UV-w.png        mapa UV (RGBA 16 bits: R = x, G = y), pantalla rectangular de frente
  VSS9B-screen3-surround-w.png  bisel negro fino con sombra suave (RGBA 8 bits, hueco transparente)
  screen3.png                   contenido de ejemplo de la pantalla (1920x1080, sin marcas de terceros)

La capa mide 768x1080 px y se coloca en x=0, y=-0.5 (centrada abajo del lienzo 4K), por lo que
su esquina superior izquierda está en el lienzo en (1536, 1080).

Uso:  python3 -I generar_tv_escritorio.py
"""
import os
import struct
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
SET = os.path.normpath(os.path.join(AQUI, "..", "vss-9b-wide"))

CAPA_W, CAPA_H = 768, 1080
CAPA_X0, CAPA_Y0 = 1536, 1080            # esquina de la capa en el lienzo

# Pantalla (16:9) en px del lienzo: centrada en el frente de cerezo del escritorio
PANT_W, PANT_H = 440, 248
CENTRO_LIENZO = (1945, 1368)
BISEL = 11
RADIO = 7

PANT_X = CENTRO_LIENZO[0] - PANT_W // 2 - CAPA_X0      # en coordenadas de la capa
PANT_Y = CENTRO_LIENZO[1] - PANT_H // 2 - CAPA_Y0


def escribir_png_rgba16(ruta, arr16):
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


def generar_uv():
    arr = np.zeros((CAPA_H, CAPA_W, 4), np.uint16)
    xs = (np.arange(PANT_W) + 0.5) / PANT_W
    ys = (np.arange(PANT_H) + 0.5) / PANT_H
    sub = arr[PANT_Y:PANT_Y + PANT_H, PANT_X:PANT_X + PANT_W]
    sub[..., 0] = np.round(xs[None, :] * 65535).astype(np.uint16)
    sub[..., 1] = np.round(ys[:, None] * 65535).astype(np.uint16)
    sub[..., 3] = 65535
    escribir_png_rgba16(os.path.join(SET, "VSS9B-screen3-UV-w.png"), arr)


def generar_marco():
    SS = 4
    W, H = CAPA_W * SS, CAPA_H * SS
    x0, y0 = PANT_X * SS, PANT_Y * SS
    x1, y1 = (PANT_X + PANT_W) * SS, (PANT_Y + PANT_H) * SS
    b, r = BISEL * SS, RADIO * SS

    # sombra suave alrededor: el televisor queda hundido en la madera
    sombra = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sombra).rounded_rectangle([x0 - b - 2 * SS, y0 - b - 1 * SS, x1 + b + 2 * SS, y1 + b + 5 * SS], radius=r + 2 * SS, fill=150)
    sombra = sombra.filter(ImageFilter.GaussianBlur(9 * SS))

    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    img.putalpha(sombra)
    d = ImageDraw.Draw(img)
    # bisel negro con degradé vertical
    ext = [x0 - b, y0 - b, x1 + b, y1 + b]
    bisel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    db = ImageDraw.Draw(bisel)
    n = ext[3] - ext[1]
    for i in range(int(n)):
        t = i / n
        c = int(26 - 18 * t)
        db.line([(ext[0], ext[1] + i), (ext[2], ext[1] + i)], fill=(c, c, c + 3, 255))
    mascara = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mascara).rounded_rectangle(ext, radius=r, fill=255)
    img.paste(bisel, (0, 0), mascara)
    d = ImageDraw.Draw(img)
    # brillo fino en el borde superior (reflejo de la luz) y borde exterior definido
    d.rounded_rectangle(ext, radius=r, outline=(96, 98, 108, 255), width=max(1, SS // 2))
    d.line([(ext[0] + r, ext[1] + SS), (ext[2] - r, ext[1] + SS)], fill=(150, 152, 160, 255), width=SS // 2 + 1)
    # indicador de encendido
    cx = (x0 + x1) // 2
    d.ellipse([cx - 2 * SS, y1 + b // 2 - SS, cx + 2 * SS, y1 + b // 2 + SS], fill=(40, 130, 255, 255))
    # hueco de la pantalla: transparente exacto
    arr = np.array(img.resize((CAPA_W, CAPA_H), Image.LANCZOS))
    arr[PANT_Y:PANT_Y + PANT_H, PANT_X:PANT_X + PANT_W] = 0
    Image.fromarray(arr, "RGBA").save(os.path.join(SET, "VSS9B-screen3-surround-w.png"), optimize=True)


def generar_pantalla():
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip((14, 36, 84), (4, 10, 28))))
    for x in range(0, w, 120):
        d.line([(x, 0), (x, h)], fill=(22, 48, 104), width=2)
    for y in range(0, h, 120):
        d.line([(0, y), (w, y)], fill=(22, 48, 104), width=2)
    fuente = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 420)
    chica = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 64)
    d.text((w // 2, h // 2 - 40), "3", font=fuente, fill=(235, 240, 255), anchor="mm")
    d.text((w // 2, h // 2 + 280), "Screen 3 - TV del escritorio  1920x1080", font=chica, fill=(120, 150, 215), anchor="mm")
    for cx, cy in ((60, 60), (w - 60, 60), (60, h - 60), (w - 60, h - 60)):
        d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], outline=(235, 240, 255), width=5)
    img.save(os.path.join(SET, "screen3.png"))


def main():
    generar_uv()
    generar_marco()
    generar_pantalla()
    print("pantalla en la capa: x=%d y=%d  %dx%d  (lienzo: centro %s)" % (PANT_X, PANT_Y, PANT_W, PANT_H, CENTRO_LIENZO))


if __name__ == "__main__":
    main()
