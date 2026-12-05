#!/usr/bin/env python3
"""Convierte el escritorio del set VSS 9B WIDE a madera (roble claro + caoba oscura).

Lee   ../originales/VSS9B-desk-w.original.png          (escritorio original)
      ../originales/VSS9B-screen3-surround-w.original.png (marco original de la pantalla 3)
      ../texturas/caoba-referencia.png                 (veta real de caoba)
      ../texturas/roble-referencia.webp                (SOLO para tomar el color del roble;
                                                         la imagen trae marca de agua, no se usa su veta)
Escribe ../vss-9b-wide/VSS9B-desk-w.png
        ../vss-9b-wide/VSS9B-screen3-surround-w.png     (televisor embutido)

Se re-textura sobre el render original (en vez de redibujar) para conservar la perspectiva,
las sombras y los reflejos:
  tapa y frente curvo -> roble claro      estructura de las alas y zócalo -> caoba oscura
  neón azul           -> listón de roble embutido (sin luz)
  reflejos azules del piso -> reflejo cálido tenue

Uso:  python3 -I generar_escritorio_madera.py
Requiere numpy, scipy, Pillow y opencv-python-headless.
"""
import os

import cv2
import numpy as np
from PIL import Image
from scipy.signal import medfilt

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, ".."))
DESK_ORIG = os.path.join(RAIZ, "originales", "VSS9B-desk-w.original.png")
SURR_ORIG = os.path.join(RAIZ, "originales", "VSS9B-screen3-surround-w.original.png")
CAOBA_REF = os.path.join(RAIZ, "texturas", "caoba-referencia.png")
ROBLE_REF = os.path.join(RAIZ, "texturas", "roble-referencia.webp")
SET = os.path.join(RAIZ, "vss-9b-wide")

W, H = 3840, 1080
X_ALA_IZQ_FIN = 1530      # las alas terminan donde terminan los listones de neón
X_ALA_DER_INI = 2360
CENTRO_X = 1945
rng = np.random.default_rng(11)

# Parámetros de estilo (ajustables)
ROBLE_BRILLO = 1.0        # multiplicador del roble
CAOBA_BRILLO = 0.95
CONTRASTE_ROBLE = 0.55    # contraste de la veta del roble (1 = el de la caoba de referencia)
CONTRASTE_CAOBA = 0.85
BRILLO_BARNIZ = 0.30      # intensidad de los reflejos de luz sobre el barniz


def luma(rgb):
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ materiales
def color_roble():
    """Color del roble de referencia (mediana robusta: la marca de agua es un tono más claro)."""
    im = np.array(Image.open(ROBLE_REF).convert("RGB")).astype(np.float32)
    ref = np.median(im.reshape(-1, 3), axis=0)
    return ref * 0.62 + np.float32([205, 172, 128]) * 0.38       # se baja lo dorado: roble claro natural


def campo_veta(alto, ancho, fino=0.085, medio=0.06, ancho_banda=0.0):
    """Campo de luminancia de veta (media ~1): veta real de caoba + líneas finas sintéticas."""
    ref = np.array(Image.open(CAOBA_REF).convert("RGB")).astype(np.float32)
    lum = luma(ref)
    lum = cv2.resize(lum, None, fx=2.6, fy=2.6, interpolation=cv2.INTER_LANCZOS4)
    lum = cv2.GaussianBlur(lum, (0, 0), sigmaX=3.2, sigmaY=0.35)
    lum /= cv2.GaussianBlur(lum, (0, 0), 60)             # saca la iluminación: queda solo la veta
    h0, w0 = lum.shape
    # teselado con rebote (sin cortes visibles) y desplazamiento aleatorio
    oy, ox = int(rng.integers(0, h0)), int(rng.integers(0, w0))
    ys = (np.arange(alto) + oy) % (2 * h0)
    ys = np.where(ys >= h0, 2 * h0 - 1 - ys, ys)
    xs = (np.arange(ancho) + ox) % (2 * w0)
    xs = np.where(xs >= w0, 2 * w0 - 1 - xs, xs)
    g = lum[ys][:, xs]

    def ruido(sx, sy):
        n = cv2.GaussianBlur(rng.standard_normal((alto, ancho)).astype(np.float32), (0, 0), sigmaX=sx, sigmaY=sy)
        return n / (n.std() + 1e-6)
    g = g * (1 + fino * ruido(120, 0.55) + medio * ruido(260, 2.2) + ancho_banda * ruido(520, 10))
    g /= g.mean()
    return g


