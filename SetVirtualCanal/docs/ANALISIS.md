# Análisis del set virtual VSS 9B WIDE

> **Estado:** el set ya fue modificado (ver sección 0). Las secciones 1 a 5 describen el set original.

## 0. Cambios hechos sobre el original

### Cambio 1: monitores 1 y 2 reemplazados por un TV de pie

Se quitaron los dos monitores de las paredes laterales y se agregó un solo televisor de pie, con base de ruedas, de frente a la cámara. Está a la derecha del conductor A, más alto que el escritorio y por detrás de él, separado del recuadro azul del conductor (vista previa: `docs/vista-previa.png`).

- **Es el antiguo "Screen 1":** conserva sus nombres de archivo y su rol de entrada dinámica de vMix, con mapa UV. Capas `3. Screen 1 (TV de pie)` (`screen1.png` con mapa `VSS9B-screen1-UV-w.png`) y `4. Screen 1 edge (TV de pie)` (`VSS9B-screen1-surround-w.png`).
- **Posición:** `x=0.453125`, `y=-0.018519`, zoom `0.166667 × 0.416667` (capa de 640×900 px sobre el lienzo 4K). Va antes del escritorio en el orden de capas, así que el escritorio le tapa la base y las ruedas, y queda a la vista el pie y la pantalla.
- **Pantalla del TV:** 560×315 px dentro de la capa, relación 16:9. Se alimenta con una entrada de 1920×1080, igual que las pantallas originales.
- **Mapa UV:** PNG RGBA de 16 bits, con R = posición horizontal y G = vertical, el mismo formato que los mapas originales. La pantalla es plana y de frente, sin perspectiva.
- **Capas renumeradas:** `5. Talent A`, `6. Desk`, `7. Screen 3` y `8. Screen 3 edge`. Siguen siendo las mismas imágenes, solo cambió el número en el nombre.
- **Archivos eliminados:** los de la pantalla 2 y el `screen1.png` original (con marca de agua). Siguen en el historial de git (commit `5582ed1`).
- **Cómo se generó:** `tools/generar_tv_de_pie.py` genera el marco, el mapa UV, el contenido de ejemplo, la vista previa y la miniatura. Se puede volver a correr para ajustar tamaño o posición (constantes al inicio del script).
- **Sin probar en vMix:** el set se armó y se verificó con una composición propia hecha según `config.xml`, pero no se abrió en vMix. Falta confirmar que la pantalla del TV se vea derecha y que la posición coincida.

### Cambio 2: paredes laterales de caoba

El azul de las paredes laterales se reemplazó por madera de caoba a partir de la textura de referencia que mandaste (vista previa: `docs/vista-previa.png`).

- **Paneles:** los 2 paneles azules de cada pared (4 en total) son ahora madera. Va en perspectiva, con la veta en el sentido de la pared. Cada sección del panel tiene una tabla distinta, y las juntas verticales quedaron en el mismo lugar que las del original. La luz, las sombras y el reflejo de los focos del panel original se conservaron sobre la madera, como brillo de barniz.
- **Piso:** los reflejos azules difusos a ambos lados pasaron a un reflejo caoba, con el mismo difuminado.
- **Paneles blancos:** el resplandor lavanda que dejaba el azul se entibió a blanco cálido.
- **Sin cambios:** marcos, ventana, escritorio, el neón azul de la tarima y su reflejo en el piso, y la línea azul sobre la ventana.
- **Archivo modificado:** `vss-9b-wide/VSS9B-midground-w.png`. El original quedó en `originales/VSS9B-midground-w.original.png`.
- **Cómo se generó:** `tools/generar_paredes_madera.py`. Los parámetros de color, brillo y veta están al inicio del script.
- **Límite de calidad:** la textura de referencia es de 612×408 px. Para cubrir paneles de ~900 px se amplió y se le agregó veta fina sintética, así que de cerca se ve menos nítida que una textura propia en alta resolución. Con una foto de madera de 3000 px o más el resultado mejoraría bastante.
- **Licencia:** la textura de referencia parece de un banco de imágenes. No se subió al repo (está en `.gitignore`), pero el resultado deriva de ella. Hay que confirmar que se pueda usar así.

### Cambio 3: escritorio de madera con televisor embutido

El escritorio pasó a madera, sin luces de neón y con un televisor embutido en el frente (vista previa: `docs/vista-previa.png`). Se **re-texturizó el render original** en lugar de redibujarlo, así que la perspectiva, las sombras y los reflejos son los del set.

- **Roble claro:** la tapa, el frente curvo central y los listones que antes eran neón azul (ahora listones embutidos con una sombra suave arriba, sin luz).
- **Caoba oscura:** la estructura de las alas (pilares y estantes), el zócalo y la base, la misma madera de las paredes laterales. Así hay una mezcla de dos maderas: clara y oscura.
- **Sin neón:** se quitaron las luces azules del escritorio y su resplandor. Los reflejos azules que dejaban en el piso pasaron a un reflejo cálido tenue.
- **Televisor embutido (pantalla 3):** mismo hueco y mismo mapa UV, por lo que no cambia nada para vMix. Se redibujó el marco como un bisel negro fino con una sombra suave que lo hace ver hundido en la madera. La veta del frente sigue la curva del escritorio.
- **Color del roble:** salió de tu textura de referencia (tono dorado), llevado a un roble claro más natural. La veta es propia y sale de la caoba de referencia.
- **La textura de roble que mandaste no se usó como imagen:** tiene la marca de agua de Vecteezy repetida por toda la superficie, que se habría visto sobre el escritorio. Para usar la veta real de esa foto hace falta la versión sin marca de agua.
- **`screen3.png` nuevo:** el original traía la marca de `virtualstudiosets.com`. El nuevo es un placeholder propio.
- **Archivos modificados:** `VSS9B-desk-w.png`, `VSS9B-screen3-surround-w.png` y `screen3.png`. Los originales quedaron en `originales/`.
- **Cómo se generó:** `tools/generar_escritorio_madera.py`. Color, contraste de la veta y brillo del barniz están al inicio del script.
- **Límite:** las alas siguen siendo la forma original (estantes apilados). Cambiar su diseño de fondo requiere redibujarlas.

## 1. Qué es (set original)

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
