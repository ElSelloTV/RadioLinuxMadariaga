#!/usr/bin/env python3
"""Renderiza el escritorio curvo azul (tapa de tela oscura, banda de acrílico, postes de acero)
con la perspectiva de la foto del estudio, para colocarlo donde estaban los sillones.

El frente (hacia la cámara) es cóncavo, como en la foto de referencia; la espalda (el lado del
conductor) es recta. Se modela en 3D y se renderiza con Mitsuba 3 (path tracing).

Cámara = la de la foto del estudio (1500x1000), nivelada: horizonte en el centro (fila 500) y
verticales verticales. La escala sale de los sillones (~252 px/m a 5 m): f = 1260 px.
El resultado se escribe a la escala del lienzo final (la foto recortada a 16:9 y ampliada 1,28x).

Escribe ../estudio-broadcast/escritorio-w.png   (1920x1080 RGBA: escritorio + sombra y reflejo)

Uso:  python3 -I render_escritorio_curvo.py [--spp N] [--reusar]
"""
import argparse
import os
import sys
import tempfile

import cv2
import numpy as np
from PIL import Image
from shapely.geometry import Polygon
import mapbox_earcut as earcut

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, ".."))
SET = os.path.join(RAIZ, "estudio-broadcast")

# ---------------------------------------------------------------- cámara / lienzo
ESC = 1.28                         # foto 1500x1000 -> lienzo (el recorte 16:9 mide 1500x844 y se amplía a 1920x1080)
RECORTE_Y0 = 130                   # fila de la foto donde empieza el recorte
FOTO_W, FOTO_H = 1500, 1000
F_FOTO = 1260.0                    # distancia focal (px de la foto)
CAM_ALTO = 1.21                    # m (horizonte en la fila 500 de la foto)
DIST_FRENTE = 5.0                  # m hasta el frente del escritorio (da ~252 px/m)
CENTRO_X_FOTO = 741                # centro del escritorio en la foto (px)
BASE_FRENTE_Y_FOTO = 805           # donde apoya el frente (px, para verificar)

# ---------------------------------------------------------------- escritorio (m)
SEMICUERDA_FRENTE = 1.25           # x de los extremos del arco frontal
FLECHA = 0.28                      # cuánto se adelantan los extremos respecto del centro
Z_FRENTE_CENTRO = 0.50             # profundidad en el centro (la espalda recta está en z = 0)
Y_ZOCALO = 0.018                   # hueco negro bajo el cuerpo
Y_CUERPO_TOPE = 0.685
Y_ACRILICO = (0.708, 0.744)
Y_TELA = (0.744, 0.760)
SOBRESALE_TOPE = 0.03


def geometria_planta():
    R = (SEMICUERDA_FRENTE ** 2 + FLECHA ** 2) / (2 * FLECHA)
    zc = Z_FRENTE_CENTRO + R                       # centro del círculo del arco (del lado de la cámara)
    z_ext = zc - np.sqrt(R ** 2 - SEMICUERDA_FRENTE ** 2)
    ux, uz = SEMICUERDA_FRENTE / R, (z_ext - zc) / R   # dirección radial hacia fuera/atrás
    t = z_ext / -uz
    x_atras = SEMICUERDA_FRENTE + t * ux
    return R, zc, z_ext, x_atras


def poligono_planta(n=240):
    """Contorno: espalda recta, cantos radiales y frente cóncavo (en sentido antihorario visto desde arriba)."""
    R, zc, z_ext, x_atras = geometria_planta()
    xs = np.linspace(-SEMICUERDA_FRENTE, SEMICUERDA_FRENTE, n)
    arco = [(x, zc - np.sqrt(R ** 2 - x ** 2)) for x in xs]
    pts = [(-x_atras, 0.0), (x_atras, 0.0), (SEMICUERDA_FRENTE, z_ext)] + arco[::-1][1:-1] + [(-SEMICUERDA_FRENTE, z_ext)]
    return Polygon(pts)


# ---------------------------------------------------------------- mallas
class Malla:
    def __init__(self):
        self.v, self.n, self.f = [], [], []

    def agregar(self, V, N, F):
        off = sum(len(x) for x in self.v)
        self.v.append(np.asarray(V, float)); self.n.append(np.asarray(N, float)); self.f.append(np.asarray(F, int) + off)

    def guardar(self, ruta):
        V = np.concatenate(self.v); N = np.concatenate(self.n); F = np.concatenate(self.f)
        with open(ruta, "w") as o:
            for p in V: o.write("v %.6f %.6f %.6f\n" % tuple(p))
            for p in N: o.write("vn %.6f %.6f %.6f\n" % tuple(p))
            for t in F + 1: o.write("f %d//%d %d//%d %d//%d\n" % (t[0], t[0], t[1], t[1], t[2], t[2]))


