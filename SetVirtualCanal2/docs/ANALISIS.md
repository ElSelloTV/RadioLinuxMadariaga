# Set virtual "Estudio Broadcast" (proyecto nuevo)

Proyecto aparte de `SetVirtualCanal/` (el set VSS 9B WIDE con todo su trabajo anterior, que quedó intacto). Parte de la foto de un estudio real, le quita los sillones y le pone un escritorio nuevo, con la pantalla de la derecha como entrada de vMix (vista previa: `docs/vista-previa.png`).

## Qué se hizo

- **Plancha del estudio** (`estudio-limpio-w.png`, 1920×1080): la foto original (1500×1000, 3:2) recortada a 16:9 (se pierde un poco de techo) y ampliada 1,28×. Se quitaron los dos sillones y sus sombras; el resto es la foto tal cual.
- **Screen 1:** el panel luminoso de la derecha es una capa dinámica con mapa UV (`screen1-UV-w.png`, PNG RGBA de 16 bits, R = x, G = y). El UV sigue la perspectiva real del panel, así que cualquier entrada de vMix se ve inclinada como la pantalla original. Reemplaza al logo "Broadcasting Experts".
- **Conductor A:** la misma capa de talento del set anterior (`talentA-w.png`), sin la marca de agua, centrada detrás del escritorio y escalada a la perspectiva de la foto.
- **Escritorio nuevo** (`escritorio-w.png`): óvalo azul satinado con tapa de tela oscura, banda de acrílico sobre postes de acero, y base con zócalo negro, como el de tu referencia. **El frente que ve la cámara es cóncavo, como en la foto, y la espalda (lado del conductor) es recta.** Está modelado en 3D y renderizado con Mitsuba 3 (path tracing), con la cámara de la foto. Incluye sombra de contacto sobre el piso.

## Capas de vMix (lienzo de referencia 1920×1080)

| # | Capa | Archivo | Dinámica |
|---|------|---------|----------|
| 1 | Estudio | `estudio-limpio-w.png` | No |
| 2 | Screen 1 | `screen1.png` con mapa `screen1-UV-w.png` | Sí |
| 3 | Screen 1 vidrio | `screen1-vidrio-w.png` | No |
| 4 | Talent A | `talentA-w.png` (x −0,0125; y 0,0287; zoom 0,316) | Sí |
| 5 | Escritorio | `escritorio-w.png` | No |

Los planos de cámara (`Close Up`, `Medium Shot`, `Full`, `Custom`) son los mismos del set anterior. Todos los archivos están juntos en `estudio-broadcast/` porque `config.xml` los llama por nombre.

## Cómo se obtuvo la perspectiva

La foto se tomó con una cámara nivelada (las verticales no convergen), así que se supuso horizonte en el centro. La escala sale de los sillones: unos 252 px/m a 5 m, lo que da una focal de ~1260 px (campo de visión horizontal de ~62°) y una altura de cámara de ~1,21 m. El escritorio, de ~3,2 m de largo y 0,76 m de alto, se renderizó con esa cámara y apoya sobre el piso de la foto.

**Posición del escritorio y de A:** el escritorio (y el conductor A, centrado sobre él) está corrido unos 140 px del lienzo hacia la izquierda respecto de donde estaban los sillones: su centro queda en x ≈ 741 de la foto (≈ 948 del lienzo, el centro del cuadro). Así la pantalla 1 queda con aire a la derecha del conductor. Constantes: `CENTRO_X_FOTO` en `tools/render_escritorio_curvo.py` y `A_CENTRO_X` en `tools/generar_capas.py`. La pared que quedó a la vista detrás del antiguo sillón derecho se reconstruye en `tools/limpiar_estudio.py` repitiendo en espejo la tira limpia del panel ondulado.

**Pantalla 1 amurada (sin pie):** se eliminó el poste azul que sostenía el panel luminoso, así que parece fijado a la pared. Se borra en `tools/limpiar_estudio.py` clonando el panel ondulado real de la derecha del poste (la franja x 1226–1262 de la foto, con el tono igualado por fila). **Orden de capas (vMix):** 1 Estudio → 2 Screen 1 → 3 Talent A → 4 Escritorio. Screen 1 siempre queda detrás de A; al ponerle chroma al talent (azul o verde) se ve la pantalla por detrás. Se probó moviendo A delante de la pantalla.

**Pared y piso a la derecha del escritorio (reconstruidos):** el panel ondulado real (x ≥ 1272 de la foto) se proyecta hacia la izquierda, reflejado y alineado con la línea de base de la pared (así las ondas siguen la misma curvatura), con el tono de cada fila tomado del panel real y una rampa hacia el gris de la pared de la izquierda. El piso bajo la pared se vuelve a sintetizar tomando el piso real a la misma distancia de la base, y el cable negro se prolonga hasta perderse detrás del escritorio. Todo está en `reconstruir_zona_derecha()` de `tools/limpiar_estudio.py`. Luego se recompone el escritorio con `python3 -I tools/render_escritorio_curvo.py --reusar`.

