#!/usr/bin/env python3
"""Renderiza el escritorio de noticiero (óvalo con tapa de acrílico) del set VSS 9B WIDE.

Modelo 3D propio, renderizado con Mitsuba 3 (path tracing físico) con la MISMA cámara que el
escritorio original, para que ocupe el mismo largo y no cambie la perspectiva del conductor.

Escribe ../vss-9b-wide/VSS9B-desk-w.png   (3840x1080, RGBA: escritorio + sombra y reflejo en el piso)

Piezas (de abajo hacia arriba): zócalo blanco laqueado, aro de acero, cuerpo elíptico con dos
columnas de acero cepillado y un frente hundido de cerezo, aro de acero, banda de cerezo y tapa
de acrílico lila-gris con borde biselado.

Uso:  python3 -I render_escritorio.py [--spp N] [--escala 0.5]
Requiere numpy, Pillow, opencv-python-headless, scipy y mitsuba.
"""
import argparse
import os
import sys
import tempfile

import cv2
import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, ".."))
SET = os.path.join(RAIZ, "vss-9b-wide")
CAOBA_REF = os.path.join(RAIZ, "texturas", "caoba-referencia.png")

# ------------------------------------------------------------------ cámara (calibrada con el escritorio original)
LIENZO_W, LIENZO_H = 3840, 2160          # lienzo del set (px)
F_PX = 2493.0                            # distancia focal en px del lienzo (hFOV ~75.4°)
CAM_DIST = 5.22                          # m
CAM_ALTO = 0.929                         # m
DESK_X_OFFSET = 0.048                    # el original está 23 px a la derecha del centro del lienzo
# Zona del lienzo que se renderiza (el escritorio vive en la mitad inferior: y_capa = y_lienzo - 1080)
CROP = (880, 1100, 2120, 660)            # x, y, ancho, alto (px del lienzo)

# ------------------------------------------------------------------ dimensiones del escritorio (m)
ALTO_TOTAL = 0.76
A_ACRILICO, B_ACRILICO = 1.90, 0.68
A_ARO, B_ARO = 1.84, 0.62
A_CUERPO, B_CUERPO = 1.78, 0.57
A_ZOCALO, B_ZOCALO = 1.72, 0.52
A_ARO_INF, B_ARO_INF = 1.79, 0.58          # aro inferior: poco voladizo para que se vea el zócalo blanco
Y_ZOCALO = (0.0, 0.075)
Y_ARO_INF = (0.075, 0.088)
Y_CUERPO = (0.088, 0.665)
Y_ARO_SUP = (0.665, 0.680)
Y_BANDA = (0.680, 0.725)
Y_ACRILICO = (0.725, 0.760)
HUECO_X = 0.95                            # semiancho del frente hundido
HUECO_Z = 0.38                            # plano del frente de cerezo

# Reflejo sobre el piso (se compone aparte): base del escritorio en la capa 3840x1080 (px)
BASE_Y_PX = 505
FUERZA_REFLEJO = 0.85
DECAIMIENTO_REFLEJO_PX = 95.0


# ================================================================== geometría
class Malla:
    def __init__(self):
        self.v, self.n, self.t, self.f = [], [], [], []

    def quad_strip(self, P, N, UV):
        """P,N,UV: arrays (filas, cols, 3|2). Triangula la grilla."""
        r, c = P.shape[:2]
        base = sum(len(x) for x in self.v)
        self.v.append(P.reshape(-1, 3)); self.n.append(N.reshape(-1, 3)); self.t.append(UV.reshape(-1, 2))
        idx = np.arange(r * c).reshape(r, c) + base
        a, b, d, e = idx[:-1, :-1], idx[:-1, 1:], idx[1:, :-1], idx[1:, 1:]
        self.f.append(np.stack([a, b, e], -1).reshape(-1, 3))
        self.f.append(np.stack([a, e, d], -1).reshape(-1, 3))

    def guardar(self, ruta):
        v = np.concatenate(self.v); n = np.concatenate(self.n); t = np.concatenate(self.t); f = np.concatenate(self.f)
        with open(ruta, "w") as o:
            for p in v: o.write("v %.6f %.6f %.6f\n" % tuple(p))
            for p in t: o.write("vt %.6f %.6f\n" % tuple(p))
            for p in n: o.write("vn %.6f %.6f %.6f\n" % tuple(p))
            for tri in f + 1:
                o.write("f " + " ".join("%d/%d/%d" % (i, i, i) for i in tri) + "\n")


