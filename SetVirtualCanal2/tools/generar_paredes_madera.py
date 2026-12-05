#!/usr/bin/env python3
"""Reemplaza el azul de las paredes laterales del set VSS 9B WIDE por caoba.

Lee   ../originales/VSS9B-midground-w.original.png  (sala original, sin tocar)
      ../texturas/caoba-referencia.png               (textura de caoba de referencia)
Escribe ../vss-9b-wide/VSS9B-midground-w.png         (sala con paredes de madera)

Qué hace:
  1. Paneles azules (2 por pared): se cubren con madera en perspectiva. La luz, las
     juntas y los reflejos de los focos del panel original se conservan sobre la madera.
  2. Reflejos azules difusos en el piso (a los lados): se tiñen de caoba, siguen difusos.
  3. El resplandor lavanda que el azul dejaba sobre los paneles blancos se entibia.
  Todo lo que no es azul lateral (marcos, ventana, escritorio, neón de la tarima) queda igual.

Uso:  python3 -I generar_paredes_madera.py
Requiere numpy, Pillow y opencv-python-headless.
"""
import os

import cv2
import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, ".."))
ORIGINAL = os.path.join(RAIZ, "originales", "VSS9B-midground-w.original.png")
TEXTURA = os.path.join(RAIZ, "texturas", "caoba-referencia.png")
SALIDA = os.path.join(RAIZ, "vss-9b-wide", "VSS9B-midground-w.png")

W, H = 3840, 2160
ZONA_IZQ_X1 = 900      # pared izquierda: x < 900
ZONA_DER_X0 = 2940     # pared derecha:   x >= 2940
PANEL_SUP_Y = (200, 800)
PANEL_INF_Y = (950, 1390)
PISO_Y0 = 1335
GANANCIA_MADERA = 1.12
BRILLO_BARNIZ = 0.28
rng = np.random.default_rng(7)


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def luma(rgb):
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


# ---------------------------------------------------------------- textura de madera
def preparar_madera():
    """Textura grande de caoba: ampliada y con veta fina agregada para que no se vea blanda."""
    ref = np.array(Image.open(TEXTURA).convert("RGB")).astype(np.float32)
    k = 2.6
    up = cv2.resize(ref, None, fx=k, fy=k, interpolation=cv2.INTER_LANCZOS4)
    up = cv2.GaussianBlur(up, (0, 0), sigmaX=3.2, sigmaY=0.35)   # fibras continuas, no a trazos
    h, w = up.shape[:2]
    # veta fina alargada en el sentido de la fibra (horizontal): líneas largas y nítidas + bandas anchas
    def ruido_aniso(sx, sy):
        n = cv2.GaussianBlur(rng.standard_normal((h, w)).astype(np.float32), (0, 0), sigmaX=sx, sigmaY=sy)
        return n / (n.std() + 1e-6)
    fina = ruido_aniso(120, 0.55)
    media = ruido_aniso(260, 2.2)
    ancha = ruido_aniso(500, 9)
    mod = 1.0 + 0.085 * fina + 0.06 * media + 0.05 * ancha
    up *= mod[..., None]
    # un poco de nitidez
    desenfoque = cv2.GaussianBlur(up, (0, 0), 2.0)
    up = np.clip(up + 0.35 * (up - desenfoque), 0, 255)
    # la referencia es bastante oscura: se la sube para que se lea bajo las luces del estudio
    up = np.clip(up * GANANCIA_MADERA, 0, 255)
    return up


def tira(madera, y0, alto, ancho, espejo=False, x0=0):
    """Recorte rectangular de la textura (con vuelta si se sale) listo para proyectar."""
    h, w = madera.shape[:2]
    ys = (np.arange(alto) + y0) % (2 * h)
    ys = np.where(ys >= h, 2 * h - 1 - ys, ys)           # rebote vertical para no cortar
    xs = (np.arange(ancho) + x0) % (2 * w)
    xs = np.where(xs >= w, 2 * w - 1 - xs, xs)           # rebote horizontal
    t = madera[ys][:, xs]
    return t[:, ::-1] if espejo else t