**Pantalla 1 como televisor (sin marco luminoso):** el marco blanco grueso y el borde azul se reemplazaron por un televisor de pared de bisel fino (6–8 px) en grafito, con un filo apenas más claro arriba/izquierda, labio oscuro alrededor del vidrio y una sombra de contacto suave sobre la pared. La pantalla creció hasta casi todo el contorno anterior (el área de imagen pasó de 435×~290 a ~483×~300 px del lienzo), por eso no hizo falta reconstruir pared alrededor. El bisel se pinta en la placa (`poner_tv()` en `tools/limpiar_estudio.py`) y la geometría vive en `tools/geometria_pantalla.py` (contorno `OUTER`, ancho de bisel `BISEL`), compartida con `generar_capas.py`, que calcula de ahí el mapa UV. Sin entrada de vMix, el vidrio se ve negro apagado.

**Capa de vidrio (nueva, capa 3):** `screen1-vidrio-w.png` va encima de la pantalla dinámica y debajo del conductor. Agrega un reflejo muy leve del estudio (una banda diagonal y un tenue velo arriba) y oscurece suavemente los bordes junto al bisel, para que la página web, el video o la nota parezcan estar detrás de un cristal. Es estática y no necesita configuración; si se prefiere el contenido sin ningún efecto, basta con apagar esa capa en vMix.

**Repisa y pilar sobre el borde del escritorio:** detrás de los sofás había una repisa blanca con una línea azul y, a su izquierda, un pilar iluminado. Al quitar los sofás esa franja había quedado borrosa justo encima del escritorio. `reconstruir_repisa()` de `tools/limpiar_estudio.py` la rehace: el pilar y el panel de la izquierda se prolongan en vertical con su tendencia de luz, y la repisa se clona fila por fila de su tramo limpio a la derecha del sofá (incluida la línea azul).

**Escalado del fondo (opcional):** `para-escalar/estudio-base-1920x1080.png` es el fondo sin el televisor ni el logo. Se escala con un reescalador (Upscayl, 2x) y se reincorpora con `python3 -I tools/limpiar_estudio.py --escalado <archivo>`: baja a 1920×1080 con Lanczos (el sobremuestreo da nitidez real) y repinta televisor y logo encima.

**Logo del canal en el esmerilado:** el logo (`originales/logo-sello-tv.png`) está "ploteado" por detrás del vidrio esmerilado derecho, el más cercano a la pantalla 1 (lienzo x 1022–1181, y 338–573; centro 1101,456; 150 px de alto). Se compone como un vinilo claro visto a través del vidrio: borde levemente difuminado, halo muy tenue, brillo modulado por la luz que ya recibe ese tramo del panel (los focos lo iluminan) y el grano del esmerilado se sigue viendo encima. Va horneado en `estudio-limpio-w.png`, por debajo del conductor A. Para cambiar tamaño o posición: constantes `LOGO_CENTRO` y `LOGO_ALTO` en `tools/limpiar_estudio.py` y volver a correr `limpiar_estudio.py` y `generar_capas.py`.

## Scripts (`tools/`)

- `limpiar_estudio.py`: quita los sillones (pared: clonado y fusión de Poisson; piso: degradado entre el piso limpio de los costados + veta de las tablas clonada de la misma altura).
- `render_escritorio_curvo.py`: modelo 3D y render del escritorio. `--spp 360` (unos 7 minutos en 4 núcleos); `--reusar` recompone sin volver a renderizar.
- `generar_capas.py`: mapa UV, placeholder de la pantalla, conductor A, `config.xml`, miniatura y vista previa.

Requieren `numpy`, `Pillow` (con soporte AVIF), `opencv-contrib-python-headless`, `shapely`, `mapbox-earcut` y `mitsuba`.

## Límites

- **Resolución:** es una foto de 1500×1000, así que no hay más detalle que ese. A 1920×1080 es casi nativa; en 4K se vería blanda.
- **Detrás del escritorio:** el piso y la pared que tapaban los sillones son una reconstrucción. A la vista queda bien, pero detrás del escritorio hay zonas aproximadas, por lo que conviene no sacar la capa del escritorio.
- **Perspectiva:** es una estimación a partir de la foto, no una calibración medida. Si el escritorio se ve apoyado demasiado arriba o abajo, o el conductor muy grande o chico, se ajusta en `render_escritorio_curvo.py` (altura de cámara y escala) y en `generar_capas.py` (posición y zoom de A).
- **Iluminación:** la del escritorio es una aproximación de la luz del estudio, no del entorno exacto. No se abrió en vMix.
- **Derechos de autor:** la foto del estudio y la del escritorio de referencia son de terceros y están dentro del repo (por decisión tuya); el escritorio renderizado es un modelo propio inspirado en la referencia.

## Originales (`originales/`)

`estudio-broadcast-original.avif` (foto del estudio), `escritorio-referencia.webp` (foto del escritorio), `estudio-sin-sillones-foto.png` (foto sin recortar, sin sillones) y `talentA-w.original.png` (conductor A del set anterior, con su marca de agua).
