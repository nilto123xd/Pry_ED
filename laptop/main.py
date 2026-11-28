"""Programa principal: gestos (o teclado) -> ESP32, y video del celular en pantalla.

Uso (desde la carpeta laptop/):
    uv run main.py                      # gestos + video + carrito
    uv run main.py --sin-video          # sin cámara del celular
    uv run main.py --teclado            # manejar con el teclado (pruebas)
    uv run main.py --sin-carrito        # solo ver la detección, no envía nada
    uv run main.py --ip 192.168.43.120 --video-url http://192.168.43.1:8080/video

Teclas:
    ESPACIO  activar / pausar el control (arranca PAUSADO por seguridad)
    Q / ESC  salir (manda ALTO al carrito). En modo teclado solo ESC.
    [  ]     mover servo 1 (opcional)
    Modo teclado: W A S D = direcciones, Q E Z C = diagonales, X = alto
"""

from __future__ import annotations

import argparse
import time
import tomllib
from pathlib import Path

import cv2
import numpy as np

from gestos import NOMBRES, DetectorGestos, Lectura
from red import ClienteCarrito, descubrir_carrito
from video_celular import VideoCelular

ALTO_PANEL = 480
TECLAS_DIR = {
    ord("w"): "N", ord("s"): "S", ord("a"): "W", ord("d"): "E",
    ord("q"): "NW", ord("e"): "NE", ord("z"): "SW", ord("c"): "SE",
    ord("x"): "X",
}


def cargar_config() -> dict:
    with open(Path(__file__).parent / "config.toml", "rb") as f:
        return tomllib.load(f)


def a_altura(img: np.ndarray, alto: int) -> np.ndarray:
    h, w = img.shape[:2]
    return cv2.resize(img, (int(w * alto / h), alto))


def panel_vacio(texto: str, ancho: int = 640) -> np.ndarray:
    img = np.full((ALTO_PANEL, ancho, 3), 30, np.uint8)
    cv2.putText(img, texto, (30, ALTO_PANEL // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                (180, 180, 180), 2, cv2.LINE_AA)
    return img


def texto(img, s, pos, color=(255, 255, 255), escala=0.7):
    cv2.putText(img, s, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, s, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, color, 2, cv2.LINE_AA)


def main() -> None:
    ap = argparse.ArgumentParser(description="Carrito controlado por gestos")
    ap.add_argument("--teclado", action="store_true", help="controlar con teclado")
    ap.add_argument("--sin-video", action="store_true", help="no abrir video del celular")
    ap.add_argument("--sin-carrito", action="store_true", help="no enviar comandos")
    ap.add_argument("--ip", help="IP del ESP32 (sobrescribe config.toml)")
    ap.add_argument("--video-url", help="URL del video (sobrescribe config.toml)")
    args = ap.parse_args()
    cfg = cargar_config()

    # ---- Carrito ----
    carrito: ClienteCarrito | None = None
    ip_txt = "sin carrito"
    if not args.sin_carrito:
        ip = args.ip or cfg["carrito"]["ip"]
        if ip == "auto":
            print("Buscando el ESP32 en la red...")
            ip = descubrir_carrito(cfg["carrito"]["puerto"])
        if ip:
            carrito = ClienteCarrito(ip, cfg["carrito"]["puerto"])
            ip_txt = f"ESP32 {ip}"
        else:
            print("No se encontró el ESP32. Sigo sin enviar comandos "
                  "(pon la IP en config.toml o usa --ip).")
    periodo_envio = 1.0 / cfg["carrito"]["envios_por_segundo"]

    # ---- Video del celular ----
    url = "" if args.sin_video else (args.video_url or cfg["video"]["url"])
    video = VideoCelular(url) if url else None

    # ---- Webcam y detector ----
    cam = cv2.VideoCapture(cfg["camara"]["indice"], cv2.CAP_DSHOW)
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, cfg["camara"]["ancho"])
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg["camara"]["alto"])
    if not cam.isOpened():
        raise SystemExit("No se pudo abrir la webcam (revisa [camara] indice en config.toml)")

    detector = None if args.teclado else DetectorGestos(**cfg["gestos"])

    activo = False
    dir_teclado = "X"
    vel_teclado = 200
    angulo_servo = 90
    ultimo_envio = 0.0
    t_prev = time.monotonic()
    fps = 0.0

    cv2.namedWindow("Carrito", cv2.WINDOW_NORMAL)
    try:
        while True:
            ok, frame = cam.read()
            if not ok:
                print("Webcam sin imagen")
                break
            frame = cv2.flip(frame, 1)  # efecto espejo: mano derecha = derecha

            # ---- Decidir comando ----
            if detector:
                lectura = detector.procesar(frame, int(time.monotonic() * 1000))
                detector.dibujar(frame, lectura)
            else:
                lectura = Lectura(direccion=dir_teclado,
                                  velocidad=vel_teclado if dir_teclado != "X" else 0)

            direccion, vel = (lectura.direccion, lectura.velocidad) if activo else ("X", 0)

            ahora = time.monotonic()
            if carrito and ahora - ultimo_envio >= periodo_envio:
                carrito.mover(direccion, vel)
                ultimo_envio = ahora

            # ---- HUD ----
            fps = 0.9 * fps + 0.1 / max(1e-3, ahora - t_prev)
            t_prev = ahora
            estado = "ACTIVO" if activo else "PAUSADO (ESPACIO)"
            texto(frame, estado, (10, 30), (0, 255, 0) if activo else (0, 200, 255))
            texto(frame, f"{NOMBRES[direccion]}  vel {vel}", (10, 62))
            if lectura.puno:
                texto(frame, "PUNO = FRENO", (10, 94), (0, 0, 255))
            texto(frame, f"{ip_txt} | {fps:4.1f} fps", (10, frame.shape[0] - 12),
                  (200, 200, 200), 0.5)

            # ---- Componer pantalla: webcam | celular ----
            izq = a_altura(frame, ALTO_PANEL)
            if video is None:
                der = panel_vacio("Sin video del celular")
            else:
                f_cel = video.ultimo_frame()
                der = (a_altura(f_cel, ALTO_PANEL) if f_cel is not None
                       else panel_vacio("Conectando al celular..."))
                if f_cel is not None and not video.conectado:
                    texto(der, "SENAL PERDIDA", (10, 30), (0, 0, 255))
            cv2.imshow("Carrito", np.hstack([izq, der]))

            # ---- Teclado ----
            k = cv2.waitKey(1) & 0xFF
            if k == 27 or (k == ord("q") and not args.teclado):
                break
            if cv2.getWindowProperty("Carrito", cv2.WND_PROP_VISIBLE) < 1:
                break  # se cerró la ventana con la X
            if k == ord(" "):
                activo = not activo
            elif args.teclado and k in TECLAS_DIR:
                dir_teclado = TECLAS_DIR[k]
            elif k in (ord("["), ord("]")) and carrito:
                angulo_servo = max(0, min(180, angulo_servo + (15 if k == ord("]") else -15)))
                carrito.servo(1, angulo_servo)
    finally:
        if carrito:
            carrito.cerrar()
        if video:
            video.cerrar()
        if detector:
            detector.cerrar()
        cam.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
