# Carrito controlado por gestos de la mano con visión FPV

Proyecto del curso de **Electrónica Digital** (5.º ciclo).

## 1. Idea en una frase

La cámara de la laptop mira mi mano; según hacia dónde la muevo (arriba, abajo, izquierda, derecha y diagonales), la laptop le manda una orden por WiFi a un **ESP32** montado en un carrito, que mueve los motores con un **puente H L298N**. Encima del carrito va un **celular** que transmite video en vivo a la laptop, así manejo el carrito "en primera persona" sin verlo directamente.

## 2. Materiales disponibles

| Material | Cantidad | Uso en el proyecto |
|---|---|---|
| ESP32 (DevKit) | 1 | Cerebro del carrito: recibe órdenes por WiFi y genera las señales PWM/dirección |
| Puente H L298N | 1 | Driver de potencia de los motores (2 canales: lado izquierdo y lado derecho) |
| Motorreductores DC + llantas | 4 + 4 | Tracción. Se cablean de 2 en 2 en paralelo por lado (tracción diferencial, tipo "tanque") |
| Micro servos 9g (SG90) | 2 | Opcional / fase extra (ver §8). **No** soportan el peso del A50 (~170 g) |
| Pilas AA 1.5 V | 4 | Alimentación de motores (6 V nominal). Insuficientes por sí solas, ver §6 |
| Samsung Galaxy A50 | 1 | Cámara del carrito: transmite video por WiFi (app *IP Webcam*) |
| Laptop Windows 11 (i5-12450HX, 24 GB) | 1 | Visión por computador (webcam + MediaPipe), envía órdenes, muestra el video |

### Lo que falta conseguir (barato)

- **Powerbank USB pequeño** (o 2 pilas 18650 + regulador) para el ESP32 → **muy recomendado**.
- Portapilas 4×AA (o mejor 6×AA para que los motores tengan más fuerza).
- Cables dupont macho-hembra, interruptor ON/OFF, cinta doble contacto / bridas.
- Soporte de celular (clip de selfie o impreso) atornillado/pegado al chasis.
- Chasis 4WD (si no viene con los motores).

## 3. Arquitectura

```
          ┌──────────────── Laptop (Windows 11) ────────────────┐
 Mano ──▶ │ Webcam → OpenCV → MediaPipe Hands → "joystick" →    │
          │ dirección (N, NE, E, … , STOP) + velocidad          │
          │        │                                  ▲         │
          │        │ UDP :4210  "N 200"               │ HTTP    │
          │        ▼                                  │ MJPEG   │
          └────────┼──────────────────────────────────┼─────────┘
                   │           Red WiFi 2.4 GHz       │
                   │   (hotspot del celular o router) │
          ┌────────▼────────┐                ┌────────┴────────┐
          │      ESP32      │                │  Samsung A50    │
          │ (en el carrito) │                │  app IP Webcam  │
          └────────┬────────┘                │ (en el carrito) │
                   │ PWM + IN1..IN4          └─────────────────┘
             ┌─────▼─────┐
             │   L298N   │──▶ 2 motores izq. + 2 motores der.
             └───────────┘
```

**Aclaración importante:** el ESP32 **no** necesita conectarse al celular para el video. El celular se conecta a la misma red WiFi y la laptop lee el video **directamente** del celular. El ESP32 solo recibe órdenes de movimiento. Así el ESP32 no se satura (no puede reenviar video fluido).

### ¿Por qué WiFi y por qué UDP?

- **WiFi**: sí, es lo correcto. El ESP32 tiene WiFi integrado (solo **2.4 GHz**) y el celular también.
- **UDP** en vez de HTTP/TCP: los comandos se mandan ~20 veces por segundo; si se pierde uno no importa porque llega el siguiente. UDP tiene menos latencia que abrir conexiones HTTP.
- **Failsafe**: si el ESP32 deja de recibir comandos por más de 500 ms, **frena** solo (por si se cae el WiFi o se cierra el programa).

### Red recomendada: hotspot del celular