def lofteado(a, b, perfil, suave, phi0=0.0, phi1=2 * np.pi, n=720, escala_u=2.0, escala_v=0.2, planar=False):
    """Sólido de revolución elíptico: `perfil` = [(d, y)...] (d = desplazamiento radial de ambos semiejes)."""
    m = Malla()
    phis = np.linspace(phi0, phi1, n + 1)
    perfil = np.array(perfil, float)
    segs = []
    for k in range(len(perfil) - 1):
        dd, dy = perfil[k + 1] - perfil[k]
        L = np.hypot(dd, dy)
        segs.append(np.array([dy, -dd]) / L)       # normal en (radial, arriba)
    sv = np.cumsum([0] + [np.hypot(*(perfil[k + 1] - perfil[k])) for k in range(len(perfil) - 1)])
    for k in range(len(perfil) - 1):
        n0 = segs[k].copy(); n1 = segs[k].copy()
        if k > 0 and suave[k]:
            n0 = segs[k - 1] + segs[k]; n0 /= np.linalg.norm(n0)
        if k < len(perfil) - 2 and suave[k + 1]:
            n1 = segs[k] + segs[k + 1]; n1 /= np.linalg.norm(n1)
        P = np.zeros((2, n + 1, 3)); N = np.zeros((2, n + 1, 3)); UV = np.zeros((2, n + 1, 2))
        for j, (idx, nn) in enumerate(((k, n0), (k + 1, n1))):
            d, y = perfil[idx]
            ae, be = a + d, b + d
            x = ae * np.cos(phis); z = be * np.sin(phis)
            P[j, :, 0], P[j, :, 1], P[j, :, 2] = x, y, z
            r = np.stack([np.cos(phis) / ae, np.sin(phis) / be], -1)
            r /= np.linalg.norm(r, axis=-1, keepdims=True)
            N[j, :, 0] = nn[0] * r[:, 0]; N[j, :, 1] = nn[1]; N[j, :, 2] = nn[0] * r[:, 1]
            if planar:
                UV[j, :, 0] = x / escala_u + 0.5; UV[j, :, 1] = z / escala_u + 0.5
            else:
                arco = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(z)))])
                UV[j, :, 0] = arco / escala_u; UV[j, :, 1] = (y if abs(nn[1]) < 0.5 else sv[idx]) / escala_v
        m.quad_strip(P, N, UV)
    return m


def plano(p0, p1, p2, p3, normal, uv_rep=(1, 1)):
    m = Malla()
    P = np.array([[p0, p1], [p3, p2]], float)        # (2,2,3): filas=v, cols=u
    N = np.tile(np.array(normal, float), (2, 2, 1))
    UV = np.array([[[0, 0], [uv_rep[0], 0]], [[0, uv_rep[1]], [uv_rep[0], uv_rep[1]]]], float)
    m.quad_strip(P, N, UV)
    return m


def cuerpo_columnas():
    """Envolvente elíptica de acero, sin el tramo frontal central (frente hundido) + paredes del hueco."""
    philo = np.arccos(HUECO_X / A_CUERPO)
    perfil = [(0.0, Y_CUERPO[0]), (0.0, Y_CUERPO[1])]
    piezas = [
        lofteado(A_CUERPO, B_CUERPO, perfil, [False, False], 0.0, philo, n=160, escala_u=1.0, escala_v=1.0),
        lofteado(A_CUERPO, B_CUERPO, perfil, [False, False], np.pi - philo, np.pi, n=160, escala_u=1.0, escala_v=1.0),
        lofteado(A_CUERPO, B_CUERPO, perfil, [False, False], np.pi, 2 * np.pi, n=360, escala_u=1.0, escala_v=1.0),
    ]
    ze = B_CUERPO * np.sqrt(1 - (HUECO_X / A_CUERPO) ** 2)
    y0, y1 = Y_CUERPO
    piezas.append(plano((HUECO_X, y0, HUECO_Z), (HUECO_X, y0, ze), (HUECO_X, y1, ze), (HUECO_X, y1, HUECO_Z), (-1, 0, 0)))
    piezas.append(plano((-HUECO_X, y0, ze), (-HUECO_X, y0, HUECO_Z), (-HUECO_X, y1, HUECO_Z), (-HUECO_X, y1, ze), (1, 0, 0)))
    return piezas


