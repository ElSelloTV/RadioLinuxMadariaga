#!/usr/bin/env python3
"""Capas del set "Estudio Broadcast" para vMix (lienzo de referencia 1920x1080).

Escribe en ../estudio-broadcast/:
  screen1-UV-w.png   mapa UV (RGBA 16 bits: R = x, G = y) sobre el panel luminoso de la derecha
  screen1-vidrio-w.png  cristal del televisor (reflejo leve y sombra del bisel), encima de la pantalla
  screen1.png        contenido de ejemplo de la pantalla (1920x1080)
  talentA-w.png      conductor A (placeholder del set anterior, sin la marca de agua)
  config.xml         capas, posiciones y planos de cámara
  thumbnail.jpg      miniatura
y ../docs/vista-previa.png con la escena completa.

Orden de capas:  1 Estudio  ->  2 Screen 1 (dinámica, UV)  ->  3 Screen 1 vidrio  ->  4 Talent A (dinámica)  ->  5 Escritorio

Uso:  python3 -I generar_capas.py
"""
import os
import struct
import zlib

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, ".."))
SET = os.path.join(RAIZ, "estudio-broadcast")
ORIG = os.path.join(RAIZ, "originales")

ESC = 1.28
RECORTE_Y0 = 130
W, H = 1920, 1080

import sys
sys.path.insert(0, AQUI)
import geometria_pantalla as gp   # contorno y bisel del televisor (se pintan en limpiar_estudio.py)

# Conductor A: posición medida sobre la escena (ver docs/ANALISIS.md)
A_CENTRO_X = 948          # px del lienzo (centro del escritorio)
A_CENTRO_Y = 524.5
A_ZOOM = 0.316


def foto_a_lienzo(p):
    return (p[0] * ESC, (p[1] - RECORTE_Y0) * ESC)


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
    quad = np.float32(gp.inner_quad())
    unidad = np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])
    Hm = cv2.getPerspectiveTransform(quad, unidad)
    SS = 4
    ys, xs = np.mgrid[0:H * SS, 0:W * SS].astype(np.float32)
    pts = np.stack([(xs.ravel() + 0.5) / SS, (ys.ravel() + 0.5) / SS], -1).reshape(-1, 1, 2)
    uv = cv2.perspectiveTransform(pts, Hm).reshape(H * SS, W * SS, 2)
    dentro = (uv[..., 0] >= 0) & (uv[..., 0] <= 1) & (uv[..., 1] >= 0) & (uv[..., 1] <= 1)
    cobertura = dentro.reshape(H, SS, W, SS).mean(axis=(1, 3))
    # UV en el centro de cada píxel
    cx, cy = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    uvc = cv2.perspectiveTransform(np.stack([cx.ravel(), cy.ravel()], -1).reshape(-1, 1, 2).astype(np.float32), Hm).reshape(H, W, 2)
    arr = np.zeros((H, W, 4), np.uint16)
    arr[..., 0] = np.round(np.clip(uvc[..., 0], 0, 1) * 65535)
    arr[..., 1] = np.round(np.clip(uvc[..., 1], 0, 1) * 65535)
    arr[..., 3] = np.round(cobertura * 65535)
    arr[cobertura == 0, 0:3] = 0
    escribir_png_rgba16(os.path.join(SET, "screen1-UV-w.png"), arr)
    return quad