El A50 comparte internet (hotspot en **2.4 GHz**) y a esa red se conectan **la laptop y el ESP32**. Ventajas: funciona en cualquier lugar (aula, casa), sin depender del WiFi de la universidad (que suele bloquear tráfico entre dispositivos). Con el hotspot activo el celular igual puede transmitir video con IP Webcam.

> La IP `10.251.63.149` que anotaste es la que tiene el celular en la red actual; cambiará en el hotspot. La dirección `fe80::…` es IPv6 *link-local* y no la usaremos. Siempre leer la IP que muestra la app IP Webcam en pantalla.

## 4. Visión: ¿OpenCV o Machine Learning?

Las dos cosas, cada una en su rol:

- **OpenCV**: captura la webcam, dibuja en pantalla, lee el video del celular.
- **MediaPipe Hand Landmarker (Google)**: modelo de *machine learning* ya entrenado que encuentra **21 puntos** de la mano en cada imagen. No hay que entrenar nada para empezar.
- **Nuestra lógica ("joystick virtual")**: tomamos el centro de la palma, medimos cuánto se alejó del centro de la imagen y en qué ángulo → eso da 8 direcciones + velocidad. **Puño cerrado = freno.**

Más detalle y repos de referencia en [docs/gestos_y_vision.md](docs/gestos_y_vision.md).

## 5. Mapeo de gestos → movimiento

| Posición de la mano (respecto al centro) | Código | Motores izq / der |
|---|---|---|
| Centro (zona muerta) o mano no detectada | `X` | 0 / 0 (alto) |
| Puño cerrado | `X` | 0 / 0 (freno) |
| Arriba | `N` | + / + (avanza) |
| Abajo | `S` | − / − (retrocede) |
| Derecha | `E` | + / − (gira en su eje a la derecha) |
| Izquierda | `W` | − / + (gira en su eje a la izquierda) |
| Arriba‑derecha | `NE` | + / +40 % (avanza curvando a la derecha) |
| Arriba‑izquierda | `NW` | +40 % / + |
| Abajo‑derecha | `SE` | − / −40 % |
| Abajo‑izquierda | `SW` | −40 % / − |

La **velocidad** es proporcional a qué tan lejos está la mano del centro.

## 6. Alimentación (punto crítico)

- 4×AA = 6 V nominal, bajo carga ~4.8–5 V. El L298N "se come" ~1.5–2 V → a los motores llegan ~3–4 V: **se moverán, pero lento**.
- El regulador de 5 V del L298N necesita ≥ 7 V de entrada → **con 4 AA no alimenta bien al ESP32**. Si el ESP32 se reinicia cuando arrancan los motores, es por esto (*brownout*).
- **Solución recomendada:**
  - Motores: portapilas AA → `12V` del L298N (el nombre del borne es solo nominal).
  - ESP32: powerbank USB al puerto micro‑USB/USB‑C.
  - **GND común** entre L298N y ESP32 (obligatorio).
- Mejora: 6×AA (9 V) o 2×18650 (7.4 V) para motores.

Diagrama de pines completo en [docs/conexiones.md](docs/conexiones.md).

## 7. Plan de trabajo por fases

Cada fase se prueba **sola** antes de pasar a la siguiente.

### Fase 0 — Preparar herramientas
- [ ] Instalar Arduino IDE 2 + soporte ESP32 (Espressif, core **3.x**).
- [ ] Instalar `uv` (ya está) y correr `uv sync` dentro de `laptop/`.
- [ ] Instalar **IP Webcam** en el A50 (Play Store).

### Fase 1 — Motores sin WiFi
- [ ] Armar chasis: 2 motores izq. en paralelo a OUT1/OUT2, 2 der. a OUT3/OUT4.
- [ ] Cablear L298N ↔ ESP32 (quitar los jumpers de ENA/ENB).
- [ ] Cargar `esp32/prueba_motores/` y probar con el Monitor Serie (`w a s d x`).
- [ ] Si un lado gira al revés, invertir sus cables en OUT (o la constante en el código).

### Fase 2 — ESP32 por WiFi
- [ ] Copiar `secrets.example.h` → `secrets.h` con el nombre y clave del hotspot.
- [ ] Cargar `esp32/carrito/`; ver en Monitor Serie la IP asignada.
- [ ] Desde la laptop: `uv run main.py --teclado --sin-video` y manejar con WASD.
- [ ] Verificar el failsafe: cerrar el programa → el carrito frena.

