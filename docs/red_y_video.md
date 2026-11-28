# Red WiFi, protocolo y video del celular

## 1. Armar la red (hotspot del A50)

1. En el A50: *Ajustes → Conexiones → Zona Wi‑Fi y módem → Zona Wi‑Fi móvil*.
2. Configurar: nombre y contraseña simples (sin tildes ni ñ), **banda 2.4 GHz** (en *Configurar → Banda*).
3. Conectar la **laptop** a ese hotspot.
4. Poner ese nombre y clave en `esp32/carrito/secrets.h` y cargar el firmware.
5. En el Monitor Serie del Arduino IDE verás: `Conectado. IP: 192.168.x.y`.

> Alternativa: un router de casa en 2.4 GHz. Evita la WiFi de la universidad: suele aislar los dispositivos entre sí (la laptop no puede hablar con el ESP32) y a veces pide login web, que el ESP32 no puede hacer.

## 2. Video con IP Webcam

1. Instalar **IP Webcam** (Pavel Khlebovich) desde Play Store.
2. Ajustes recomendados (menos retraso):
   - *Preferencias de video → Resolución*: 640×480
   - *Calidad*: 50 %
   - *FPS límite*: 20–25
   - *Cámara principal*: trasera
   - Desactivar audio
3. Bajar al final y tocar **Iniciar servidor**. La pantalla muestra `http://IP:8080`.
4. Probar en el navegador de la laptop: `http://IP:8080` debe mostrar la cámara.
5. En `laptop/config.toml`:

   ```toml
   [video]
   url = "http://IP:8080/video"
   ```

Cuando el celular es el hotspot, su propia IP suele ser la de la puerta de enlace (por ejemplo `192.168.43.1` o similar). Usa siempre la que muestra la app.

Consejo: activa *Mantener pantalla encendida* / baja el brillo, y conecta el celular a un powerbank si la demo es larga.

## 3. Protocolo laptop → ESP32

UDP, puerto **4210**, texto plano, ~20 paquetes por segundo:

| Mensaje | Significado | Respuesta |
|---|---|---|
| `HOLA` | ¿Quién es el carrito? | `CARRITO 192.168.x.y` |
| `N 200` | Adelante a 200/255 | — |
| `SW 150` | Atrás‑izquierda a 150/255 | — |
| `X 0` | Alto | — |
| `P 90` / `Q 45` | Servo 1 / servo 2 a ese ángulo | — |

**Failsafe**: si pasan 500 ms sin un comando de movimiento, el ESP32 pone los motores en 0.

### Probar sin el programa de Python

En PowerShell, con la IP del ESP32:

```powershell
$u = New-Object System.Net.Sockets.UdpClient; $b = [Text.Encoding]::ASCII.GetBytes("N 180"); $u.Send($b, $b.Length, "192.168.43.120", 4210)
```

(El carrito avanzará medio segundo y frenará por el failsafe: eso es lo esperado.)

## 4. Si la laptop no encuentra el ESP32

1. Revisar que ambos estén en la **misma red**.
2. La primera vez que ejecutas Python, Windows pregunta por el **firewall**: marca *Redes privadas* y permite.
3. Si el descubrimiento automático falla, pon la IP fija en `config.toml` (`ip = "192.168.x.y"`) o usa `--ip`.
4. `ping 192.168.x.y` desde PowerShell para comprobar que responde.
