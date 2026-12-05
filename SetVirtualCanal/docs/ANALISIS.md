# Análisis del set virtual VSS 9B WIDE

Origen: virtualstudiosets.com (pack "9B WIDE"). Ubicación en el repo: `SetVirtualCanal/vss-9b-wide/`.

## 1. Qué es

Estudio de noticiero virtual por capas, con una sala de fondo azul, plata y negro, tres pantallas y un escritorio central. El formato es una carpeta con `config.xml` más imágenes, el que usan los sets virtuales de vMix (`<virtualSet>`, `<input>`, `<zoom>`).

**Regla importante:** `config.xml` referencia las imágenes por nombre, sin subcarpetas. Por eso los archivos tienen que quedar todos juntos en `vss-9b-wide/`. Si se reorganizan en subcarpetas, el set deja de cargar.

## 2. Capas (de atrás hacia adelante)

Las coordenadas son normalizadas: centro `0,0`, `x` negativo a la izquierda, `y` positivo hacia arriba.

| # | Capa | Archivo | Tamaño | Posición / zoom | Reemplazable |
|---|------|---------|--------|-----------------|--------------|
| 1 | Skyline (ciudad) | `VSS9B-skyline-example.jpg` | 3840×2160 | y 0.045, zoom 0.65 | Sí |
| 2 | Midground (sala) | `VSS9B-midground-w.png` | 3840×2160 | 0,0, zoom 1 | No (la ventana central es transparente: ahí se ve el skyline) |
| 3 | Pantalla 1 (izq.) | `screen1.png` + mapa `VSS9B-screen1-UV-w.png` | 1920×1080 / 1152×1080 | x −0.7, zoom 0.3×0.5 | Sí |
| 4 | Marco pantalla 1 | `VSS9B-screen1-surround-w.png` | 1152×1080 | igual que 3 | No |
| 5 | Pantalla 2 (der.) | `screen2.png` + mapa `VSS9B-screen2-UV-w.png` | 1920×1080 / 1152×1080 | x +0.7, zoom 0.3×0.5 | Sí |
| 6 | Marco pantalla 2 | `VSS9B-screen2-surround-w.png` | 1152×1080 | igual que 5 | No |
| 7 | Conductor (talent A) | `talentA-w.png` (variante `talentA2-w.png`, busto más cerrado) | 1920×1080 | y 0.12, zoom 0.28 | Sí |
| 8 | Escritorio | `VSS9B-desk-w.png` | 3840×1080 | y −0.5, zoom 1×0.5 | No |
| 9 | Pantalla 3 (frente del escritorio) | `screen3.png` + mapa `VSS9B-screen3-UV-w.png` | 1920×1080 / 768×1080 | y −0.5, zoom 0.2×0.5 | Sí |
| 10 | Marco pantalla 3 | `VSS9B-screen3-surround-w.png` | 768×1080 | igual que 9 | No |

La capa 2 está entre paréntesis en `config.xml` (`(2. Midground)`), y no tiene `dynamic`.

**Los mapas UV** son rampas rojo/verde que le dicen al software cómo deformar la imagen de cada pantalla (perspectiva). Son archivos técnicos, no se editan. Lo que sí se cambia es `screen1.png`, `screen2.png` y `screen3.png`: hoy son placeholders negros con un número y la marca de agua.

**Planos de cámara (`<zoom>`):** Close Up (2×), Medium Shot (1.5×), Full (1×) y Custom (1×, libre).

## 3. Lo que hay que personalizar para el canal

1. **Pantallas 1, 2 y 3:** hoy dicen "1", "2", "3" con `virtualstudiosets.com`. Todas se reemplazan en 1920×1080.
2. **Skyline:** hoy es la ciudad de ejemplo con la placa "YOUR SHOW", en 3840×2160. Se puede cambiar por una imagen o un video propio.
3. **Conductor:** `talentA` es una silueta azul con fondo gris, para chroma. En producción entra la cámara en vivo.
4. **Marca de agua:** las imágenes de ejemplo llevan `virtualstudiosets.com`. Los marcos, el escritorio y la sala están limpios.

## 4. Fortalezas y límites del diseño

- **Fortalezas:** composición simétrica y sobria, con paleta fría que cuadra con cualquier marca azul; tres pantallas con buen peso visual (dos laterales y una frontal, ideal para gráficos o clima); resolución 4K.
- **Límites:** el color azul y plata es fijo, está horneado en la sala y no se cambia por configuración. La sala es estática y no hay variante nocturna ni de otro color. Con `talentA` el plano pensado es un solo conductor. El set es muy "noticiero", y para una radio con video quizás convenga bajar la formalidad con los contenidos de las pantallas.

## 5. Preguntas abiertas

- ¿Se va a usar en vMix u otro software? Esto define si el `config.xml` sirve tal cual.
- ¿Qué se muestra en cada pantalla: logo, hora y clima, titulares, video en vivo?
- ¿Cuál es el nombre y la identidad del canal (logo, colores, tipografía)?
- ¿Se mantiene azul y plata, o hace falta una variante en los colores de la marca?
- Licencia de uso del pack: hay que confirmarla con virtualstudiosets.com porque el repo es público.
