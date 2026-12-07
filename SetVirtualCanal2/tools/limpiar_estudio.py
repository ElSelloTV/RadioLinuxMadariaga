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


# ---------------------------------------------------------------------------------------------------------------
# zona derecha (detrás/al lado del escritorio): panel ondulado proyectado, piso y cable
# ---------------------------------------------------------------------------------------------------------------
BASE_X = [1085, 1233, 1293, 1403]
BASE_Y = [697, 716, 727, 749]          # línea donde el panel ondulado toca el piso (curva de la pared)
XL_PARED, XM_PARED, XR_PANEL = 1085, 1272, 1398
Y_TOP_PARED = 617
CABLE_Y0, CABLE_X0, CABLE_PEND = 758.0, 1300.0, 0.2    # centro del cable real y pendiente


def base_pared_real(x):
    return np.interp(x, BASE_X, BASE_Y)


def suave(a, sig):
    return cv2.GaussianBlur(a.astype(np.float32), (0, 0), sigmaX=0.1, sigmaY=sig)


def reconstruir_zona_derecha(final, foto):
    h, w = foto.shape[:2]
    F = foto.astype(np.float32)
    out = final.astype(np.float32).copy()

    # ---- A) pared: el panel ondulado real (x >= XM) se proyecta hacia la izquierda reflejado, alineado con la
    #      línea de base de la pared (así las ondas siguen la misma curvatura); el tono (baja frecuencia) sale de
    #      la fila correspondiente del panel real con una rampa hacia el tono más gris de la pared de la izquierda
    xs = np.arange(XL_PARED, XM_PARED + 1)
    ys = np.arange(Y_TOP_PARED, 738)
    gx, gy = np.meshgrid(xs.astype(np.float32), ys.astype(np.float32))
    base_t = base_pared_real(gx)
    xsrc = np.where(gx < XM_PARED, 2 * XM_PARED - gx, gx)
    xsrc = np.where(xsrc > XR_PANEL, 2 * XR_PANEL - xsrc, xsrc)
    ysrc = base_pared_real(xsrc) - (base_t - gy)
    ysrc = np.where(ysrc < 626, 626 + (626 - ysrc), ysrc)
    ysrc = np.minimum(ysrc, base_pared_real(xsrc) - 0.5)
    S = cv2.remap(F, xsrc.astype(np.float32), ysrc.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    hf = S - cv2.GaussianBlur(S, (0, 0), 5)

    P = suave(F[:, 1276:1304].mean(axis=1), 3)                       # perfil de tono por fila del panel real
    P = np.where(np.arange(h)[:, None] > 722, P[722][None, :], P)
    tono_izq = F[628:665, 996:1038].mean(axis=(0, 1))
    delta = tono_izq - P[628:665].mean(axis=0)
    wx = np.clip((XM_PARED - gx) / (XM_PARED - 1040.0), 0, 1)
    wx = wx * wx * (3 - 2 * wx)
    lf = P[ys.astype(int)][:, None, :] + wx[..., None] * delta[None, None, :]
    # empalme de tono con el panel real en el borde derecho
    borde = suave(cv2.GaussianBlur(F, (0, 0), 4)[:, 1284, :], 3)
    corr = (borde[ys.astype(int)] - P[ys.astype(int)])[:, None, :]
    wc = np.clip((gx - (XM_PARED - 45)) / 45.0, 0, 1)[..., None]
    lf = lf + corr * wc
    pared = np.clip(lf + hf, 0, 255)

    alfa = np.clip((gy - Y_TOP_PARED) / 6.0, 0, 1) * np.clip(base_t + 0.6 - gy, 0, 1)
    alfa = alfa[..., None]
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    out[y0:y1, x0:x1] = out[y0:y1, x0:x1] * (1 - alfa) + pared * alfa

    # franja baja (y >= 698) entre x 1262 y 1316: los píxeles originales son restos del sillón; se proyecta espejado
    # respecto de x = 1316 (panel limpio) con la misma alineación a la base
    XM2 = 1316
    xs3 = np.arange(1262, XM2 + 1)
    ys3 = np.arange(694, 738)
    gx3, gy3 = np.meshgrid(xs3.astype(np.float32), ys3.astype(np.float32))
    base3 = base_pared_real(gx3)
    xsrc3 = 2 * XM2 - gx3
    ysrc3 = np.minimum(base_pared_real(xsrc3) - (base3 - gy3), base_pared_real(xsrc3) - 0.5)
    S3 = cv2.remap(F, xsrc3.astype(np.float32), ysrc3.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    hf3 = S3 - cv2.GaussianBlur(S3, (0, 0), 5)
    lf3 = cv2.GaussianBlur(F, (0, 0), 5)[ysrc3.astype(int).clip(0, h - 1), np.clip(xsrc3, 0, w - 1).astype(int)]
    # el tono sale del propio panel real a la misma altura (x=1322 cerca del borde) para que empalme
    ref_lf = suave(cv2.GaussianBlur(F, (0, 0), 4)[:, 1326, :], 3)[ys3.astype(int)][:, None, :]
    pared3 = np.clip(ref_lf + hf3 + 0 * lf3, 0, 255)
    a3 = (np.clip((gx3 - 1262) / 18.0, 0, 1) * np.clip((gy3 - 696) / 6.0, 0, 1) * np.clip(base3 + 0.6 - gy3, 0, 1))[..., None]
    out[694:738, 1262:XM2 + 1] = out[694:738, 1262:XM2 + 1] * (1 - a3) + pared3 * a3

    # ---- B) piso bajo la pared: mismo método que el resto (degradado fila a fila + veta clonada), con la referencia
    #      de la derecha tomada justo donde el piso real vuelve a verse (x 1320-1345), sin cable, para que no haya costura
    med = cv2.medianBlur(foto, 15).astype(np.float32)
    izq_fila = suave(np.median(F[:, 60:430], axis=1), 5)
    der_fila = suave(np.median(med[:, 1322:1346], axis=1), 5)
    alta = F - cv2.GaussianBlur(F, (0, 0), 7)
    fx0, fx1 = 1085, 1345
    fy1 = 812
    xs2 = np.arange(fx0, fx1)
    ys2 = np.arange(690, fy1)
    gx2, gy2 = np.meshgrid(xs2, ys2)
    b2 = base_pared_real(gx2.astype(np.float32))
    d = (gy2 - b2).astype(np.float32)                                  # distancia bajo la base de la pared
    t = np.clip((gx2 - 480) / (1330.0 - 480), 0, 1)
    t = (t * t * (3 - 2 * t))
    # (1) degradado fila a fila de siempre (válido a cierta distancia de la pared)
    bajo = (1 - t[..., None]) * izq_fila[gy2] + t[..., None] * der_fila[gy2]
    # (2) cerca de la pared se toma el piso real de la derecha a la misma distancia de SU base (x 1316-1346), y se
    #     le aplica el calentamiento hacia la izquierda; así no se hereda el color de las paredes blancas
    dd = np.arange(0, 90)
    perfil = np.zeros((len(dd), 3), np.float32)
    for xr in range(1316, 1347, 3):
        yb = int(round(float(base_pared_real(xr))))
        perfil += med[yb + dd, xr]
    perfil /= len(range(1316, 1347, 3))
    perfil = suave(perfil, 3)
    ratio = izq_fila[812] / np.maximum(der_fila[812], 1)
    cerca = np.stack([np.interp(d, dd, perfil[:, c]) for c in range(3)], -1)
    cerca = cerca * ((1 - t[..., None]) * ratio[None, None, :] + t[..., None])
    m = np.clip((d - 38) / 34.0, 0, 1)
    m = (m * m * (3 - 2 * m))[..., None]
    bajo = cerca * (1 - m) + bajo * m
    # veta: de la zona limpia del piso (y 800-860) de la izquierda, no de la altura de la pared
    ysrc_hf = 800 + np.abs(((gy2 - 690) % 120) - 60)
    fx = np.clip((40 + np.abs(((gx2 - 440) % 700) - 350) * (380 / 350.0) % 380).astype(int), 20, 430)
    nuevo = np.clip(bajo + alta[ysrc_hf, fx], 0, 255)
    w_top = np.clip((gy2 - b2) / 2.0, 0, 1)                           # desde la base de la pared hacia abajo
    w_der = np.clip((1342 - gx2) / 40.0, 0, 1)                         # se funde con el piso real a la derecha
    w_bot = np.clip((fy1 - 8 - gy2) / 22.0, 0, 1)                      # y con el piso ya sintetizado abajo
    wf = (w_top * w_der * w_bot)[..., None]
    out[690:fy1, fx0:fx1] = out[690:fy1, fx0:fx1] * (1 - wf) + nuevo * wf
    # sombra de contacto suave bajo la pared
    sombra = np.clip(1 - (gy2 - b2) / 7.0, 0, 1) * (gy2 >= b2) * w_der * 0.16
    out[690:fy1, fx0:fx1] *= (1 - sombra[..., None])

    # ---- C) cable negro: continúa por el piso hasta perderse detrás del escritorio
    SS = 4
    cx = np.arange(fx0, 1352)
    capa = np.zeros((len(range(690, 790)) * SS, len(cx) * SS), np.float32)
    yy_s = (np.arange(capa.shape[0]) + 0.5) / SS + 690
    for i, x in enumerate(cx):
        yc = CABLE_Y0 + CABLE_PEND * (x - CABLE_X0) if x >= 1100 else CABLE_Y0 + CABLE_PEND * (1100 - CABLE_X0)
        # leve curvatura: más tendido hacia la izquierda
        yc -= 0.00035 * (CABLE_X0 - x) ** 2 / 10.0 if x < CABLE_X0 else 0
        th = 4.4 * (0.62 + 0.38 * np.clip((x - 1095) / 215.0, 0, 1))
        capa[:, i * SS:(i + 1) * SS] = np.clip(th / 2 + 0.5 / SS - np.abs(yy_s - yc), 0, 1)[:, None] * 1.0
    cab = cv2.resize(capa, (len(cx), capa.shape[0] // SS), interpolation=cv2.INTER_AREA)
    cab = np.clip(cab * 1.15, 0, 1)
    a_der = np.clip((1344 - cx) / 30.0, 0, 1)[None, :]                  # a la derecha manda el cable real
    cab = (cab * a_der)[..., None]
    color = np.array([10, 2, 16], np.float32)
    reg = out[690:790, fx0:fx0 + len(cx)]
    out[690:790, fx0:fx0 + len(cx)] = reg * (1 - cab) + color * cab
    return np.clip(out, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------------------------------------------
# logo del canal, "ploteado" (vinilo) por detrás del vidrio esmerilado derecho (el más cercano a la pantalla 1)
# ---------------------------------------------------------------------------------------------------------------
LOGO = os.path.join(RAIZ, "originales", "logo-sello-tv.png")
LOGO_CENTRO = (1101.5, 456.0)       # centro sobre el lienzo 1920x1080 (panel esmerilado derecho: x 1022-1181, y 338-573)
LOGO_ALTO = 150                     # px del lienzo


def poner_logo(plancha):
    """plancha: ndarray RGB uint8 1920x1080. Devuelve la plancha con el logo detrás del vidrio."""
    if not os.path.exists(LOGO):
        return plancha
    logo = Image.open(LOGO).convert("RGBA")
    ancho = round(logo.width * LOGO_ALTO / logo.height)
    logo = logo.resize((ancho, LOGO_ALTO), Image.LANCZOS)
    m = np.zeros(plancha.shape[:2], np.float32)
    x0 = int(round(LOGO_CENTRO[0] - ancho / 2))
    y0 = int(round(LOGO_CENTRO[1] - LOGO_ALTO / 2))
    m[y0:y0 + LOGO_ALTO, x0:x0 + ancho] = np.array(logo)[..., 3].astype(np.float32) / 255
    bg = plancha.astype(np.float32)
    lum = bg.mean(axis=2)
    lf = cv2.GaussianBlur(lum, (0, 0), 9)                          # la luz que cae sobre ese tramo de vidrio
    # el vinilo es blanco mate: lo que se ve de él depende de cuánta luz recibe por detrás/adelante
    nivel = np.clip(0.34 + 1.05 * (lf / 255.0), 0, 1.0)
    vinilo = np.array([214, 216, 224], np.float32)[None, None, :] * nivel[..., None]
    # el vidrio esmerilado difumina el borde: ligero desenfoque + un halo muy tenue
    msuave = cv2.GaussianBlur(m, (0, 0), 0.9)
    halo = cv2.GaussianBlur(m, (0, 0), 4.0) * 0.10
    k = np.clip(msuave * 0.80, 0, 1)[..., None]
    out = bg * (1 - k) + vinilo * k
    out = out + (np.array([200, 205, 220], np.float32)[None, None, :] - out) * halo[..., None] * 0.6
    # el grano del esmerilado se sigue viendo a través del vinilo
    hf = bg - cv2.GaussianBlur(bg, (0, 0), 2.5)
    out = out + hf * (k * 0.7)
    return np.clip(out, 0, 255).astype(np.uint8)



# ---------------------------------------------------------------------------------------------------------------
# televisor de la pantalla 1: reemplaza el marco luminoso blanco/azul por un bisel fino de grafito
# ---------------------------------------------------------------------------------------------------------------
def _mascara_poligono(q, H, W, SS=4):
    m = np.zeros((H * SS, W * SS), np.uint8)
    cv2.fillConvexPoly(m, np.round(np.array(q, np.float64) * SS).astype(np.int32), 255)
    return cv2.resize(m, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def poner_tv(plancha):
    """Cubre el marco luminoso original con un bisel fino y deja el vidrio apagado (la entrada de vMix va encima)."""
    import sys
    sys.path.insert(0, AQUI)
    import geometria_pantalla as gp
    H, W = plancha.shape[:2]
    bg = plancha.astype(np.float32)
    ext = gp.outer_quad()
    Mo = _mascara_poligono(ext, H, W)
    Mi = _mascara_poligono(gp.inner_quad(), H, W)

    # sombra de contacto suave sobre la pared (el televisor está separado unos centímetros): abajo y a la derecha
    desp = [(x + 3.0, y + 7.0) for x, y in ext]
    Msh = cv2.GaussianBlur(_mascara_poligono(desp, H, W), (0, 0), 5.5)
    bg = bg * (1 - 0.32 * Msh * (1 - Mo))[..., None]

    # bisel: grafito con degradado vertical muy leve
    ys = np.arange(H, dtype=np.float32)[:, None]
    t = np.clip((ys - 255) / (630 - 255), 0, 1)
    c_alto = np.array([47, 50, 58], np.float32)
    c_bajo = np.array([23, 25, 30], np.float32)
    bisel = (c_alto[None, None, :] * (1 - t[..., None]) + c_bajo[None, None, :] * t[..., None])
    bisel = np.broadcast_to(bisel, (H, W, 3)).copy()
    rng = np.random.default_rng(3)
    bisel += rng.normal(0, 1.2, (H, W, 1)).astype(np.float32)          # grano fino del metal cepillado
    out = bg * (1 - Mo[..., None]) + bisel * Mo[..., None]

    # filos: arriba e izquierda captan luz, abajo y derecha quedan en sombra
    def banda(d):
        return np.clip(Mo - _mascara_poligono(gp.offset_quad(ext, d), H, W), 0, 1)
    alto = banda((1.4, 0, 0, 0))
    izq = banda((0, 0, 0, 1.2))
    bajo = banda((0, 0, 1.3, 0))
    der = banda((0, 1.3, 0, 0))
    out = out + (np.array([150, 156, 170], np.float32) - out) * (alto * 0.55)[..., None]
    out = out + (np.array([120, 126, 140], np.float32) - out) * (izq * 0.30)[..., None]
    out = out * (1 - 0.55 * np.maximum(bajo, der))[..., None]

    # vidrio apagado (negro azulado) y labio oscuro del bisel alrededor
    vidrio = np.array([7, 8, 12], np.float32)
    labio = np.clip(_mascara_poligono(gp.offset_quad(gp.inner_quad(), (-1.6,) * 4), H, W) - Mi, 0, 1)
    out = out * (1 - Mi[..., None]) + vidrio * Mi[..., None]
    out = out * (1 - 0.85 * labio)[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)



# ---------------------------------------------------------------------------------------------------------------
# repisa blanca (con su línea azul) y pilar iluminado sobre el borde del escritorio: estaban detrás del sofá
# ---------------------------------------------------------------------------------------------------------------
REP_Y0, REP_Y1 = 584, 612          # filas de la foto a reconstruir (el escritorio tapa de ~603 hacia abajo)
REP_X_IZQ, REP_X_PILAR_FIN, REP_X_FIN = 538, 663, 858   # tramo izquierdo/pilar (vertical) y tramo de repisa (clon)
REP_FUENTE = (860, 942)            # tira limpia de la repisa a la derecha del sofá


def reconstruir_repisa(final, foto):
    out = final.astype(np.float32)
    F = foto.astype(np.float32)
    ys = np.arange(REP_Y0, REP_Y1)
    # (1) pilar y panel de la izquierda: se prolongan en vertical desde las filas limpias de arriba
    ref = F[REP_Y0 - 6:REP_Y0 - 1, REP_X_IZQ:REP_X_PILAR_FIN].mean(axis=0)               # (ancho, 3)
    prev = F[REP_Y0 - 22:REP_Y0 - 17, REP_X_IZQ:REP_X_PILAR_FIN].mean(axis=0)
    ref = cv2.GaussianBlur(ref[None], (0, 0), sigmaX=0.5, sigmaY=0.1)[0]
    prev = cv2.GaussianBlur(prev[None], (0, 0), sigmaX=0.5, sigmaY=0.1)[0]
    pend = np.clip((ref - prev) / 16.0, -1.5, 1.5)                                       # tendencia vertical por fila
    ext = ref[None] + pend[None] * np.minimum(ys - (REP_Y0 - 3), 10)[:, None, None]
    wy = np.clip((ys - REP_Y0) / 12.0, 0, 1)[:, None, None]
    out[REP_Y0:REP_Y1, REP_X_IZQ:REP_X_PILAR_FIN] = (out[REP_Y0:REP_Y1, REP_X_IZQ:REP_X_PILAR_FIN] * (1 - wy) + ext * wy)
    # (2) repisa: clon espejado, fila por fila, de la tira limpia de la derecha
    xs = np.arange(REP_X_PILAR_FIN, REP_X_FIN)
    a, b = REP_FUENTE
    per = 2 * (b - a)
    k = (xs - REP_X_PILAR_FIN) % per
    sx = a + np.where(k < (b - a), k, per - 1 - k)
    clon = F[REP_Y0:REP_Y1][:, sx]                                    # (filas, ancho, 3)
    wy2 = np.clip((ys - REP_Y0 - 2) / 8.0, 0, 1)[:, None, None]
    wx = np.clip((xs - REP_X_PILAR_FIN) / 3.0, 0, 1)[None, :, None]
    sl = out[REP_Y0:REP_Y1, REP_X_PILAR_FIN:REP_X_FIN]
    out[REP_Y0:REP_Y1, REP_X_PILAR_FIN:REP_X_FIN] = sl * (1 - wy2 * wx) + clon * (wy2 * wx)
    return np.clip(out, 0, 255).astype(np.uint8)



def plancha_sin_tv(plancha):
    """Misma plancha pero con el televisor liso (sin marco ni imagen) y sin logo: es la que se manda a escalar."""
    import sys
    sys.path.insert(0, AQUI)
    import geometria_pantalla as gp
    H, W = plancha.shape[:2]
    m = _mascara_poligono(gp.offset_quad(gp.OUTER, (-5.0,) * 4), H, W)[..., None]
    return np.clip(plancha.astype(np.float32) * (1 - m) + np.array([30, 32, 38], np.float32) * m, 0, 255).astype(np.uint8)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--escalado", help="plancha ya escalada (PNG) que reemplaza al fondo ampliado; el televisor y el logo se vuelven a pintar encima")
    args = ap.parse_args()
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

    final = reconstruir_zona_derecha(final, foto)
    final = reconstruir_repisa(final, foto)

    os.makedirs(os.path.dirname(SAL_PLANCHA), exist_ok=True)
    Image.fromarray(final).save(SAL_FOTO)
    recorte = final[RECORTE_Y0:RECORTE_Y0 + 844, 0:1500]
    plancha = np.array(Image.fromarray(recorte).resize((CANVAS_W, CANVAS_H), Image.LANCZOS))
    base = plancha_sin_tv(plancha)
    ruta_base = os.path.join(RAIZ, "para-escalar", "estudio-base-1920x1080.png")
    os.makedirs(os.path.dirname(ruta_base), exist_ok=True)
    Image.fromarray(base).save(ruta_base, optimize=True)
    print("escrito", ruta_base)
    if args.escalado:
        plancha = np.array(Image.open(args.escalado).convert("RGB").resize((CANVAS_W, CANVAS_H), Image.LANCZOS))
        print("usando fondo escalado:", args.escalado)
    plancha = poner_tv(plancha)
    plancha = poner_logo(plancha)
    Image.fromarray(plancha).save(SAL_PLANCHA)
    print("escrito", SAL_FOTO)
    print("escrito", SAL_PLANCHA)


if __name__ == "__main__":
    main()