def generar_vidrio():
    """Capa estática con el cristal del televisor: reflejo muy leve del estudio y sombra del bisel en los bordes.
    Va POR ENCIMA de la pantalla (entrada dinámica de vMix) y por debajo del conductor."""
    SS = 4
    q = np.float32(gp.inner_quad())
    m = np.zeros((H * SS, W * SS), np.uint8)
    cv2.fillConvexPoly(m, np.round(q * SS).astype(np.int32), 255)
    cob = cv2.resize(m, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    # distancia al borde (px) dentro del cuadrilátero
    d = cv2.distanceTransform((cob > 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    sombra = 0.26 * np.exp(-d / 3.5) + 0.07 * np.exp(-d / 24.0)          # oscurece junto al bisel
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    x0, y0 = q[:, 0].min(), q[:, 1].min()
    ancho, alto = q[:, 0].max() - x0, q[:, 1].max() - y0
    u = ((xs - x0) / ancho) * 0.93 + ((ys - y0) / alto) * 0.34            # coordenada diagonal
    brillo = 0.060 * np.exp(-((u - 0.28) / 0.10) ** 2) + 0.030 * np.exp(-((u - 0.62) / 0.17) ** 2)
    brillo += 0.035 * np.clip(1 - (ys - y0) / (alto * 0.55), 0, 1)        # el cielo del estudio se refleja arriba
    a_b = brillo * cob
    a_s = np.clip(sombra, 0, 1) * cob
    # composición de las dos capas (blanco tenue + negro) en un único RGBA
    alfa = a_b + a_s * (1 - a_b)
    col = np.where(alfa > 1e-6, (255.0 * a_b) / np.maximum(alfa, 1e-6), 0)
    rgba = np.zeros((H, W, 4), np.uint8)
    rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = np.clip(col, 0, 255).astype(np.uint8)
    rgba[..., 3] = np.round(np.clip(alfa, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(os.path.join(SET, "screen1-vidrio-w.png"), optimize=True)



def generar_pantalla1():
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
    d.text((w // 2, h // 2 - 40), "1", font=fuente, fill=(235, 240, 255), anchor="mm")
    d.text((w // 2, h // 2 + 280), "Screen 1 - Panel luminoso  1920x1080", font=chica, fill=(120, 150, 215), anchor="mm")
    for cx, cy in ((60, 60), (w - 60, 60), (60, h - 60), (w - 60, h - 60)):
        d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], outline=(235, 240, 255), width=5)
    img.save(os.path.join(SET, "screen1.png"))


def preparar_conductor():
    """Conductor A del set anterior: se le borra la marca de agua que estaba sobre la franja azul inferior."""
    a = np.array(Image.open(os.path.join(ORIG, "talentA-w.original.png")).convert("RGBA"))
    franja = a[1047:1080, 0:1890]
    texto = (franja[..., 3] > 0) & ~((franja[..., 0] == 0) & (franja[..., 1] == 0) & (franja[..., 2] == 255))
    franja[texto] = (0, 0, 255, 255)
    a[1047:1080, 0:1890] = franja
    Image.fromarray(a, "RGBA").save(os.path.join(SET, "talentA-w.png"), optimize=True)


def aplicar_uv(contenido, uv_png):
    """Vista previa: aplica el mapa UV (16 bits) con interpolación bilineal, como lo hace vMix."""
    uv = cv2.imread(uv_png, cv2.IMREAD_UNCHANGED)                  # BGRA uint16
    c = np.array(contenido.convert("RGBA"))
    ch, cw = c.shape[:2]
    mx = (uv[..., 2].astype(np.float32) / 65535.0) * (cw - 1)
    my = (uv[..., 1].astype(np.float32) / 65535.0) * (ch - 1)
    out = cv2.remap(c, mx, my, cv2.INTER_LINEAR)
    out[..., 3] = np.round(uv[..., 3].astype(np.float32) / 65535.0 * 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def poner_capa(lienzo, img, x, y, zx, zy):
    """Posiciona una capa como vMix: centro (0,0), y positivo = arriba, zoom relativo al lienzo."""
    w, h = round(zx * W), round(zy * H)
    if img.size != (w, h):
        img = img.resize((w, h), Image.LANCZOS)
    izq = round((1 + x) / 2 * W - w / 2)
    arr = round((1 - y) / 2 * H - h / 2)
    lienzo.alpha_composite(img, (izq, arr)) if izq >= 0 and arr >= 0 else lienzo.paste(img, (izq, arr), img)


def a_vmix(cx, cy, zoom):
    return 2 * cx / W - 1, 1 - 2 * cy / H, zoom


def escribir_config():
    ax, ay, az = a_vmix(A_CENTRO_X, A_CENTRO_Y, A_ZOOM)
    xml = f'''<virtualSet>
  <input name="1. Estudio" x="0" y="0" zoomX="1" zoomY="1" rotateX="0" rotateY="0" rotateZ="0">estudio-limpio-w.png</input>
  <input name="2. Screen 1" x="0" y="0" zoomX="1" zoomY="1" rotateX="0" rotateY="0" rotateZ="0" dynamic="True" uvmap="screen1-UV-w.png">screen1.png</input>
  <input name="3. Screen 1 vidrio" x="0" y="0" zoomX="1" zoomY="1" rotateX="0" rotateY="0" rotateZ="0">screen1-vidrio-w.png</input>
  <input name="4. Talent A" x="{ax:.4f}" y="{ay:.4f}" zoomX="{az:.4f}" zoomY="{az:.4f}" rotateX="0" rotateY="0" rotateZ="0" dynamic="True">talentA-w.png</input>
  <input name="5. Escritorio" x="0" y="0" zoomX="1" zoomY="1" rotateX="0" rotateY="0" rotateZ="0">escritorio-w.png</input>

  <zoom name="Close Up" x="0" y="0" zoomX="2" zoomY="2" rotateX="0" rotateY="0" rotateZ="0" />
  <zoom name="Medium Shot" x="0" y="0" zoomX="1.5" zoomY="1.5" rotateX="0" rotateY="0" rotateZ="0" />
  <zoom name="Full" x="0" y="0" zoomX="1" zoomY="1" rotateX="0" rotateY="0" rotateZ="0" />
  <zoom name="Custom" x="0" y="0" zoomX="1" zoomY="1" rotateX="0" rotateY="0" rotateZ="0" />
</virtualSet>
'''
    open(os.path.join(SET, "config.xml"), "w").write(xml)
    return ax, ay, az


def componer(docs_dir):
    lienzo = Image.open(os.path.join(SET, "estudio-limpio-w.png")).convert("RGBA")
    pant = aplicar_uv(Image.open(os.path.join(SET, "screen1.png")), os.path.join(SET, "screen1-UV-w.png"))
    lienzo.alpha_composite(pant)
    vid = os.path.join(SET, "screen1-vidrio-w.png")
    if os.path.exists(vid):
        lienzo.alpha_composite(Image.open(vid).convert("RGBA"))
    ax, ay, az = a_vmix(A_CENTRO_X, A_CENTRO_Y, A_ZOOM)
    poner_capa(lienzo, Image.open(os.path.join(SET, "talentA-w.png")).convert("RGBA"), ax, ay, az, az)
    esc = os.path.join(SET, "escritorio-w.png")
    if os.path.exists(esc):
        lienzo.alpha_composite(Image.open(esc).convert("RGBA"))
    rgb = lienzo.convert("RGB")
    os.makedirs(docs_dir, exist_ok=True)
    rgb.save(os.path.join(docs_dir, "vista-previa.png"))
    rgb.resize((320, 180), Image.LANCZOS).save(os.path.join(SET, "thumbnail.jpg"), quality=90)


def main():
    quad = generar_uv()
    print("quad de la pantalla 1 en el lienzo:", quad.round(1).tolist())
    generar_vidrio()
    generar_pantalla1()
    preparar_conductor()
    print("config:", escribir_config())
    componer(os.path.join(RAIZ, "docs"))
    print("ok")


if __name__ == "__main__":
    main()