# ---------------------------------------------------------------- geometría de paneles
def cuadrilatero(fuerte, lado, y_rango, margen=5):
    """Ajusta bordes superior/inferior (rectas) del panel azul y devuelve las 4 esquinas."""
    ys0, ys1 = y_rango
    if lado == "izq":
        xs = np.arange(0, ZONA_IZQ_X1)
    else:
        xs = np.arange(ZONA_DER_X0, W)
    sub = fuerte[ys0:ys1][:, xs]
    cols = np.where(sub.sum(axis=0) > 20)[0]
    cx, top, bot = [], [], []
    for c in cols:
        filas = np.where(sub[:, c])[0]
        cx.append(xs[c]); top.append(filas.min() + ys0); bot.append(filas.max() + ys0)
    cx, top, bot = np.array(cx), np.array(top), np.array(bot)
    pt = np.polyfit(cx, top, 1)
    pb = np.polyfit(cx, bot, 1)
    x0, x1 = cx.min(), cx.max()
    if lado == "izq":
        x0 = 0
        x1 = x1 + margen
    else:
        x0 = x0 - margen
        x1 = W - 1
    y = lambda p, x: np.polyval(p, x)
    return np.float32([[x0, y(pt, x0) - margen], [x1, y(pt, x1) - margen],
                       [x1, y(pb, x1) + margen], [x0, y(pb, x0) + margen]])


JUNTAS_X = {"izq": [289, 606], "der": [3234, 3551]}   # juntas verticales del panel original (px del lienzo)


def juntas_en_textura(lado, quad, M_inv):
    """Posiciones (en coordenadas de la textura) de las juntas verticales del panel."""
    pts = []
    for x in JUNTAS_X[lado]:
        y = (np.interp(x, [quad[0][0], quad[1][0]], [quad[0][1], quad[1][1]]) +
             np.interp(x, [quad[3][0], quad[2][0]], [quad[3][1], quad[2][1]])) / 2
        pts.append([[x, y]])
    u = cv2.perspectiveTransform(np.float32(pts), M_inv).reshape(-1, 2)[:, 0]
    return sorted(u.tolist())


