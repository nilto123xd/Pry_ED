# Cómo funciona la visión: OpenCV + Machine Learning

## Resumen

| Pieza | Qué hace | ¿Es ML? |
|---|---|---|
| **OpenCV** | Abrir la webcam, voltear la imagen, dibujar, mostrar ventanas, leer el video del celular | No, es procesamiento de imágenes clásico |
| **MediaPipe Hand Landmarker** | Encontrar la mano y sus **21 puntos** (muñeca, nudillos, puntas…) | **Sí**: redes neuronales ya entrenadas por Google |
| **Nuestra lógica** (`gestos.py`) | Convertir esos puntos en dirección + velocidad + freno | No, es geometría (ángulos y distancias) |

Así no hay que entrenar nada para empezar, pero sí se usa ML real y puedes explicarlo en el informe.

## Los 21 puntos de la mano

```
        8   12  16  20      ← puntas
        |   |   |   |
        7   11  15  19
        |   |   |   |
        6   10  14  18      ← articulación media (PIP)
   4    |   |   |   |
   3    5 — 9 — 13— 17      ← nudillos (MCP)
    2    \          /
     1 ——— 0 ——————         ← 0 = muñeca
```

MediaPipe internamente usa **dos modelos**: uno detecta *dónde* está la palma (caja), y otro estima los 21 puntos dentro de esa caja. Luego sigue la mano entre frames para no tener que detectarla desde cero cada vez (por eso usamos `RunningMode.VIDEO`).

## El "joystick virtual"

1. **Centro de la palma** = promedio de los puntos 0, 5, 9, 13, 17.
2. **Suavizado exponencial**: `palma = a·anterior + (1−a)·nueva` → menos temblor.
3. Vector desde el centro de la imagen: `dx`, `dy` (y hacia arriba positivo).
4. **Distancia** `r = √(dx²+dy²) / (alto/2)`.
   - `r < zona_muerta` → **alto** (descansas la mano en el centro).
   - si no, velocidad = interpolación lineal entre `vel_min` y `vel_max` hasta `radio_max`.
5. **Ángulo** `θ = atan2(dy, dx)` → se divide el círculo en 8 sectores de 45°:
   `round(θ/45) mod 8` → `E, NE, N, NW, W, SW, S, SE`.
6. **Puño = freno**: un dedo está doblado si su punta está más cerca de la muñeca que su articulación media. 3 o más dedos doblados → puño. Este criterio funciona aunque gires la mano.

La imagen se voltea (efecto espejo) antes de procesar, para que mover la mano a tu derecha sea "derecha" en pantalla.

## Seguridad en el diseño

- El programa **arranca en PAUSA**; hay que presionar ESPACIO para activar.
- Si no se ve la mano → se manda `X 0` (alto).
- Si se cierra el programa → se manda `X 0` tres veces.
- Si se corta el WiFi → el failsafe del ESP32 frena a los 500 ms.

## Repos y recursos para aprender (o ampliar)

- **MediaPipe Hand Landmarker (oficial)** — documentación y modelo que usamos:
  https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker
- **Kazuhito00/hand-gesture-recognition-using-mediapipe** — clasificador de gestos con MediaPipe + una pequeña red neuronal que **tú entrenas** con tus propios gestos (guardas ejemplos con el teclado y entrenas en un notebook). Ideal para la fase extra. Hay una traducción al inglés en *kinivi/hand-gesture-recognition-mediapipe*.
- **MediaPipe Gesture Recognizer** — modelo oficial que ya reconoce 7 gestos (puño, palma abierta, pulgar arriba, "V", etc.) y permite reentrenar con *Model Maker*.
- **OpenCV clásico (sin ML)**: segmentación por color de piel + contornos + *convexity defects* para contar dedos. Interesante para comparar en el informe: es más frágil ante luz y fondo, por eso elegimos MediaPipe.

## Ideas para ampliar

- Segunda mano: altura de la mano izquierda → ángulo del servo (`carrito.servo(1, ángulo)`).
- Gesto "pulgar arriba" = bocina/LED.
- Reemplazar las 8 direcciones por control **proporcional continuo** (mandar velocidad izq./der. directamente) para curvas suaves.
