"""Geometría de la pantalla 1 sobre el lienzo de 1920x1080 (compartida por limpiar_estudio.py y generar_capas.py).

La pantalla es plana, montada en la pared y vista en perspectiva: un cuadrilátero TL, TR, BR, BL.
OUTER  = contorno exterior del televisor (cubre por completo el marco luminoso original de la foto)
BISEL  = ancho del bisel (arriba, derecha, abajo, izquierda) en px del lienzo
inner_quad() = área de imagen (la que recibe la entrada dinámica de vMix, con mapa UV)
"""
import numpy as np

OUTER = [(1183.0, 315.0), (1680.0, 263.0), (1682.0, 632.0), (1183.0, 600.0)]
BISEL = (6.0, 8.0, 7.0, 6.0)         # arriba, derecha, abajo, izquierda


def _interseccion(l1, l2):
    (p1, d1), (p2, d2) = l1, l2
    A = np.array([d1, -np.array(d2)]).T
    t = np.linalg.solve(A, np.array(p2) - np.array(p1))
    return np.array(p1) + t[0] * np.array(d1)


def offset_quad(q, d):
    """Desplaza cada lado hacia adentro d[i] px (negativo = hacia afuera). Lados: arriba, derecha, abajo, izquierda."""
    q = [np.array(p, float) for p in q]
    lineas = []
    for i in range(4):
        a, b = q[i], q[(i + 1) % 4]
        v = (b - a) / np.linalg.norm(b - a)
        n = np.array([-v[1], v[0]])                 # normal hacia el interior (lienzo con y hacia abajo, giro horario)
        lineas.append((tuple(a + n * d[i]), tuple(v)))
    # esquinas: TL = izquierda ∩ arriba, TR = arriba ∩ derecha, BR = derecha ∩ abajo, BL = abajo ∩ izquierda
    return [tuple(_interseccion(lineas[3], lineas[0])), tuple(_interseccion(lineas[0], lineas[1])),
            tuple(_interseccion(lineas[1], lineas[2])), tuple(_interseccion(lineas[2], lineas[3]))]


def outer_quad(margen=1.5):
    return offset_quad(OUTER, (-margen,) * 4)


def inner_quad():
    return offset_quad(OUTER, BISEL)