def textura(color, contraste, vertical=False, **kw):
    g = campo_veta(W, H, **kw).T.copy() if vertical else campo_veta(H, W, **kw)   # vertical: veta en el sentido de la altura
    mod = 1 + contraste * (g - 1)
    return np.clip(color[None, None, :] * mod[..., None], 0, 255).astype(np.float32)


# ------------------------------------------------------------------ segmentación
def etiquetar(rgb, alfa):
    """Mapas booleanos por material. Los bordes se miden por columna y luego se suavizan."""
    L = luma(rgb)
    d = rgb[..., 2] - rgb[..., 0]
    cuerpo = (alfa > 200)
    cuerpo[545:] = False
    cols = np.where(cuerpo.any(axis=0))[0]
    y0 = np.zeros(W, int); y1 = np.zeros(W, int); yts = np.zeros(W, int); yte = np.zeros(W, int)
    ypb = np.full(W, np.nan)
    for x in cols:
        ys = np.where(cuerpo[:, x])[0]
        y0[x], y1[x] = ys.min(), ys.max()
        t = y0[x] + 3
        while t < y1[x] and t < y0[x] + 24 and L[t, x] >= 150:     # superficie de la tapa: máx. 24 px
            t += 1
        yts[x] = t
        ref = L[t:t + 3, x].mean()
        e = t
        while e < min(t + 22, y1[x]) and L[e, x] >= 0.55 * ref and cuerpo[e, x]:
            e += 1
        yte[x] = e
        if X_ALA_IZQ_FIN < x < X_ALA_DER_INI:
            for y in range(y1[x] - 8, y1[x] - 60, -1):
                if L[y, x] < 0.6 * L[y + 4, x] and L[y, x] < 0.85 * L[y - 4, x]:
                    ypb[x] = y
                    break
    # curvatura del frente: ajuste robusto (descarta puntos que se alejan de la curva)
    cx = np.where(~np.isnan(ypb))[0]
    p = np.polyfit(cx, ypb[cx], 2)
    for _ in range(3):
        res = np.abs(ypb[cx] - np.polyval(p, cx))
        ok = res < max(3.0, 2.0 * np.median(res))
        p = np.polyfit(cx[ok], ypb[cx][ok], 2)
    # bordes de la tapa: mediana sobre columnas vecinas (quita parpadeos)
    yts_s = yts.copy(); yte_s = yte.copy()
    yts_s[cols] = medfilt(yts[cols].astype(float), 101).astype(int)
    yts_s[cols] = np.minimum(yts_s[cols], y0[cols] + 24)
    yte_s[cols] = np.minimum(yts_s[cols] + 19, y1[cols])      # canto de grosor constante

    TS = np.zeros((H, W), bool); TE = np.zeros((H, W), bool)
    CP = np.zeros((H, W), bool); ZOC = np.zeros((H, W), bool); ALA = np.zeros((H, W), bool)
    for x in cols:
        a, b_, c_, e_ = y0[x], yts_s[x], yte_s[x], y1[x]
        TS[a:b_, x] = cuerpo[a:b_, x]
        TE[b_:c_, x] = cuerpo[b_:c_, x]
        if X_ALA_IZQ_FIN < x < X_ALA_DER_INI:
            yp = int(round(np.polyval(p, x)))
            CP[c_:yp, x] = cuerpo[c_:yp, x]
            ZOC[yp:e_ + 1, x] = cuerpo[yp:e_ + 1, x]
        else:
            ALA[c_:e_ + 1, x] = cuerpo[c_:e_ + 1, x]
    return TS, TE, CP, ZOC, ALA, p, d


def nivel_listones(ALA, d, alfa):
    """Listones de neón (azul fuerte) dentro de las alas -> mask suave + posición vertical relativa."""
    neon = smoothstep(30, 90, d) * (alfa > 200)
    neon[:, X_ALA_IZQ_FIN + 40:X_ALA_DER_INI - 40] = 0
    neon[545:] = 0
    # posición relativa dentro de cada tramo vertical continuo (0 arriba, 1 abajo)
    rel = np.zeros((H, W), np.float32)
    m = neon > 0.5
    for x in np.where(m.any(axis=0))[0]:
        col = m[:, x]
        idx = np.where(col)[0]
        cortes = np.where(np.diff(idx) > 1)[0]
        for tramo in np.split(idx, cortes + 1):
            rel[tramo, x] = (tramo - tramo.min()) / max(1, tramo.max() - tramo.min())
    return neon, rel