def escribir_mallas(carpeta):
    rutas = {}

    def guardar(nombre, malla_o_lista):
        mallas = malla_o_lista if isinstance(malla_o_lista, list) else [malla_o_lista]
        tot = Malla()
        for m in mallas:
            tot.v += m.v; tot.n += m.n; tot.t += m.t; tot.f += m.f
        # los índices de cada malla son relativos a su propio conteo: se recalculan acumulando
        v = np.concatenate(tot.v); n = np.concatenate(tot.n); t = np.concatenate(tot.t)
        f_list, off = [], 0
        for m in mallas:
            nv = sum(len(x) for x in m.v)
            f_list.append(np.concatenate(m.f) + off - 0)   # los f de cada malla ya empiezan en 0
            off += nv
        f = np.concatenate(f_list)
        ruta = os.path.join(carpeta, nombre + ".obj")
        with open(ruta, "w") as o:
            for p in v: o.write("v %.6f %.6f %.6f\n" % tuple(p))
            for p in t: o.write("vt %.6f %.6f\n" % tuple(p))
            for p in n: o.write("vn %.6f %.6f %.6f\n" % tuple(p))
            for tri in f + 1:
                o.write("f " + " ".join("%d/%d/%d" % (i, i, i) for i in tri) + "\n")
        rutas[nombre] = ruta

    # zócalo blanco
    r = 0.004
    guardar("zocalo", lofteado(A_ZOCALO, B_ZOCALO, [(0, Y_ZOCALO[0]), (0, Y_ZOCALO[1] - r), (-r, Y_ZOCALO[1]), (-0.4, Y_ZOCALO[1])],
                              [False, True, True, False], escala_u=2.0, escala_v=0.2))
    # aros de acero (planos arriba y abajo)
    def aro(y, a, b):
        return lofteado(a, b, [(-0.30, y[0]), (0, y[0]), (0, y[1]), (-0.30, y[1])], [False, False, False, False])
    guardar("aro_inf", aro(Y_ARO_INF, A_ARO_INF, B_ARO_INF))
    guardar("aro_sup", aro(Y_ARO_SUP, A_ARO, B_ARO))
    # banda de cerezo bajo la tapa
    guardar("banda", lofteado(A_CUERPO + 0.01, B_CUERPO + 0.01, [(0, Y_BANDA[0]), (0, Y_BANDA[1])], [False, False],
                             escala_u=2.2, escala_v=0.10))
    # columnas de acero
    guardar("columnas", cuerpo_columnas())
    # frente de cerezo (plano recesado) + piso y techo del hueco
    y0, y1 = Y_CUERPO
    ze = B_CUERPO * np.sqrt(1 - (HUECO_X / A_CUERPO) ** 2)
    guardar("frente", plano((-HUECO_X, y0, HUECO_Z), (HUECO_X, y0, HUECO_Z), (HUECO_X, y1, HUECO_Z), (-HUECO_X, y1, HUECO_Z), (0, 0, 1)))
    guardar("hueco_piso", plano((-HUECO_X, y0, HUECO_Z), (HUECO_X, y0, HUECO_Z), (HUECO_X, y0, ze + 0.02), (-HUECO_X, y0, ze + 0.02), (0, 1, 0)))
    # tapa de acrílico con borde biselado
    e, ch = Y_ACRILICO[1] - Y_ACRILICO[0], 0.006
    guardar("tapa", lofteado(A_ACRILICO, B_ACRILICO,
                             [(-0.02, Y_ACRILICO[0]), (-ch, Y_ACRILICO[0]), (0, Y_ACRILICO[0] + ch), (0, Y_ACRILICO[1] - ch),
                              (-ch, Y_ACRILICO[1]), (-0.60, Y_ACRILICO[1])],
                             [False, True, False, True, True, False], escala_u=2.0, escala_v=0.2, planar=False))
    return rutas