def proyectar(textura, quad):
    th, tw = textura.shape[:2]
    src = np.float32([[0, 0], [tw, 0], [tw, th], [0, th]])
    M = cv2.getPerspectiveTransform(src, quad)
    capa = cv2.warpPerspective(textura, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
    cobertura = cv2.warpPerspective(np.ones((th, tw), np.float32), M, (W, H), flags=cv2.INTER_LINEAR)
    return capa, np.clip(cobertura, 0, 1)


def main():
    img = np.array(Image.open(ORIGINAL).convert("RGBA")).astype(np.float32)
    rgb, alfa = img[..., :3], img[..., 3]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    d = b - r                       # "azulez": ~200+ en los paneles, ~35 en el resplandor lavanda
    L = luma(rgb)

    xx = np.arange(W)[None, :]
    yy = np.arange(H)[:, None]
    lateral = (xx < ZONA_IZQ_X1) | (xx >= ZONA_DER_X0)
    lateral = lateral & np.ones((H, 1), bool)

    fuerte = (d > 120) & (alfa > 200) & lateral
    suave = smoothstep(45, 100, d) * (alfa > 200) * lateral

    madera = preparar_madera()
    capa_madera = np.zeros((H, W, 3), np.float32)
    cobertura = np.zeros((H, W), np.float32)

    paneles = [("izq", PANEL_SUP_Y, 0, False), ("izq", PANEL_INF_Y, 380, False),
               ("der", PANEL_SUP_Y, 760, True), ("der", PANEL_INF_Y, 1140, True)]
    for lado, yr, y0, esp in paneles:
        q = cuadrilatero(fuerte, lado, yr)
        ancho_q = np.hypot(*(q[1] - q[0]))
        alto_q = (np.hypot(*(q[3] - q[0])) + np.hypot(*(q[2] - q[1]))) / 2
        tw = int(ancho_q * 1.05)
        th = int(tw * alto_q / ancho_q)
        src = np.float32([[0, 0], [tw, 0], [tw, th], [0, th]])
        M_inv = np.linalg.inv(cv2.getPerspectiveTransform(src, q))
        juntas = juntas_en_textura(lado, q, M_inv)
        cortes = [0] + [int(j) for j in juntas if 60 < j < tw - 60] + [tw]
        textura = np.zeros((th, tw, 3), np.float32)
        for k in range(len(cortes) - 1):          # cada seccion = una tabla distinta
            tabla = tira(madera, y0 + 190 * k, th, tw, espejo=(esp ^ (k % 2 == 1)), x0=220 * k)
            textura[:, cortes[k]:cortes[k + 1]] = tabla[:, cortes[k]:cortes[k + 1]]
        print("   juntas (u):", [int(j) for j in juntas])
        capa, cob = proyectar(textura, q)
        capa_madera = np.where(cob[..., None] > cobertura[..., None], capa, capa_madera)
        cobertura = np.maximum(cobertura, cob)
        print(lado, "panel", yr, "quad", q.round(0).tolist())

    # ---- 1) paneles: madera sombreada con la luz y las juntas del panel original
    en_panel = (suave > 0) & (yy < PISO_Y0) & (cobertura > 0.01)
    mediana = float(np.median(L[(suave > 0.9) & (yy < PISO_Y0)]))
    factor = np.clip(L / mediana, 0.25, 2.2) ** 0.85
    madera_lit = capa_madera * factor[..., None]
    brillo = np.clip(factor - 1.0, 0, 1.0)[..., None]                 # reflejos de focos sobre barniz
    madera_lit = madera_lit + brillo * np.float32([255, 232, 205]) * BRILLO_BARNIZ
    madera_lit = np.clip(madera_lit, 0, 255)
    a_panel = (suave * np.clip(cobertura * 3, 0, 1) * (yy < PISO_Y0))[..., None]
    salida = rgb * (1 - a_panel) + madera_lit * a_panel

    # ---- 2) piso: el reflejo azul difuso pasa a caoba (mismo desenfoque y misma luz)
    mc = np.array(Image.open(TEXTURA).convert("RGB")).astype(np.float32).reshape(-1, 3).mean(axis=0)
    tinte = mc / luma(mc)                                              # color caoba a luma 1
    neon_tarima = (yy >= 1770) & (yy <= 1870)                          # líneas de neón de la tarima: siguen azules
    lateral_piso = (xx < ZONA_IZQ_X1 + 45) | (xx >= ZONA_DER_X0 - 45)   # el reflejo se extiende un poco más que la pared
    piso = smoothstep(8, 45, d) * (alfa > 200) * lateral_piso * (yy >= PISO_Y0) * (~neon_tarima)
    l_rep = np.clip(L * 1.1 + 2, 0, 255)                               # el azul tiene poca luma: se compensa
    tinte_piso = tinte * np.float32([0.93, 0.95, 1.0])                  # reflejo algo más profundo que la madera directa
    refl = np.clip(l_rep[..., None] * tinte_piso[None, None, :], 0, 255)
    a_piso = piso[..., None]
    salida = salida * (1 - a_piso) + refl * a_piso

    # ---- 3) resplandor lavanda sobre paneles blancos -> blanco cálido
    libre = (1 - np.clip(a_panel[..., 0] + piso, 0, 1)) * lateral * (alfa > 200) * (yy < PISO_Y0)
    mx, mn = salida.max(axis=-1), salida.min(axis=-1)
    sat = (mx - mn) / np.maximum(mx, 1)
    azulado = (salida[..., 2] > salida[..., 0] + 6)
    k_neutro = np.clip(sat * 6, 0, 1) * azulado * libre              # lavanda tenue -> blanco cálido
    Ls = luma(salida)
    blanco_calido = Ls[..., None] * np.float32([1.02, 1.0, 0.95])
    salida = salida * (1 - k_neutro[..., None]) + blanco_calido * k_neutro[..., None]
    k_halo = np.clip((d - 40) / 60, 0, 1) * (1 - np.clip(a_panel[..., 0] + piso, 0, 1)) * lateral * (alfa > 200) * (yy < PISO_Y0)
    halo = np.clip(Ls * 1.6, 0, 255)[..., None] * tinte[None, None, :]    # halo violeta junto al panel -> reflejo cálido
    salida = salida * (1 - k_halo[..., None]) + halo * k_halo[..., None]
    salida = np.clip(salida, 0, 255)

    out = np.dstack([salida, alfa]).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(SALIDA, optimize=True)
    print("escrito", SALIDA)


if __name__ == "__main__":
    main()