def extruir(poly, y0, y1, tapa_sup=True, tapa_inf=True, ang_duro=25.0):
    """Prisma con la planta `poly` (coordenadas x,z); caras laterales suaves salvo en los cantos vivos."""
    m = Malla()
    pts = np.array(poly.exterior.coords)[:-1]
    # orientación antihoraria en (x, z) visto desde +y: el exterior queda a la derecha de cada arista
    if Polygon(pts).exterior.is_ccw is False:
        pts = pts[::-1]
    n = len(pts)
    ar = np.roll(pts, -1, axis=0) - pts
    nor = np.stack([ar[:, 1], -ar[:, 0]], -1)
    nor /= np.linalg.norm(nor, axis=1, keepdims=True)           # normal exterior de cada arista (en x,z)
    # vértices con normales suaves: se promedian aristas vecinas si el giro es suave
    for i in range(n):
        j = (i + 1) % n
        for (a, b) in ((i, j),):
            pass
    V, N, F = [], [], []
    for i in range(n):
        j = (i + 1) % n
        ni = nor[i]
        n_i0 = ni.copy(); n_i1 = ni.copy()
        prev = nor[i - 1]; nxt = nor[j]
        if np.degrees(np.arccos(np.clip(ni @ prev, -1, 1))) < ang_duro:
            n_i0 = ni + prev; n_i0 /= np.linalg.norm(n_i0)
        if np.degrees(np.arccos(np.clip(ni @ nxt, -1, 1))) < ang_duro:
            n_i1 = ni + nxt; n_i1 /= np.linalg.norm(n_i1)
        base = len(V)
        for (p, nn, y) in ((pts[i], n_i0, y0), (pts[j], n_i1, y0), (pts[j], n_i1, y1), (pts[i], n_i0, y1)):
            V.append([p[0], y, p[1]]); N.append([nn[0], 0.0, nn[1]])
        F.append([base, base + 1, base + 2]); F.append([base, base + 2, base + 3])
    m.agregar(V, N, F)
    # tapas (triangulación por earcut)
    tri = earcut.triangulate_float64(pts.astype(np.float64), np.array([n], dtype=np.uint32)).reshape(-1, 3)
    if tapa_sup:
        m.agregar([[p[0], y1, p[1]] for p in pts], [[0, 1, 0]] * n, tri[:, ::-1])
    if tapa_inf:
        m.agregar([[p[0], y0, p[1]] for p in pts], [[0, -1, 0]] * n, tri)
    return m


def escribir_mallas(carpeta):
    planta = poligono_planta()
    rutas = {}

    def guardar(nombre, malla):
        ruta = os.path.join(carpeta, nombre + ".obj")
        malla.guardar(ruta)
        rutas[nombre] = ruta

    cuerpo = planta.buffer(-0.002, join_style=2)
    guardar("cuerpo", extruir(cuerpo, Y_ZOCALO, Y_CUERPO_TOPE))
    guardar("zocalo", extruir(planta.buffer(-0.035, join_style=2), 0.0, Y_ZOCALO + 0.002))
    guardar("acrilico", extruir(planta.buffer(SOBRESALE_TOPE * 0.5, join_style=2), Y_ACRILICO[0], Y_ACRILICO[1]))
    guardar("tela", extruir(planta.buffer(SOBRESALE_TOPE * 0.5 + 0.002, join_style=2), Y_TELA[0], Y_TELA[1]))
    # postes de acero entre el cuerpo y el acrílico (a lo largo del frente)
    R, zc, z_ext, x_atras = geometria_planta()
    xs = np.linspace(-SEMICUERDA_FRENTE + 0.18, SEMICUERDA_FRENTE - 0.18, 7)
    postes = [(x, zc - np.sqrt((R - 0.045) ** 2 - x ** 2)) for x in xs]
    return rutas, postes


