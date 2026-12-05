#!/usr/bin/env python3
"""Quita los dos sillones del estudio y deja la plancha limpia, recortada a 16:9.

Lee   ../originales/estudio-broadcast-original.avif   (foto 1500x1000)
Escribe ../estudio-broadcast/estudio-limpio-w.png     (1920x1080: la foto recortada a 16:9 y escalada)
        ../originales/estudio-sin-sillones-foto.png   (1500x1000, sin recorte; para el render)

Método (no es "relleno automático"; es reconstrucción por capas):
  - pared: se clona el mismo panel (ondulado a la derecha, gabinete iluminado al centro)
  - piso: el brillo azul se interpola (baja frecuencia) y la veta de las tablas se clona
    de la misma altura (alta frecuencia), así se conserva la perspectiva de las tablas
  - el poste del panel luminoso se prolonga hasta el piso

Uso:  python3 -I limpiar_estudio.py
"""
import os

import cv2
import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, ".."))
FOTO = os.path.join(RAIZ, "originales", "estudio-broadcast-original.avif")
SAL_FOTO = os.path.join(RAIZ, "originales", "estudio-sin-sillones-foto.png")
SAL_PLANCHA = os.path.join(RAIZ, "estudio-broadcast", "estudio-limpio-w.png")

# recorte 16:9 de la foto (1500x1000 -> 1500x844) y escala a 1920x1080
RECORTE_Y0 = 130
CANVAS_W, CANVAS_H = 1920, 1080


def poli(pts, ox=440, oy=540, s=1.5):
    """Puntos medidos sobre un recorte ampliado 1,5x que empieza en (440,540)."""
    return np.array([[ox + x / s, oy + y / s] for x, y in pts], np.int32)


def mascara_sillones(shape):
    love = poli([(100, 190), (120, 150), (160, 85), (200, 74), (370, 74), (380, 76), (570, 82), (588, 108), (614, 168),
                 (618, 260), (614, 302), (597, 344), (592, 352), (587, 398), (572, 398), (571, 350), (365, 346),
                 (147, 346), (140, 396), (126, 396), (123, 346), (110, 302), (101, 250)])
    love_sombra = poli([(120, 340), (150, 375), (560, 385), (600, 350), (590, 340)])
    arm = poli([(792, 203), (900, 188), (958, 168), (984, 133), (1050, 120), (1140, 126), (1202, 150), (1228, 205),
                (1230, 250), (1224, 382), (1203, 442), (1172, 458), (1167, 517), (1150, 517), (1146, 472), (1020, 470),
                (905, 472), (902, 537), (876, 537), (874, 470), (800, 442), (793, 402), (768, 352), (760, 300),
                (760, 270), (796, 260)])
    arm_sombra = poli([(780, 440), (900, 520), (1180, 525), (1210, 470), (1200, 440)])
    # sombras suaves de los sillones sobre el piso (medidas en la foto sin recorte)
    sombra_love = np.array([(480, 742), (890, 742), (915, 800), (900, 852), (500, 852), (475, 800)], np.int32)
    sombra_arm = np.array([(900, 770), (1290, 716), (1305, 880), (1290, 975), (1000, 985), (900, 905)], np.int32)
    m = np.zeros(shape[:2], np.uint8)
    for p in (love, love_sombra, arm, arm_sombra, sombra_love, sombra_arm):
        cv2.fillPoly(m, [p], 255)
    return cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))


def base_pared(x):
    """Y donde la pared toca el piso (aproximado) en cada columna."""
    x = np.asarray(x, float)
    return np.interp(x, [0, 548, 760, 830, 1000, 1257, 1500], [733, 733, 733, 684, 684, 722, 750])