# ------------------------------------------------------------------ principal
def desk():
    img = np.array(Image.open(DESK_ORIG).convert("RGBA")).astype(np.float32)
    rgb, alfa = img[..., :3], img[..., 3]
    L = luma(rgb)
    TS, TE, CP, ZOC, ALA, curva, d = etiquetar(rgb, alfa)
    neon, rel = nivel_listones(ALA, d, alfa)

    roble = color_roble() * ROBLE_BRILLO
    caoba = np.array(Image.open(CAOBA_REF).convert("RGB")).astype(np.float32).reshape(-1, 3).mean(axis=0) * CAOBA_BRILLO
    print("roble", roble.round(), "caoba", caoba.round())

    t_roble = textura(roble, CONTRASTE_ROBLE, fino=0.03, medio=0.08, ancho_banda=0.07)
    t_caoba_h = textura(caoba, CONTRASTE_CAOBA, fino=0.05)
    t_caoba_v = textura(caoba, CONTRASTE_CAOBA * 0.75, vertical=True, fino=0.03)

    # veta del frente curvo: sigue la curva del borde inferior
    xs = np.arange(W, dtype=np.float32)
    dy = (np.polyval(curva, xs) - np.polyval(curva, CENTRO_X)).astype(np.float32)
    mapx = np.tile(xs[None, :], (H, 1))
    mapy = np.arange(H, dtype=np.float32)[:, None] - dy[None, :]
    t_roble_curvo = cv2.remap(t_roble, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    # pesos suaves por material
    pilar_raw = (cv2.GaussianBlur(L, (0, 0), 4.0) < 44).astype(np.uint8)
    kk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))
    pilar_raw = cv2.morphologyEx(cv2.morphologyEx(pilar_raw, cv2.MORPH_CLOSE, kk), cv2.MORPH_OPEN, kk)
    ala_pilar = ALA & (pilar_raw > 0) & (neon < 0.1)       # pilares: veta vertical, sin bordes dentados
    ala_resto = ALA & ~ala_pilar & (neon < 0.1)
    inset = ALA & (neon >= 0.1)
    pesos = {
        "TS": TS, "TE": TE, "CP": CP, "ZOC": ZOC, "PIL": ala_pilar, "ALA": ala_resto, "INS": inset,
    }
    w = {k: cv2.GaussianBlur(v.astype(np.float32), (0, 0), 0.8) for k, v in pesos.items()}
    # el listón embutido usa el mapa suave de neón para sus bordes
    w["INS"] = np.maximum(w["INS"], cv2.GaussianBlur((neon * ALA).astype(np.float32), (0, 0), 0.6))
    W_tot = np.clip(sum(w.values()), 0, 1)
    sumpes = sum(w.values()) + 1e-6

    L_fino = cv2.GaussianBlur(L, (0, 0), 1.2)
    L_panel = cv2.GaussianBlur(L, (0, 0), 6.0)     # el frente era metal cepillado: se alisa para que no se vea la textura del metal

    def factor(mask, lo, hi, gamma=0.9, suave=False):
        base = L_panel if suave else L_fino
        ref = float(np.median(base[mask])) if mask.any() else 1.0
        return np.clip(base / max(ref, 1.0), lo, hi) ** gamma

    def con_luz(base, f, brillo):
        spec = np.clip(f - 1.0, 0, 1.2)[..., None] * np.float32([255, 238, 214]) * brillo
        return np.clip(base * f[..., None] + spec, 0, 255)

    c = {}
    c["TS"] = con_luz(t_roble * 1.06, factor(TS, 0.6, 1.3, 1.0), BRILLO_BARNIZ)
    c["TE"] = con_luz(t_roble * 0.74, factor(TE, 0.5, 1.8, 0.8, suave=True), BRILLO_BARNIZ * 0.5)
    c["CP"] = con_luz(t_roble_curvo * 0.93, factor(CP, 0.55, 2.2, 0.55, suave=True), BRILLO_BARNIZ * 0.22)
    c["ZOC"] = con_luz(t_caoba_h, factor(ZOC, 0.35, 1.8, 0.8, suave=True), BRILLO_BARNIZ * 0.4)
    c["PIL"] = con_luz(t_caoba_v * 0.95, factor(ala_pilar, 0.3, 2.5), BRILLO_BARNIZ * 0.5)
    c["ALA"] = con_luz(t_caoba_h, factor(ala_resto, 0.3, 2.5), BRILLO_BARNIZ)
    # listón embutido: roble, con sombra bajo la losa de arriba (da sensación de hueco)
    sombra = 0.60 + 0.40 * smoothstep(0.0, 0.55, rel)
    f_ins = factor(inset, 0.5, 1.6, 0.6) * sombra
    c["INS"] = con_luz(t_roble * 0.92, f_ins, BRILLO_BARNIZ * 0.5)

    nuevo = sum(w[k][..., None] * c[k] for k in c) / sumpes[..., None]
    a_ = W_tot[..., None]
    salida = rgb * (1 - a_) + nuevo * a_

    # restos de azul (resplandor del neón sobre el borde del frente): se neutralizan
    resto = np.clip(salida[..., 2] - salida[..., 0], 0, None)
    quitar = np.clip(resto, 0, 40) * (1 - a_[..., 0]) * (alfa > 0)
    salida[..., 0] += quitar * 0.5
    salida[..., 2] -= quitar * 0.5

    # reflejos del piso (bajo el escritorio): el azul del neón pasa a un reflejo cálido tenue
    zona = np.zeros((H, W), bool); zona[545:] = True
    azul = smoothstep(8, 40, rgb[..., 2] - rgb[..., 0]) * zona * (alfa > 0)
    tinte = caoba / luma(caoba)
    refl = np.clip(L[..., None] * 1.4 * tinte[None, None, :] * np.float32([1.0, 0.95, 0.9]), 0, 255)
    salida = salida * (1 - azul[..., None]) + refl * azul[..., None]
    alfa_nueva = np.where(zona, alfa * (1 - 0.35 * azul), alfa)

    out = np.dstack([np.clip(salida, 0, 255), alfa_nueva]).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(os.path.join(SET, "VSS9B-desk-w.png"), optimize=True)
    print("escrito VSS9B-desk-w.png")