# ---------------------------------------------------------------- escena
def construir_escena(mi, dir_tmp, con_piso=True, con_escritorio=True, con_luces=True):
    rutas, postes = escribir_mallas(dir_tmp)

    def obj(nombre, bsdf, doble=True):
        return {"type": "obj", "filename": rutas[nombre], "bsdf": ({"type": "twosided", "bsdf": bsdf} if doble else bsdf)}

    azul = {"type": "roughplastic", "distribution": "ggx", "alpha": 0.16, "int_ior": 1.45,
            "diffuse_reflectance": {"type": "rgb", "value": [0.012, 0.095, 0.46]}}
    tela = {"type": "roughplastic", "distribution": "ggx", "alpha": 0.5, "int_ior": 1.3,
            "diffuse_reflectance": {"type": "rgb", "value": [0.022, 0.025, 0.034]}}
    negro = {"type": "diffuse", "reflectance": {"type": "rgb", "value": [0.01, 0.01, 0.012]}}
    acrilico = {"type": "roughdielectric", "distribution": "ggx", "alpha": 0.01, "int_ior": 1.49,
                "specular_transmittance": {"type": "rgb", "value": [0.93, 0.97, 1.0]}}
    acero = {"type": "roughconductor", "material": "Cr", "distribution": "ggx", "alpha": 0.12}
    piso = {"type": "roughplastic", "distribution": "ggx", "alpha": 0.14, "int_ior": 1.5,
            "diffuse_reflectance": {"type": "rgb", "value": [0.20, 0.15, 0.12]}}

    s = {"type": "scene", "integrator": {"type": "path", "max_depth": 12}}
    ancho, alto = int(FOTO_W * ESC), int(FOTO_H * ESC)
    fov = float(np.degrees(2 * np.arctan(ancho / 2 / (F_FOTO * ESC))))
    # cámara a DIST_FRENTE del frente del escritorio; el centro del escritorio queda en CENTRO_X_FOTO
    px_m = F_FOTO / DIST_FRENTE
    x_cam = -(CENTRO_X_FOTO - FOTO_W / 2) / px_m         # el escritorio se ve desplazado a la derecha del eje
    z_front = Z_FRENTE_CENTRO
    s["sensor"] = {
        "type": "perspective", "fov": fov, "fov_axis": "x",
        "to_world": mi.ScalarTransform4f().look_at(origin=[x_cam, CAM_ALTO, z_front + DIST_FRENTE],
                                                    target=[x_cam, CAM_ALTO, 0.0], up=[0, 1, 0]),
        "near_clip": 0.3, "far_clip": 200.0,
        "film": {"type": "hdrfilm", "width": ancho, "height": alto, "pixel_format": "rgba", "component_format": "float32",
                 "crop_offset_x": 0, "crop_offset_y": int(RECORTE_Y0 * ESC), "crop_width": 1920, "crop_height": 1080,
                 "rfilter": {"type": "gaussian", "stddev": 0.45}},
        "sampler": {"type": "independent", "sample_count": 64},
    }
    if con_escritorio:
        s["cuerpo"] = obj("cuerpo", azul)
        s["zocalo"] = obj("zocalo", negro)
        s["acrilico"] = {"type": "obj", "filename": rutas["acrilico"], "bsdf": acrilico}
        s["tela"] = obj("tela", tela)
        for k, (x, z) in enumerate(postes):
            s["poste%d" % k] = {"type": "cylinder", "p0": [x, Y_CUERPO_TOPE - 0.002, z], "p1": [x, Y_ACRILICO[0] + 0.002, z],
                                "radius": 0.011, "bsdf": acero}
    if con_piso:
        s["piso"] = {"type": "rectangle", "to_world": mi.ScalarTransform4f().rotate([1, 0, 0], -90).scale(80), "bsdf": piso}
    if not con_luces:
        return s

    # luz del estudio: ambiente azulado, barras de techo, panel luminoso a la derecha y paneles de fondo
    s["ambiente"] = {"type": "constant", "radiance": {"type": "rgb", "value": [0.05, 0.055, 0.085]}}

    def caja(nombre, pos, tam, mira_a, radiancia):
        d = np.array(mira_a, float) - np.array(pos, float)
        arriba = [0, 0, 1] if abs(d[1]) > 0.95 * np.linalg.norm(d) else [0, 1, 0]
        s[nombre] = {"type": "rectangle",
                     "to_world": mi.ScalarTransform4f().look_at(origin=pos, target=mira_a, up=arriba).scale([tam[0] / 2, tam[1] / 2, 1]),
                     "emitter": {"type": "area", "radiance": {"type": "rgb", "value": radiancia}}}
    caja("barra1", [-1.2, 3.2, 0.4], [2.6, 0.25], [-1.2, 0, 0.4], [24, 24, 23])
    caja("barra2", [1.6, 3.2, 0.6], [2.6, 0.25], [1.6, 0, 0.6], [24, 24, 23])
    caja("pantalla_luz", [3.6, 1.5, -0.9], [1.9, 1.1], [0.0, 0.8, 0.8], [5.5, 7.5, 12.0])       # panel luminoso de la derecha
    caja("fondo", [0.0, 1.2, -4.0], [6.0, 1.6], [0.0, 0.8, 1.0], [1.5, 1.6, 2.6])
    caja("izq", [-3.6, 1.3, 0.2], [1.6, 1.8], [0.0, 0.8, 0.8], [1.6, 1.7, 2.3])
    caja("frontal", [0.0, 1.8, 6.5], [6.0, 2.0], [0.0, 0.6, 0.0], [1.1, 1.1, 1.15])
    return s


