# Conexiones y alimentación

## Tabla de pines ESP32 ↔ L298N

| ESP32 (GPIO) | L298N | Función |
|---|---|---|
| 25 | ENA | PWM velocidad lado **izquierdo** |
| 26 | IN1 | Dirección izq. (A) |
| 27 | IN2 | Dirección izq. (B) |
| 32 | ENB | PWM velocidad lado **derecho** |
| 33 | IN3 | Dirección der. (A) |
| 13 | IN4 | Dirección der. (B) |
| GND | GND | **Tierra común (obligatoria)** |
| 18 | — | Señal servo 1 (opcional) |
| 19 | — | Señal servo 2 (opcional) |

> **Quita los jumpers** que vienen puestos en ENA y ENB del L298N; si no, el PWM no tiene efecto (siempre a máxima velocidad).

Pines evitados a propósito: GPIO 0, 2, 12, 15 (pines de arranque/*strapping*) y 34–39 (solo entrada).

## Motores

```
 L298N OUT1 ─┬─ Motor delantero izq. (+)      L298N OUT3 ─┬─ Motor delantero der. (+)
             └─ Motor trasero izq.   (+)                  └─ Motor trasero der.   (+)
 L298N OUT2 ─┬─ Motor delantero izq. (−)      L298N OUT4 ─┬─ Motor delantero der. (−)
             └─ Motor trasero izq.   (−)                  └─ Motor trasero der.   (−)
```

Los dos motores de cada lado van **en paralelo**. Si en la prueba una rueda de un mismo lado gira contraria a la otra, invierte los cables **solo de ese motor**. Si todo un lado gira al revés, cambia `INVERTIR_IZQ`/`INVERTIR_DER` en el código.

## Alimentación (recomendada)

```
 Portapilas 4×AA (+) ──[interruptor]── L298N "12V"
 Portapilas 4×AA (−) ───────────────── L298N GND ──┐
                                                   ├── GND común
 Powerbank USB ── cable USB ── ESP32 ── GND ───────┘
```

- **No** uses el pin "5V" del L298N para alimentar el ESP32 con solo 4 pilas: su regulador necesita ≥ 7 V.
- Si consigues 6×AA o 2×18650 (≥ 7 V): puedes dejar el jumper "5V EN" puesto y llevar `5V` del L298N → pin `VIN`/`5V` del ESP32. Aun así un powerbank aparte es más estable.
- **Nunca** conectes USB de la laptop y `VIN` externo al mismo tiempo.

## Servos (opcional)

| Servo SG90 | Conexión |
|---|---|
| Marrón | GND común |
| Rojo | 5 V (del powerbank o un regulador; **no** del pin 3V3) |
| Naranja | GPIO 18 (servo 1) / GPIO 19 (servo 2) |

## Tabla de verdad del puente H (un lado)

| IN1 | IN2 | ENA (PWM) | Motor |
|---|---|---|---|
| 1 | 0 | duty | Adelante a `duty/255` de velocidad |
| 0 | 1 | duty | Atrás |
| 0 | 0 | x | Libre / alto |
| 1 | 1 | x | Freno |