# ------------------------------------------------------------------ televisor embutido
def surround_tv():
    """Marco del televisor embutido: bisel negro fino alrededor del hueco UV existente."""
    uv = np.array(Image.open(os.path.join(SET, "VSS9B-screen3-UV-w.png")).convert("RGBA"))
    alto, ancho = uv.shape[:2]
    mask = (uv[..., 3] > 128).astype(np.uint8) * 255
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cnt = max(cnts, key=cv2.contourArea)
    quad = cv2.approxPolyDP(cnt, 0.02 * cv2.arcLength(cnt, True), True).reshape(-1, 2)
    print("quad de la pantalla:", quad.tolist())

    SS = 2
    big = np.zeros((alto * SS, ancho * SS, 4), np.float32)
    # dilata el hueco para el bisel y deja un fino borde luminoso (canto biselado)
    hueco = cv2.resize(mask, (ancho * SS, alto * SS), interpolation=cv2.INTER_NEAREST)
    k = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r * SS + 1, 2 * r * SS + 1))
    bisel_ext = cv2.dilate(hueco, k(11))
    bisel_int = cv2.dilate(hueco, k(1))
    sombra = cv2.GaussianBlur(cv2.dilate(hueco, k(15)).astype(np.float32), (0, 0), 7 * SS)
    # sombra suave alrededor (el televisor está hundido en la madera)
    big[..., 3] = np.clip(sombra / 255 * 0.55, 0, 1) * 255
    big[..., :3] = 8
    ring = (bisel_ext > 0) & ~(hueco > 0)
    gy = np.linspace(0, 1, alto * SS)[:, None]
    bisel_col = np.stack([14 + 10 * (1 - gy), 14 + 10 * (1 - gy), 17 + 12 * (1 - gy)], axis=-1) * np.ones((1, ancho * SS, 1))
    big[ring] = np.concatenate([bisel_col[ring], np.full((ring.sum(), 1), 255, np.float32)], axis=1)
    # canto exterior claro muy fino (reflejo de luz sobre el borde del bisel)
    borde = (bisel_ext > 0) & ~(cv2.erode(bisel_ext, k(1)) > 0)
    big[borde & ~(hueco > 0), :3] = (70, 72, 80)
    # hueco transparente
    big[(bisel_int > 0) & (hueco > 0)] = 0
    big[hueco > 0] = 0
    img = cv2.resize(big, (ancho, alto), interpolation=cv2.INTER_AREA)
    img[..., 3] = np.where(mask > 0, 0, img[..., 3])          # el hueco queda exactamente transparente
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGBA").save(os.path.join(SET, "VSS9B-screen3-surround-w.png"), optimize=True)
    print("escrito VSS9B-screen3-surround-w.png")


def pantalla3():
    """Contenido de ejemplo de la pantalla 3 (reemplaza al original, que traía marca de agua)."""
    from PIL import ImageDraw, ImageFont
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
    print("escrito screen3.png")


def main():
    desk()
    surround_tv()
    pantalla3()


if __name__ == "__main__":
    main()