def renderizar(mi, escena, spp):
    return np.array(mi.render(mi.load_dict(escena), spp=spp))


def a_srgb(lin, exposicion):
    x = np.clip(lin * exposicion, 0, None)
    x = x / (1 + 0.15 * x)
    x = np.clip(x * 1.15, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def a_lineal(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spp", type=int, default=200)
    ap.add_argument("--exposicion", type=float, default=1.12)
    ap.add_argument("--reusar", action="store_true")
    ap.add_argument("--salida", default=os.path.join(SET, "escritorio-w.png"))
    args = ap.parse_args()

    import mitsuba as mi
    mi.set_variant("scalar_rgb")
    dir_tmp = os.path.join(tempfile.gettempdir(), "escritorio_curvo_mitsuba")
    os.makedirs(dir_tmp, exist_ok=True)
    crudo = os.path.join(dir_tmp, "crudo.npz")
    if args.reusar and os.path.exists(crudo):
        z = np.load(crudo); A, B, D = z["A"], z["B"], z["D"]
    else:
        print("pase A: escritorio + piso"); A = renderizar(mi, construir_escena(mi, dir_tmp, True, True), args.spp)
        print("pase B: solo piso"); B = renderizar(mi, construir_escena(mi, dir_tmp, True, False), max(48, args.spp // 3))
        print("pase D: máscara"); D = renderizar(mi, construir_escena(mi, dir_tmp, False, True, False), 24)
        np.savez_compressed(crudo, A=A, B=B, D=D)

    rgbA, rgbB = A[..., :3], B[..., :3]
    alfa_d = np.clip(D[..., 3], 0, 1)
    Ac = a_srgb(rgbA, args.exposicion)

    # sombra y reflejo sobre el piso de la plancha (no sobre mi piso de prueba)
    plancha = np.array(Image.open(os.path.join(SET, "estudio-limpio-w.png")).convert("RGB")).astype(np.float32) / 255
    razon = np.clip(rgbA / (rgbB + 2e-3), 0, 1).astype(np.float32)
    razon = cv2.GaussianBlur(razon, (0, 0), 2.0)
    bg_osc = a_srgb_directo(a_lineal(plancha) * razon)
    Bc = a_srgb(rgbB, args.exposicion)
    reflejo = cv2.GaussianBlur(np.clip(a_srgb(rgbA, args.exposicion) - Bc, 0, 1).astype(np.float32), (0, 0), 2.0) * FUERZA_REFLEJO
    final = np.clip(bg_osc + reflejo, 0, 1)
    dif = final - plancha
    necesita = np.maximum(np.maximum(dif, 0) / (1.0 - plancha + 1e-3), np.maximum(-dif, 0) / (plancha + 1e-3)).max(axis=-1)
    a_piso = np.clip(necesita, 0, 1) * (1 - alfa_d)
    # la sombra/reflejo solo existen sobre el piso: por debajo de la línea donde la pared toca el suelo (con margen)
    xf = (np.arange(a_piso.shape[1], dtype=np.float32) + 0.5) / ESC                     # x en la foto
    base_f = np.where(xf < 1085, np.interp(xf, [0, 548, 760, 830, 1000, 1085], [733, 733, 733, 684, 684, 697]),
                      np.interp(xf, [1085, 1233, 1293, 1403, 1500], [697, 716, 727, 749, 770]))
    base_lienzo = (base_f - RECORTE_Y0) * ESC + 3
    yv = (np.arange(a_piso.shape[0], dtype=np.float32) + 0.5)[:, None]
    a_piso = a_piso * np.clip((yv - base_lienzo[None, :]) / 6.0, 0, 1)
    a_piso[a_piso < 0.02] = 0
    c_piso = np.clip(plancha + dif / np.maximum(a_piso[..., None], 1e-3), 0, 1)

    a_tot = alfa_d + (1 - alfa_d) * a_piso
    premult = alfa_d[..., None] * Ac + ((1 - alfa_d) * a_piso)[..., None] * c_piso
    rgb = np.where(a_tot[..., None] > 1e-4, premult / np.maximum(a_tot[..., None], 1e-4), 0)
    out = np.dstack([rgb, a_tot])
    Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), "RGBA").save(args.salida, optimize=True)
    print("escrito", args.salida)


FUERZA_REFLEJO = 2.2


def a_srgb_directo(lin):
    x = np.clip(lin, 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


if __name__ == "__main__":
    sys.exit(main())