# ================================================================== texturas
def textura_cerezo(ruta, ancho=2048, alto=1024, seed=5):
    """Veta de cerezo: usa la veta real de la caoba de referencia, teñida a cerezo."""
    rng = np.random.default_rng(seed)
    ref = np.array(Image.open(CAOBA_REF).convert("RGB")).astype(np.float32)
    lum = ref @ np.float32([0.299, 0.587, 0.114])
    lum = cv2.resize(lum, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_LANCZOS4)
    lum = cv2.GaussianBlur(lum, (0, 0), sigmaX=3.0, sigmaY=0.4)
    lum /= cv2.GaussianBlur(lum, (0, 0), 70)
    h0, w0 = lum.shape
    ys = np.arange(alto) % (2 * h0); ys = np.where(ys >= h0, 2 * h0 - 1 - ys, ys)
    xs = np.arange(ancho) % (2 * w0); xs = np.where(xs >= w0, 2 * w0 - 1 - xs, xs)
    g = lum[ys][:, xs]

    def ruido(sx, sy):
        n = cv2.GaussianBlur(rng.standard_normal((alto, ancho)).astype(np.float32), (0, 0), sigmaX=sx, sigmaY=sy)
        return n / (n.std() + 1e-6)
    g = g * (1 + 0.05 * ruido(110, 0.6) + 0.07 * ruido(300, 3) + 0.06 * ruido(700, 12))
    g /= g.mean()
    mod = np.clip(1 + 0.95 * (g - 1), 0.35, 1.8)
    base = np.float32([176, 94, 50])
    # las zonas más claras de la veta viran a un cerezo más rosado/claro
    claro = np.clip(g - 1, 0, 1)[..., None] * np.float32([40, 38, 28])
    rgb = np.clip(base[None, None, :] * mod[..., None] + claro, 0, 255)
    Image.fromarray(rgb.astype(np.uint8)).save(ruta)


def textura_acero(ruta, ancho=1024, alto=1024, seed=9):
    """Cepillado vertical: variación fina de reflectancia."""
    rng = np.random.default_rng(seed)
    n = cv2.GaussianBlur(rng.standard_normal((alto, ancho)).astype(np.float32), (0, 0), sigmaX=0.7, sigmaY=40)
    n = n / (n.std() + 1e-6)
    v = np.clip(0.82 + 0.06 * n, 0, 1)
    Image.fromarray((np.dstack([v, v, v]) * 255).astype(np.uint8)).save(ruta)