def main():
    foto = np.array(Image.open(FOTO).convert("RGB"))
    h, w = foto.shape[:2]
    mask = mascara_sillones(foto.shape)
    yy, xx = np.mgrid[0:h, 0:w]
    es_piso = mask > 0
    es_piso = es_piso & (yy >= base_pared(xx))
    es_pared = (mask > 0) & ~es_piso
    # franja de piso visible bajo el escritorio: se sintetiza entera para que no queden costuras con las sombras
    banda = (yy >= 790) & (xx >= 440) & (xx <= 1340)
    es_piso_total = es_piso | banda

    out = foto.copy()

    # ---- 1) pared: a la derecha del poste se clona el panel ondulado (misma fila => misma perspectiva);
    #      detrás del futuro escritorio (x < 1190) basta un relleno suave
    # pared detrás del sillón de la derecha (x 945-1262): se repite en espejo, en la misma fila, la tira limpia de
    # panel ondulado que queda a la izquierda (x 960-1020, y 620-665) y se funde el color hacia el panel de la derecha
    der = es_pared & (xx >= 945)
    X0, X1 = 996, 1038
    Y0, Y1 = 628, 665
    ys, xs = np.where(der)
    per = 2 * (X1 - X0)
    kx = (xs - X0) % per
    sx = X0 + np.where(kx < (X1 - X0), kx, per - 1 - kx)
    dy = ys - Y0
    hb = Y1 - Y0
    ky = np.where(dy < 0, 0, dy) % (2 * hb)
    sy = np.where(dy < hb, np.maximum(ys, Y0), Y0 + np.where(ky < hb, ky, 2 * hb - 1 - ky))
    tile = foto[sy, sx].astype(np.float32)
    # rampa de color: de la tira gris a la tonalidad del panel derecho (x 1262-1300) en esa misma fila
    sm = lambda v: cv2.GaussianBlur(v.astype(np.float32), (0, 0), sigmaX=0.1, sigmaY=4)
    fila_der = sm(np.mean(foto[:, 1270:1300].astype(np.float32), axis=1))
    fila_src = sm(np.mean(foto[:, X0:X1].astype(np.float32), axis=1))
    sy_c = np.clip(ys, 0, h - 1)
    t = np.clip((xs - 1038) / (1262 - 1038), 0, 1)
    t = (t * t * (3 - 2 * t))[:, None]
    tile = tile + t * (fila_der[sy_c] - fila_src[np.clip(sy, 0, h - 1)])
    out[ys, xs] = np.clip(tile, 0, 255).astype(np.uint8)
    bl = cv2.GaussianBlur(out, (0, 0), sigmaX=2, sigmaY=0.1)
    out[der] = bl[der]
    pared_suave = es_pared & (xx < 945)
    if pared_suave.any():
        g = 2
        peq = cv2.resize(out, (w // g, h // g), interpolation=cv2.INTER_AREA)
        desconocido = (mask > 0) & ~(es_pared & (xx >= 945))          # todo lo que aún tiene sillón es 'desconocido'
        mp = cv2.resize(desconocido.astype(np.uint8) * 255, (w // g, h // g), interpolation=cv2.INTER_NEAREST)
        mp = cv2.dilate(mp, np.ones((3, 3), np.uint8))
        rel = cv2.inpaint(peq, mp, 5, cv2.INPAINT_TELEA)
        up = cv2.resize(rel, (w, h), interpolation=cv2.INTER_CUBIC)
        out[pared_suave] = up[pared_suave]

    # ---- 2) piso: baja frecuencia = degradado entre el piso limpio de la izquierda (cálido) y el de la
    #      derecha (con el brillo azul del panel), fila por fila; alta frecuencia = veta de las tablas clonada
    #      de la misma altura (así se conserva la perspectiva de las tablas)
    suave_y = lambda v: cv2.GaussianBlur(v.astype(np.float32), (0, 0), sigmaX=0.1, sigmaY=5)
    izq_fila = suave_y(np.median(foto[:, 60:430].astype(np.float32), axis=1))      # (h, 3)
    der_fila = suave_y(np.median(foto[:, 1340:1400].astype(np.float32), axis=1))
    ys, xs = np.where(es_piso_total)
    t = np.clip((xs - 480) / (1330 - 480), 0, 1)
    t = t * t * (3 - 2 * t)
    bajo_px = (1 - t)[:, None] * izq_fila[ys] + t[:, None] * der_fila[ys]
    alta = foto.astype(np.float32) - cv2.GaussianBlur(foto.astype(np.float32), (0, 0), 7)
    fx = 40 + np.abs(((xs - 440) % 700) - 350) * (380 / 350.0) % 380              # tira limpia del piso (x 40..420)
    fx = np.clip(fx.astype(int), 20, 430)
    nuevo_px = bajo_px + alta[ys, fx]
    out[ys, xs] = np.clip(nuevo_px, 0, 255).astype(np.uint8)

    # ---- 3) costuras: plumado ancho en el piso (se funde con el piso real) y corto en la pared
    k_piso = np.clip(cv2.GaussianBlur(es_piso_total.astype(np.float32), (0, 0), 28) * 1.25, 0, 1)
    k_pared = np.clip(cv2.GaussianBlur(es_pared.astype(np.float32), (0, 0), 5) * 1.2, 0, 1)
    k = np.maximum(k_piso, k_pared)[..., None]
    final = foto.astype(np.float32) * (1 - k) + out.astype(np.float32) * k
    final = np.clip(final, 0, 255).astype(np.uint8)

    # el panel luminoso no lleva pie: se borra el poste azul que lo sostenía (x 1226-1248, desde el borde inferior
    # del marco hasta la base de la pared) clonando el panel ondulado real que queda justo a la derecha, para que
    # la pantalla parezca amurada a la pared
    X_A, X_B, Y_A, Y_B, DESP = 1226, 1262, 590, 726, 40      # el origen (x >= 1266) es siempre panel limpio
    xs_ = np.arange(X_A, X_B)
    peso = np.minimum(np.clip((xs_ - X_A) / 12.0, 0, 1), np.clip((X_B - xs_) / 14.0, 0, 1))[None, :, None]
    clon = foto[Y_A:Y_B, X_A + DESP:X_B + DESP].astype(np.float32)
    actual = final[Y_A:Y_B, X_A:X_B].astype(np.float32)
    # tono: se iguala por fila con lo que hay a la izquierda y el ajuste se desvanece hacia el panel real
    izq = final[Y_A:Y_B, X_A - 12:X_A].astype(np.float32).mean(axis=1)               # (filas, 3)
    cl0 = clon[:, :12].mean(axis=1)
    izq = cv2.GaussianBlur(izq, (0, 0), sigmaX=0.1, sigmaY=4)
    cl0 = cv2.GaussianBlur(cl0, (0, 0), sigmaX=0.1, sigmaY=4)
    fade = np.clip(1 - (xs_ - X_A) / float(X_B - X_A), 0, 1)[None, :, None]
    clon = clon + (izq - cl0)[:, None, :] * fade
    final[Y_A:Y_B, X_A:X_B] = np.clip(actual * (1 - peso) + clon * peso, 0, 255).astype(np.uint8)

    os.makedirs(os.path.dirname(SAL_PLANCHA), exist_ok=True)
    Image.fromarray(final).save(SAL_FOTO)
    recorte = final[RECORTE_Y0:RECORTE_Y0 + 844, 0:1500]
    Image.fromarray(recorte).resize((CANVAS_W, CANVAS_H), Image.LANCZOS).save(SAL_PLANCHA)
    print("escrito", SAL_FOTO)
    print("escrito", SAL_PLANCHA)


if __name__ == "__main__":
    main()