### Fase 3 — Gestos
- [ ] `uv run main.py --sin-video`: comprobar que detecta la mano y la dirección en pantalla.
- [ ] Ajustar `zona_muerta` y `radio_max` en `config.toml` a gusto.

### Fase 4 — Video FPV
- [ ] Abrir IP Webcam → *Iniciar servidor*; anotar la URL (`http://IP:8080`).
- [ ] Ponerla en `config.toml` → `video_url = "http://IP:8080/video"`.
- [ ] Bajar resolución en la app (640×480, calidad ~50 %) para menos retraso.
- [ ] `uv run main.py`: pantalla dividida webcam | cámara del carrito.

### Fase 5 — Integración y presentación
- [ ] Montar celular, baterías y ESP32 firmes en el chasis.
- [ ] Prueba de recorrido (circuito con conos) solo mirando el video.
- [ ] Medir latencia aproximada (gesto → movimiento) para el informe.
- [ ] Preparar diagrama de bloques, esquemático y video demo.

### Fase extra (si sobra tiempo)
- Servos: mover un "brazo" / bandera / pinza con la **segunda mano** o con un gesto (pulgar arriba). El firmware ya acepta el comando `P <ángulo>`.
- Clasificador propio de gestos (entrenar con tus datos, ver docs).
- Mostrar en pantalla voltaje de baterías (divisor resistivo → ADC del ESP32).

## 8. Relación con Electrónica Digital (para el informe)

- **PWM**: control de velocidad con el periférico LEDC del ESP32 (1 kHz, 8 bits → 0–255).
- **Lógica de control del puente H**: tabla de verdad IN1/IN2 → adelante / atrás / freno.
- **Comunicación digital**: WiFi 802.11 + UDP, protocolo de texto propio (`N 200`).
- **Máquina de estados / temporizador**: failsafe por *timeout* con `millis()`.
- **Niveles lógicos**: ESP32 a 3.3 V controla entradas del L298N (umbral alto ≈ 2.3 V → compatible).
- **Señal de servo**: PWM de 50 Hz con pulso de 0.5–2.5 ms.

## 9. Estructura del repositorio

```
pry_ED/
├── CONTEXTO.md                ← este archivo (contexto + plan)
├── README.md                  ← cómo ejecutar, paso a paso
├── docs/
│   ├── conexiones.md          ← pines, cableado, alimentación
│   ├── red_y_video.md         ← hotspot, IP Webcam, protocolo UDP
│   └── gestos_y_vision.md     ← cómo funciona MediaPipe + repos de referencia
├── esp32/
│   ├── prueba_motores/prueba_motores.ino   ← Fase 1 (sin WiFi)
│   └── carrito/
│       ├── carrito.ino                     ← firmware final
│       └── secrets.example.h               ← plantilla WiFi
└── laptop/                    ← proyecto Python (uv)
    ├── pyproject.toml
    ├── config.toml
    ├── main.py                ← programa principal
    ├── gestos.py              ← mano → dirección
    ├── red.py                 ← envío UDP + descubrimiento del ESP32
    └── video_celular.py       ← lectura del video del A50
```

## 10. Riesgos y soluciones rápidas

| Problema | Causa probable | Solución |
|---|---|---|
| ESP32 se reinicia al arrancar motores | Caída de voltaje | Alimentar ESP32 aparte (powerbank), GND común |
| Motores zumban pero no giran | Poco voltaje / PWM bajo | Subir `vel_min` en config, más pilas |
| ESP32 no se conecta | Red de 5 GHz o WiFi con portal | Hotspot en 2.4 GHz, sin portal cautivo |
| Laptop no encuentra el ESP32 | Firewall de Windows / red universitaria | Usar hotspot; permitir Python en el firewall; poner IP fija en config |
| Video con mucho retraso | Resolución alta | 640×480, calidad 50 %, el programa siempre muestra el último frame |
| Detección de mano inestable | Poca luz / fondo con piel | Buena luz frontal, fondo liso |