# ================================================================== escena y render
def construir_escena(mi, dir_tmp, con_piso=True, con_escritorio=True, con_luces=True):
    mallas = escribir_mallas(dir_tmp)
    tex_cerezo = os.path.join(dir_tmp, "cerezo.png")
    tex_acero = os.path.join(dir_tmp, "acero.png")
    if not os.path.exists(tex_cerezo):
        textura_cerezo(tex_cerezo)
        textura_acero(tex_acero)

    def obj(nombre, bsdf, **kw):
        d = {"type": "obj", "filename": mallas[nombre], "bsdf": {"type": "twosided", "bsdf": bsdf}}
        d.update(kw)
        return d

    acero = {"type": "roughconductor", "material": "Al", "distribution": "ggx", "alpha_u": 0.26, "alpha_v": 0.04,
             "specular_reflectance": {"type": "bitmap", "filename": tex_acero, "raw": False}}
    acero_pulido = {"type": "roughconductor", "material": "Al", "distribution": "ggx", "alpha": 0.06}
    cerezo = {"type": "principled", "base_color": {"type": "bitmap", "filename": tex_cerezo, "raw": False},
              "roughness": 0.36, "specular": 0.5, "clearcoat": 0.45, "clearcoat_gloss": 0.88}
    blanco = {"type": "roughplastic", "distribution": "ggx", "alpha": 0.07, "int_ior": 1.5,
              "diffuse_reflectance": {"type": "rgb", "value": [0.82, 0.82, 0.80]}}
    acrilico = {"type": "roughplastic", "distribution": "ggx", "alpha": 0.012, "int_ior": 1.49,
                "diffuse_reflectance": {"type": "rgb", "value": [0.50, 0.53, 0.68]}}
    piso = {"type": "roughplastic", "distribution": "ggx", "alpha": 0.09, "int_ior": 1.5,
            "diffuse_reflectance": {"type": "rgb", "value": [0.020, 0.022, 0.030]}}
    hueco_piso_bsdf = {"type": "roughplastic", "alpha": 0.1, "diffuse_reflectance": {"type": "rgb", "value": [0.17, 0.08, 0.04]}}

    s = {"type": "scene", "integrator": {"type": "path", "max_depth": 9}}
    cx = -DESK_X_OFFSET
    s["sensor"] = {
        "type": "perspective", "fov": float(np.degrees(2 * np.arctan(LIENZO_W / 2 / F_PX))), "fov_axis": "x",
        "to_world": mi.ScalarTransform4f().look_at(origin=[cx, CAM_ALTO, CAM_DIST], target=[cx, CAM_ALTO, 0], up=[0, 1, 0]),
        "near_clip": 0.5, "far_clip": 200.0,
        "film": {"type": "hdrfilm", "width": LIENZO_W, "height": LIENZO_H, "pixel_format": "rgba", "component_format": "float32",
                 "crop_offset_x": CROP[0], "crop_offset_y": CROP[1], "crop_width": CROP[2], "crop_height": CROP[3],
                 "rfilter": {"type": "gaussian", "stddev": 0.45}},
        "sampler": {"type": "independent", "sample_count": 64},
    }
    if con_escritorio:
        s["zocalo"] = obj("zocalo", blanco)
        s["aro_inf"] = obj("aro_inf", acero_pulido)
        s["aro_sup"] = obj("aro_sup", acero_pulido)
        s["banda"] = obj("banda", cerezo)
        s["columnas"] = obj("columnas", acero)
        s["frente"] = obj("frente", cerezo)
        s["hueco_piso"] = obj("hueco_piso", hueco_piso_bsdf)
        s["tapa"] = obj("tapa", acrilico)
    if con_piso:
        s["piso"] = {"type": "rectangle", "to_world": mi.ScalarTransform4f().rotate([1, 0, 0], -90).scale(60),
                     "bsdf": piso}

    if not con_luces:          # pase de máscara: las luces no deben contar como geometría visible
        return s
    # iluminación: estudio con softboxes (se reflejan en el acero, la tapa y el piso)
    s["ambiente"] = {"type": "constant", "radiance": {"type": "rgb", "value": [0.11, 0.115, 0.14]}}

    def caja(nombre, pos, tam, mira_a, radiancia):
        d = np.array(mira_a, float) - np.array(pos, float)
        arriba = [0, 0, 1] if abs(d[1]) > 0.95 * np.linalg.norm(d) else [0, 1, 0]      # evita look_at degenerado
        s[nombre] = {"type": "rectangle",
                     "to_world": mi.ScalarTransform4f().look_at(origin=pos, target=mira_a, up=arriba).scale([tam[0] / 2, tam[1] / 2, 1]),
                     "emitter": {"type": "area", "radiance": {"type": "rgb", "value": radiancia}}}
    caja("techo1", [-1.3, 3.4, 0.3], [2.4, 1.6], [-1.3, 0, 0.3], [18, 18, 19])
    caja("techo2", [1.4, 3.4, 0.3], [2.4, 1.6], [1.4, 0, 0.3], [18, 18, 19])
    caja("frontal", [0.3, 0.9, 6.8], [9.0, 2.2], [0.2, 0.4, 0.0], [3.2, 3.1, 3.0])
    caja("ventana", [0.0, 1.9, -5.5], [9.0, 2.6], [0.0, 0.5, 0.0], [5.0, 5.4, 6.5])
    caja("lateral_izq", [-5.0, 1.2, 1.5], [2.5, 2.0], [0, 0.5, 0.0], [2.2, 1.9, 1.5])
    caja("lateral_der", [5.0, 1.2, 1.5], [2.5, 2.0], [0, 0.5, 0.0], [2.2, 1.9, 1.5])
    return s


def renderizar(mi, escena, spp):
    sc = mi.load_dict(escena)
    img = np.array(mi.render(sc, spp=spp))
    return img


