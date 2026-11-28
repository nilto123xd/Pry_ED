# Carrito por gestos con cámara FPV

Mueve la mano frente a la webcam de la laptop → el carrito (ESP32 + L298N) se mueve en esa dirección, mientras ves en la laptop lo que graba el celular montado en el carrito.

- Contexto, arquitectura y plan por fases: [CONTEXTO.md](CONTEXTO.md)
- Cableado y alimentación: [docs/conexiones.md](docs/conexiones.md)
- Red, video y protocolo: [docs/red_y_video.md](docs/red_y_video.md)
- Cómo funciona la visión: [docs/gestos_y_vision.md](docs/gestos_y_vision.md)

## Inicio rápido

### 1. ESP32

1. Arduino IDE 2 → *Gestor de placas* → instalar **esp32 de Espressif (3.x)**. Placa: *ESP32 Dev Module*.
2. Prueba sin WiFi: abrir `esp32/prueba_motores/prueba_motores.ino`, cargar y usar el Monitor Serie (115200) con `w a s d x`.
3. Firmware final: en `esp32/carrito/` copiar `secrets.example.h` como `secrets.h`, poner el nombre y clave de la red (2.4 GHz), cargar `carrito.ino` y anotar la IP que imprime.

### 2. Celular

Instalar **IP Webcam**, bajar a 640×480, *Iniciar servidor* y anotar `http://IP:8080`. Poner `http://IP:8080/video` en `laptop/config.toml`.

### 3. Laptop

```powershell
cd laptop
```

```powershell
uv sync
```

```powershell
uv run main.py
```

La primera vez se descarga el modelo de la mano (~7 MB) en `laptop/modelos/`.

| Comando | Para qué |
|---|---|
| `uv run main.py --sin-carrito --sin-video` | Solo probar la detección de la mano |
| `uv run main.py --teclado --sin-video` | Manejar con WASD (probar motores y WiFi) |
| `uv run main.py --ip 192.168.43.120` | Forzar la IP del ESP32 |
| `uv run main.py` | Todo junto |

### Controles

- **ESPACIO**: activar / pausar (arranca pausado).
- **Mano**: centro = alto, arriba = adelante, abajo = atrás, lados = girar, diagonales = curvas. Más lejos del centro = más rápido.
- **Puño**: freno.
- **Q / ESC**: salir. `[` `]`: servo 1.
- Modo teclado: `W A S D`, diagonales `Q E Z C`, `X` alto, `ESC` salir.