def a_srgb(lin, exposicion):
    x = np.clip(lin * exposicion, 0, None)
    # curva filmica suave para no quemar los brillos
    x = x / (1 + 0.18 * x)
    x = np.clip(x * 1.18, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def a_srgb_directo(lin):
    x = np.clip(lin, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spp", type=int, default=128)
    ap.add_argument("--exposicion", type=float, default=0.92)
    ap.add_argument("--reusar", action="store_true", help="recompone desde los renders crudos guardados (sin volver a renderizar)")
    ap.add_argument("--salida", default=os.path.join(SET, "VSS9B-desk-w.png"))
    ap.add_argument("--preview", action="store_true", help="guarda también una PNG sobre fondo verde para revisar")
    args = ap.parse_args()

    import mitsuba as mi
    mi.set_variant("scalar_rgb")
    dir_tmp = os.path.join(tempfile.gettempdir(), "escritorio_mitsuba")
    os.makedirs(dir_tmp, exist_ok=True)

    crudo = os.path.join(dir_tmp, "crudo.npz")
    if args.reusar and os.path.exists(crudo):
        z = np.load(crudo)
        A, B, D = z["A"], z["B"], z["D"]
    else:
        print("pase A: escritorio + piso")
        A = renderizar(mi, construir_escena(mi, dir_tmp, True, True), args.spp)
        print("pase B: solo piso")
        B = renderizar(mi, construir_escena(mi, dir_tmp, True, False), max(64, args.spp // 2))
        print("pase D: solo escritorio (máscara)")
        D = renderizar(mi, construir_escena(mi, dir_tmp, False, True, False), 24)
        np.savez_compressed(crudo, A=A, B=B, D=D)

    rgbA, rgbB = A[..., :3], B[..., :3]
    alfa_d = np.clip(D[..., 3], 0, 1)
    Ac, Bc = a_srgb(rgbA, args.exposicion), a_srgb(rgbB, args.exposicion)

    # Efecto del escritorio sobre el piso. La tarima del set es oscura y poco reflectante, así que:
    #  - la sombra de contacto se conserva entera,
    #  - el reflejo (luz que se suma) se atenúa y se desvanece con la distancia al escritorio,
    #  - la diferencia se suaviza (el ruido del piso no debe verse como destellos).
    h_crop, w_crop = Ac.shape[:2]
    y_capa = np.arange(h_crop)[:, None] + (CROP[1] - 1080)
    fade = np.exp(-np.clip(y_capa - BASE_Y_PX, 0, None) / DECAIMIENTO_REFLEJO_PX)
    # El efecto se aplica SOBRE la tarima real del set (midground), no sobre mi piso de prueba:
    #  - sombra: la tarima se oscurece en la misma PROPORCIÓN que mi piso (A/B en luz lineal),
    #  - reflejo: se suma la luz extra (atenuada y con decaimiento).
    mg = np.array(Image.open(os.path.join(SET, "VSS9B-midground-w.png")).convert("RGBA")).astype(np.float32) / 255
    x0c, y0c, wc, hc = CROP
    bg = mg[y0c:y0c + hc, x0c:x0c + wc, :3]

    def a_lineal(v):
        return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)

    razon = np.clip(rgbA / (rgbB + 2e-3), 0, 1).astype(np.float32)          # <1 donde hay sombra
    razon = cv2.GaussianBlur(razon, (0, 0), 2.5)
    bg_oscurecido = a_srgb_directo(a_lineal(bg) * razon)
    reflejo = cv2.GaussianBlur(np.clip(Ac - Bc, 0, 1).astype(np.float32), (0, 0), 2.5) * (FUERZA_REFLEJO * fade)[..., None]
    final = np.clip(bg_oscurecido + reflejo, 0, 1)
    dif_rgb = final - bg
    necesita = np.maximum(np.maximum(dif_rgb, 0) / (1.0 - bg + 1e-3), np.maximum(-dif_rgb, 0) / (bg + 1e-3)).max(axis=-1)
    a_piso = np.clip(necesita, 0, 1) * (1 - alfa_d)
    a_piso[a_piso < 0.02] = 0
    c_piso = np.clip(bg + dif_rgb / np.maximum(a_piso[..., None], 1e-3), 0, 1)

    a_tot = alfa_d + (1 - alfa_d) * a_piso
    premult = alfa_d[..., None] * Ac + ((1 - alfa_d) * a_piso)[..., None] * c_piso
    rgb = np.where(a_tot[..., None] > 1e-4, premult / np.maximum(a_tot[..., None], 1e-4), 0)

    capa = np.zeros((LIENZO_H - 1080, LIENZO_W, 4), np.float32)       # 3840x1080
    x0, y0, w, h = CROP
    capa[y0 - 1080:y0 - 1080 + h, x0:x0 + w, :3] = rgb
    capa[y0 - 1080:y0 - 1080 + h, x0:x0 + w, 3] = a_tot
    Image.fromarray((np.clip(capa, 0, 1) * 255).astype(np.uint8), "RGBA").save(args.salida, optimize=True)
    print("escrito", args.salida)
    if args.preview:
        bg = np.zeros_like(capa[..., :3]); bg[...] = (0.27, 0.6, 0.27)
        pre = capa[..., :3] * capa[..., 3:] + bg * (1 - capa[..., 3:])
        Image.fromarray((pre[0:700, 880:3000] * 255).astype(np.uint8)).save(os.path.join(dir_tmp, "preview.png"))


if __name__ == "__main__":
    sys.exit(main())
